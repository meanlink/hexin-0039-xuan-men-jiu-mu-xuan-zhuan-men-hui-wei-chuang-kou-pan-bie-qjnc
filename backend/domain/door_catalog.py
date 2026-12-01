from core.errors import DomainError


def detail(conn, code, *, lock=False):
    sql = "SELECT * FROM exhibit_doors WHERE code=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(sql, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Exhibit door was not found")
    return row


def register(conn, body):
    return conn.execute(
        "INSERT INTO exhibit_doors(code,label,travel_family,resting_band_deg) "
        "VALUES (%(code)s,%(label)s,%(travel_family)s,%(resting_band_deg)s) RETURNING *", body.model_dump(),
    ).fetchone()
