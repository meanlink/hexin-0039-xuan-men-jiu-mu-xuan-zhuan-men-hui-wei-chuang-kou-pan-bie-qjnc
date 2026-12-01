from core.errors import DomainError
from core.jobs import enqueue
from domain import bench, door_catalog, gaussian_model, reference_library, return_traces


def queue(conn, session_id, actor):
    session = bench.detail(conn, session_id, lock=True)
    if session["state"] != "recording" or session["submitted_by"] != actor:
        raise DomainError(409, "This revision is not available for scoring by the recording owner")
    samples = return_traces.from_revision(conn, session_id, session["revision"])
    if len(samples) != 2:
        raise DomainError(409, "Both clockwise and counterclockwise traces are required")
    door = door_catalog.detail(conn, session["door_code"])
    refs = reference_library.snapshot(conn, door["travel_family"])
    job = enqueue(conn, "assess-door-return", {"session_id": session_id, "references": refs})
    conn.execute(
        "INSERT INTO revision_assessments(session_id,revision,job_id,reference_count) VALUES (%s,%s,%s,%s)",
        (session_id, session["revision"], job["id"], len(refs)),
    )
    conn.execute("UPDATE bench_sessions SET state='queued' WHERE id=%s", (session_id,))
    return job


def calculate(conn, session_id, refs):
    session = bench.detail(conn, session_id, lock=True)
    if session["state"] != "queued":
        raise DomainError(409, "Bench session moved away from this queued assessment")
    door = door_catalog.detail(conn, session["door_code"])
    revision = session["revision"]
    traces = return_traces.from_revision(conn, session_id, revision)
    predictions = gaussian_model.predict(refs, traces)
    for row, trace in zip(predictions, traces, strict=True):
        last_two = trace["angle_deg"][-2:]
        row["within_band"] = max(map(abs, last_two)) <= door["resting_band_deg"]
        conn.execute(
            "INSERT INTO direction_judgments(session_id,revision,direction,predicted_class,confidence,resting_error_deg,"
            "reversal_deg,opening_speed,settled_at_ms,within_band) VALUES "
            "(%(session_id)s,%(revision)s,%(direction)s,%(predicted_class)s,%(confidence)s,%(resting_error_deg)s,"
            "%(reversal_deg)s,%(opening_speed)s,%(settled_at_ms)s,%(within_band)s)",
            {"session_id": session_id, "revision": revision, **row},
        )
    passed = all(row["predicted_class"] == "normal" and row["within_band"] for row in predictions)
    state = "ready" if passed else "adjustment_required"
    conn.execute("UPDATE bench_sessions SET state=%s WHERE id=%s", (state, session_id))
    conn.execute("UPDATE revision_assessments SET state=%s WHERE session_id=%s AND revision=%s",
                 (state, session_id, revision))
    return {"session_id": session_id, "revision": revision, "state": state, "reference_count": len(refs),
            "judgments": predictions}
