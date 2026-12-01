from core.errors import DomainError
from core.jobs import enqueue
from domain import gaussian_model, return_traces

POINT_COUNT = 7
COMBO_COUNT = 3 ** POINT_COUNT          # 2187 组合/方向：每点取 -半格/原读数/+半格
CHUNK_SPAN = 3 ** 5                     # 243，每向 9 块；块级断点支持中断续验
SWEEP_JOB = "sweep-grid-combo"


def chunk_plan():
    for index, start in enumerate(range(0, COMBO_COUNT, CHUNK_SPAN)):
        yield index, start, min(CHUNK_SPAN, COMBO_COUNT - start)


def combo_offsets(combo_index, half_grid):
    """Base-3 digits: 0 -> -半格, 1 -> 原读数, 2 -> +半格。"""
    offsets = []
    remainder = combo_index
    for _ in range(POINT_COUNT):
        digit = remainder % 3
        remainder //= 3
        offsets.append((digit - 1) * half_grid)
    return offsets


def perturbed_angles(base_angles, combo_index, half_grid):
    return [round(angle + shift, 6) for angle, shift in zip(base_angles, combo_offsets(combo_index, half_grid))]


def current_reading(conn, session_id, revision, direction):
    """原读数优先，存在补正则取该向最后一代补正读数。"""
    correction = conn.execute(
        "SELECT * FROM trace_corrections WHERE session_id=%s AND revision=%s AND direction=%s "
        "ORDER BY generation DESC LIMIT 1",
        (session_id, revision, direction),
    ).fetchone()
    if correction is not None:
        return {"elapsed_ms": correction["elapsed_ms"], "angle_deg": correction["angle_deg"],
                "generation": correction["generation"], "grid_width_deg": correction["grid_width_deg"]}
    trace = conn.execute(
        "SELECT * FROM return_traces WHERE session_id=%s AND revision=%s AND direction=%s",
        (session_id, revision, direction),
    ).fetchone()
    if trace is None:
        raise DomainError(409, f"No recorded {direction} trace for this revision")
    return {"elapsed_ms": trace["elapsed_ms"], "angle_deg": trace["angle_deg"],
            "generation": 1, "grid_width_deg": None}


def create_batch(conn, session_id, revision, grid_width_deg):
    """两代方向各建一条扫描与 9 个分块作业，参考快照由调用方冻结后共享。"""
    snapshot = conn.execute(
        "SELECT curves FROM reference_snapshots WHERE session_id=%s AND revision=%s",
        (session_id, revision),
    ).fetchone()
    if snapshot is None:
        raise DomainError(409, "Reference snapshot was not frozen for this revision")
    for direction in ("cw", "ccw"):
        reading = current_reading(conn, session_id, revision, direction)
        generation = reading["generation"]
        conn.execute(
            "INSERT INTO uncertainty_sweeps(session_id,revision,direction,generation,state,grid_width_deg,"
            "total_combos,processed_combos,counterexample_count) VALUES (%s,%s,%s,%s,'pending',%s,%s,0,0)",
            (session_id, revision, direction, generation, grid_width_deg, COMBO_COUNT),
        )
        for chunk_index, start, span in chunk_plan():
            job = enqueue(conn, SWEEP_JOB, {"session_id": session_id, "revision": revision,
                                            "direction": direction, "generation": generation,
                                            "chunk_index": chunk_index, "start_combo": start, "span": span})
            conn.execute(
                "INSERT INTO sweep_chunks(session_id,revision,direction,generation,chunk_index,job_id,"
                "start_combo,span,state) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'queued')",
                (session_id, revision, direction, generation, chunk_index, job["id"], start, span),
            )


def _record_counterexample(conn, payload, sweep, combo_index, angles, result, reason):
    conn.execute(
        "INSERT INTO sweep_counterexamples(session_id,revision,direction,generation,reason,combo_index,angle_deg,"
        "predicted_class,confidence,resting_error_deg,reversal_deg,opening_speed,settled_at_ms,within_band) "
        "VALUES (%(session_id)s,%(revision)s,%(direction)s,%(generation)s,%(reason)s,%(combo_index)s,%(angle_deg)s,"
        "%(predicted_class)s,%(confidence)s,%(resting_error_deg)s,%(reversal_deg)s,%(opening_speed)s,"
        "%(settled_at_ms)s,%(within_band)s) ON CONFLICT DO NOTHING",
        {"session_id": payload["session_id"], "revision": payload["revision"],
         "direction": payload["direction"], "generation": sweep["generation"], "reason": reason,
         "combo_index": combo_index, "angle_deg": angles, **result},
    )


def _finalize_if_complete(conn, session_id, revision):
    sweeps = conn.execute(
        "SELECT s.direction,s.state,s.counterexample_count FROM uncertainty_sweeps s "
        "JOIN (SELECT direction,max(generation) AS generation FROM uncertainty_sweeps "
        "WHERE session_id=%s AND revision=%s GROUP BY direction) latest "
        "ON latest.direction=s.direction AND latest.generation=s.generation "
        "WHERE s.session_id=%s AND s.revision=%s FOR UPDATE OF s",
        (session_id, revision, session_id, revision),
    ).fetchall()
    if len(sweeps) != 2 or any(row["state"] in ("pending", "superseded") for row in sweeps):
        return None
    passed = all(row["state"] == "passed" for row in sweeps)
    state = "ready" if passed else "adjustment_required"
    conn.execute(
        "UPDATE revision_assessments SET state=%s WHERE session_id=%s AND revision=%s AND state='queued'",
        (state, session_id, revision),
    )
    conn.execute(
        "UPDATE bench_sessions SET state=%s WHERE id=%s AND state='queued'",
        (state, session_id),
    )
    return state


def run_chunk(conn, payload):
    sweep = conn.execute(
        "SELECT * FROM uncertainty_sweeps WHERE session_id=%s AND revision=%s AND direction=%s "
        "AND generation=%s FOR UPDATE",
        (payload["session_id"], payload["revision"], payload["direction"], payload["generation"]),
    ).fetchone()
    if sweep is None or sweep["state"] == "superseded":
        # 晚回的旧代判分：补正已换代，旧作业只作跳过，不覆盖现行扫描
        conn.execute(
            "UPDATE sweep_chunks SET state='skipped' WHERE session_id=%s AND revision=%s AND direction=%s "
            "AND generation=%s AND chunk_index=%s",
            (payload["session_id"], payload["revision"], payload["direction"],
             payload["generation"], payload["chunk_index"]),
        )
        return {"skipped": True}
    chunk = conn.execute(
        "SELECT * FROM sweep_chunks WHERE session_id=%s AND revision=%s AND direction=%s AND generation=%s "
        "AND chunk_index=%s FOR UPDATE",
        (payload["session_id"], payload["revision"], payload["direction"],
         payload["generation"], payload["chunk_index"]),
    ).fetchone()
    if chunk is None or chunk["state"] != "queued":
        return {"skipped": True}

    snapshot = conn.execute(
        "SELECT curves FROM reference_snapshots WHERE session_id=%s AND revision=%s",
        (payload["session_id"], payload["revision"]),
    ).fetchone()
    refs = snapshot["curves"]
    model = gaussian_model.build_model(refs)
    door = conn.execute(
        "SELECT resting_band_deg FROM exhibit_doors WHERE code="
        "(SELECT door_code FROM bench_sessions WHERE id=%s)",
        (payload["session_id"],),
    ).fetchone()
    reading = current_reading(conn, payload["session_id"], payload["revision"], payload["direction"])
    half_grid = sweep["grid_width_deg"] / 2.0
    checked = 0
    for combo_index in range(chunk["start_combo"], chunk["start_combo"] + chunk["span"]):
        angles = perturbed_angles(reading["angle_deg"], combo_index, half_grid)
        result = gaussian_model.evaluate(
            model, payload["direction"], reading["elapsed_ms"],
            return_traces.normalize(payload["direction"], angles),
        )
        result["within_band"] = max(map(abs, angles[-2:])) <= door["resting_band_deg"]
        # 每类失效原因只留一组反例
        if result["predicted_class"] != "normal":
            _record_counterexample(conn, payload, sweep, combo_index, angles, result, "abnormal_class")
        if not result["within_band"]:
            _record_counterexample(conn, payload, sweep, combo_index, angles, result, "outside_band")
        checked += 1

    conn.execute(
        "UPDATE sweep_chunks SET state='succeeded' WHERE session_id=%s AND revision=%s AND direction=%s "
        "AND generation=%s AND chunk_index=%s",
        (payload["session_id"], payload["revision"], payload["direction"],
         payload["generation"], payload["chunk_index"]),
    )
    remaining = conn.execute(
        "SELECT count(*) AS open_chunks FROM sweep_chunks WHERE session_id=%s AND revision=%s AND direction=%s "
        "AND generation=%s AND state='queued'",
        (payload["session_id"], payload["revision"], payload["direction"], sweep["generation"]),
    ).fetchone()["open_chunks"]
    if remaining == 0:
        counterexamples = conn.execute(
            "SELECT count(*) AS n FROM sweep_counterexamples WHERE session_id=%s AND revision=%s AND direction=%s "
            "AND generation=%s",
            (payload["session_id"], payload["revision"], payload["direction"], sweep["generation"]),
        ).fetchone()["n"]
        conn.execute(
            "UPDATE uncertainty_sweeps SET processed_combos=total_combos,counterexample_count=%s,"
            "state=CASE WHEN %s=0 THEN 'passed' ELSE 'failed' END,finalized_at=now() "
            "WHERE session_id=%s AND revision=%s AND direction=%s AND generation=%s",
            (counterexamples, counterexamples, payload["session_id"], payload["revision"],
             payload["direction"], sweep["generation"]),
        )
    else:
        conn.execute(
            "UPDATE uncertainty_sweeps SET processed_combos=processed_combos+%s "
            "WHERE session_id=%s AND revision=%s AND direction=%s AND generation=%s",
            (checked, payload["session_id"], payload["revision"], payload["direction"], sweep["generation"]),
        )
    return _finalize_if_complete(conn, payload["session_id"], payload["revision"]) or {"chunk": payload["chunk_index"]}
