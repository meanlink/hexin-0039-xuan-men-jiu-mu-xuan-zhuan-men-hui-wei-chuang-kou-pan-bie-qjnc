from core.errors import DomainError
from domain import bench, curve_features, door_catalog


def from_revision(conn, session_id, revision):
    return conn.execute(
        "SELECT * FROM return_traces WHERE session_id=%s AND revision=%s ORDER BY direction",
        (session_id, revision),
    ).fetchall()


def normalize(direction, angles):
    sign = 1 if direction == "cw" else -1
    return [sign * angle for angle in angles]


def add(conn, session_id, body, actor):
    session = bench.detail(conn, session_id, lock=True)
    if session["state"] != "recording" or session["submitted_by"] != actor:
        raise DomainError(409, "Only the recording owner can insert a trace for this revision")
    door = door_catalog.detail(conn, session["door_code"])
    if not curve_features.open_arc(door["travel_family"], normalize(body.direction, body.angle_deg)):
        raise DomainError(409, "Trace direction and release angle must match this door family's arc")
    return conn.execute(
        "INSERT INTO return_traces(session_id,revision,direction,elapsed_ms,angle_deg) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (session_id, session["revision"], body.direction, body.elapsed_ms, body.angle_deg),
    ).fetchone()
