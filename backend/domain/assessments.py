from core.errors import DomainError
from core.jobs import enqueue
from psycopg.types.json import Jsonb

from domain import bench, door_catalog, gaussian_model, reference_library, return_traces, sweep_support

FIRST_PASS_JOB = "assess-door-return"


def queue(conn, session_id, body, actor):
    session = bench.detail(conn, session_id, lock=True)
    if session["state"] != "recording" or session["submitted_by"] != actor:
        raise DomainError(409, "This revision is not available for scoring by the recording owner")
    samples = return_traces.from_revision(conn, session_id, session["revision"])
    if len(samples) != 2:
        raise DomainError(409, "Both clockwise and counterclockwise traces are required")
    door = door_catalog.detail(conn, session["door_code"])
    refs = reference_library.snapshot(conn, door["travel_family"])
    revision = session["revision"]
    job = enqueue(conn, FIRST_PASS_JOB, {"session_id": session_id, "references": refs})
    # 送判即记下格宽，并冻结同批参考，供两向全部组合共用
    conn.execute(
        "INSERT INTO revision_assessments(session_id,revision,job_id,reference_count) "
        "VALUES (%s,%s,%s,%s)",
        (session_id, revision, job["id"], len(refs)),
    )
    conn.execute(
        "INSERT INTO reference_snapshots(session_id,revision,travel_family,grid_width_deg,curves) "
        "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (session_id,revision) DO NOTHING",
        (session_id, revision, door["travel_family"], body.grid_width_deg, Jsonb(refs)),
    )
    sweep_support.create_batch(conn, session_id, revision, body.grid_width_deg)
    conn.execute("UPDATE bench_sessions SET state='queued' WHERE id=%s", (session_id,))
    return job


def _write_judgment(conn, session_id, revision, direction, refs, door):
    """对现行代读数出一条方向判分；调用方先做 generation 校验，旧代结果不覆盖。"""
    reading = sweep_support.current_reading(conn, session_id, revision, direction)
    trace = {"direction": direction, "elapsed_ms": reading["elapsed_ms"], "angle_deg": reading["angle_deg"]}
    row = gaussian_model.predict(refs, [trace])[0]
    last_two = trace["angle_deg"][-2:]
    row["within_band"] = max(map(abs, last_two)) <= door["resting_band_deg"]
    conn.execute(
        "INSERT INTO direction_judgments(session_id,revision,direction,predicted_class,confidence,"
        "resting_error_deg,reversal_deg,opening_speed,settled_at_ms,within_band) VALUES "
        "(%(session_id)s,%(revision)s,%(direction)s,%(predicted_class)s,%(confidence)s,%(resting_error_deg)s,"
        "%(reversal_deg)s,%(opening_speed)s,%(settled_at_ms)s,%(within_band)s) "
        "ON CONFLICT (session_id,revision,direction) DO UPDATE SET predicted_class=EXCLUDED.predicted_class,"
        "confidence=EXCLUDED.confidence,resting_error_deg=EXCLUDED.resting_error_deg,"
        "reversal_deg=EXCLUDED.reversal_deg,opening_speed=EXCLUDED.opening_speed,"
        "settled_at_ms=EXCLUDED.settled_at_ms,within_band=EXCLUDED.within_band",
        {"session_id": session_id, "revision": revision, **row},
    )


def calculate(conn, session_id, refs):
    session = bench.detail(conn, session_id, lock=True)
    if session["state"] != "queued":
        raise DomainError(409, "Bench session moved away from this queued assessment")
    door = door_catalog.detail(conn, session["door_code"])
    revision = session["revision"]
    for direction in ("cw", "ccw"):
        _write_judgment(conn, session_id, revision, direction, refs, door)
    # 状态以两向半格扫描全过为准，首诊只留判分，不单独放行见证
    final_state = sweep_support._finalize_if_complete(conn, session_id, revision)
    return {"session_id": session_id, "revision": revision,
            "state": final_state or "queued", "reference_count": len(refs)}


def reassess(conn, payload):
    """补正读数只重验该向；若补正又被后续补正取代，晚回的旧判分丢弃。"""
    session_id, revision, direction = payload["session_id"], payload["revision"], payload["direction"]
    session = bench.detail(conn, session_id, lock=True)
    latest = conn.execute(
        "SELECT max(generation) AS generation FROM uncertainty_sweeps "
        "WHERE session_id=%s AND revision=%s AND direction=%s",
        (session_id, revision, direction),
    ).fetchone()
    # 晚回的旧代判分：现行代已更新，旧作业整体丢弃，不写判分也不推进状态
    if latest is None or latest["generation"] != payload["generation"]:
        return {"skipped": True, "direction": direction}
    if session["state"] == "witnessed":
        raise DomainError(409, "Readings were sealed by an independent witness")
    snapshot = conn.execute(
        "SELECT curves FROM reference_snapshots WHERE session_id=%s AND revision=%s",
        (session_id, revision),
    ).fetchone()
    door = door_catalog.detail(conn, session["door_code"])
    _write_judgment(conn, session_id, revision, direction, snapshot["curves"], door)
    return sweep_support._finalize_if_complete(conn, session_id, revision) or {"direction": direction}
