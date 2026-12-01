from domain import bench


def ledger(conn, session_id):
    session = bench.detail(conn, session_id)
    marks = conn.execute("SELECT * FROM bench_marks WHERE session_id=%s ORDER BY revision", (session_id,)).fetchall()
    states = conn.execute(
        "SELECT * FROM revision_assessments WHERE session_id=%s ORDER BY revision", (session_id,),
    ).fetchall()
    judgments = conn.execute(
        "SELECT * FROM direction_judgments WHERE session_id=%s ORDER BY revision,direction", (session_id,),
    ).fetchall()
    sweeps = conn.execute(
        "SELECT session_id,revision,direction,generation,state,grid_width_deg,total_combos,processed_combos,"
        "counterexample_count,finalized_at FROM uncertainty_sweeps WHERE session_id=%s "
        "ORDER BY revision,direction,generation", (session_id,),
    ).fetchall()
    counterexamples = conn.execute(
        "SELECT * FROM sweep_counterexamples WHERE session_id=%s "
        "ORDER BY revision,direction,generation,reason", (session_id,),
    ).fetchall()
    corrections = conn.execute(
        "SELECT session_id,revision,direction,generation,grid_width_deg,reason,recorded_by,recorded_at "
        "FROM trace_corrections WHERE session_id=%s ORDER BY revision,direction,generation", (session_id,),
    ).fetchall()
    seals = conn.execute(
        "SELECT * FROM reading_seals WHERE session_id=%s ORDER BY revision,direction", (session_id,),
    ).fetchall()
    return {"session": session, "marks": marks, "assessments": states, "directions": judgments,
            "sweeps": sweeps, "counterexamples": counterexamples,
            "corrections": corrections, "seals": seals}
