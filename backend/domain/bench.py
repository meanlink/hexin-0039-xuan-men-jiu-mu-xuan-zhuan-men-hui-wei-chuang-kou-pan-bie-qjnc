from core.errors import DomainError
from domain import door_catalog, sweep_support


def detail(conn, session_id, *, lock=False):
    sql = "SELECT * FROM bench_sessions WHERE id=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(sql, (session_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Bench session was not found")
    return row


def create(conn, code, actor):
    door_catalog.detail(conn, code, lock=True)
    return conn.execute(
        "INSERT INTO bench_sessions(door_code,submitted_by) VALUES (%s,%s) RETURNING *",
        (code, actor),
    ).fetchone()


def record_mark(conn, session_id, body, actor):
    session = detail(conn, session_id, lock=True)
    if session["state"] != "adjustment_required" or session["submitted_by"] != actor:
        raise DomainError(409, "The owner may record a new setup only after adjustment is required")
    if session["revision"] == 3:
        raise DomainError(409, "Bench session reached the three revision limit")
    new_rev = session["revision"] + 1
    mark = conn.execute(
        "INSERT INTO bench_marks(session_id,revision,tag,note,recorded_by) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *", (session_id, new_rev, body.tag, body.note, actor),
    ).fetchone()
    conn.execute("UPDATE bench_sessions SET revision=%s,state='recording' WHERE id=%s", (new_rev, session_id))
    return mark


def witness(conn, session_id, actor):
    session = detail(conn, session_id, lock=True)
    if session["state"] != "ready" or session["submitted_by"] == actor:
        raise DomainError(409, "Ready clockwise and counterclockwise traces require an independent witness")
    revision = session["revision"]
    sweeps = conn.execute(
        "SELECT s.direction,s.state,s.generation FROM uncertainty_sweeps s "
        "JOIN (SELECT direction,max(generation) AS generation FROM uncertainty_sweeps "
        "WHERE session_id=%s AND revision=%s GROUP BY direction) latest "
        "ON latest.direction=s.direction AND latest.generation=s.generation "
        "WHERE s.session_id=%s AND s.revision=%s FOR UPDATE OF s",
        (session_id, revision, session_id, revision),
    ).fetchall()
    # 两向各自 2187 组半格组合全过，且无任何一代仍在验证，才接受见证
    if len(sweeps) != 2 or any(row["state"] != "passed" for row in sweeps):
        raise DomainError(409, "Both directions must pass every half-grid combination before witnessing")
    for sweep in sweeps:
        reading = sweep_support.current_reading(conn, session_id, revision, sweep["direction"])
        # 先签则封存现行读数：此后补正请求被 witnessed 状态拒绝
        conn.execute(
            "INSERT INTO reading_seals(session_id,revision,direction,generation,elapsed_ms,angle_deg,sealed_by) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (session_id, revision, sweep["direction"], reading["generation"],
             reading["elapsed_ms"], reading["angle_deg"], actor),
        )
    return conn.execute(
        "UPDATE bench_sessions SET state='witnessed',signed_by=%s,signed_at=now() WHERE id=%s RETURNING *",
        (actor, session_id),
    ).fetchone()
