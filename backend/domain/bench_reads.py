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
    return {"session": session, "marks": marks, "assessments": states, "directions": judgments}
