from core.errors import DomainError
from domain import door_catalog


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
    return conn.execute(
        "UPDATE bench_sessions SET state='witnessed',signed_by=%s,signed_at=now() WHERE id=%s RETURNING *",
        (actor, session_id),
    ).fetchone()
