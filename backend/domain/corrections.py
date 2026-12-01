from core.errors import DomainError
from core.jobs import enqueue
from domain import bench, curve_features, door_catalog, return_traces, sweep_support

MAX_GENERATION = 9


def apply(conn, session_id, body, actor):
    # 台架行锁即补正/见证的并发裁决点：先到者决定另一路的去留
    session = bench.detail(conn, session_id, lock=True)
    if session["state"] == "witnessed":
        raise DomainError(409, "Witness signed first: the original readings are sealed and cannot be corrected")
    if session["submitted_by"] != actor:
        raise DomainError(403, "Only the recording owner can correct a reading")
    revision = session["revision"]
    sweep = conn.execute(
        "SELECT s.* FROM uncertainty_sweeps s "
        "JOIN (SELECT direction,max(generation) AS generation FROM uncertainty_sweeps "
        "WHERE session_id=%s AND revision=%s AND direction=%s GROUP BY direction) latest "
        "ON latest.direction=s.direction AND latest.generation=s.generation "
        "WHERE s.session_id=%s AND s.revision=%s AND s.direction=%s FOR UPDATE OF s",
        (session_id, revision, body.direction, session_id, revision, body.direction),
    ).fetchone()
    if sweep is None:
        raise DomainError(409, "Send this revision for assessment with a grid width before correcting readings")
    new_generation = sweep["generation"] + 1
    if new_generation > MAX_GENERATION:
        raise DomainError(409, "This direction reached the correction generation limit")
    door = door_catalog.detail(conn, session["door_code"])
    if not curve_features.open_arc(
        door["travel_family"], return_traces.normalize(body.direction, body.angle_deg)
    ):
        raise DomainError(409, "Corrected trace direction and release angle must match this door family's arc")

    correction = conn.execute(
        "INSERT INTO trace_corrections(session_id,revision,direction,generation,elapsed_ms,angle_deg,"
        "grid_width_deg,reason,recorded_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (session_id, revision, body.direction, new_generation, body.elapsed_ms, body.angle_deg,
         body.grid_width_deg, body.reason, actor),
    ).fetchone()

    # 旧代扫描整代作废：已完成块标记跳过，旧作业晚回也只走 skip 分支
    conn.execute(
        "UPDATE uncertainty_sweeps SET state='superseded',finalized_at=now() "
        "WHERE session_id=%s AND revision=%s AND direction=%s AND generation=%s",
        (session_id, revision, body.direction, sweep["generation"]),
    )
    conn.execute(
        "UPDATE sweep_chunks SET state='skipped' WHERE session_id=%s AND revision=%s AND direction=%s "
        "AND generation=%s AND state='queued'",
        (session_id, revision, body.direction, sweep["generation"]),
    )
    conn.execute(
        "INSERT INTO uncertainty_sweeps(session_id,revision,direction,generation,state,grid_width_deg,"
        "total_combos,processed_combos,counterexample_count) VALUES (%s,%s,%s,%s,'pending',%s,%s,0,0)",
        (session_id, revision, body.direction, new_generation, body.grid_width_deg, sweep_support.COMBO_COUNT),
    )
    # 补正只重验该向：另一向扫描与判分原样保留
    for chunk_index, start, span in sweep_support.chunk_plan():
        job = enqueue(conn, sweep_support.SWEEP_JOB,
                      {"session_id": session_id, "revision": revision, "direction": body.direction,
                       "generation": new_generation, "chunk_index": chunk_index,
                       "start_combo": start, "span": span})
        conn.execute(
            "INSERT INTO sweep_chunks(session_id,revision,direction,generation,chunk_index,job_id,"
            "start_combo,span,state) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'queued')",
            (session_id, revision, body.direction, new_generation, chunk_index, job["id"], start, span),
        )
    judgment_job = enqueue(conn, "reassess-direction",
                           {"session_id": session_id, "revision": revision,
                            "direction": body.direction, "generation": new_generation})

    # 收到补正即回到待验，必须等该向重验通过后才可能再次 ready
    conn.execute(
        "UPDATE revision_assessments SET state='queued' WHERE session_id=%s AND revision=%s",
        (session_id, revision),
    )
    conn.execute("UPDATE bench_sessions SET state='queued' WHERE id=%s", (session_id,))
    return {"correction": correction, "job_id": judgment_job["id"]}
