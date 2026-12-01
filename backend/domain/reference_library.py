from collections import Counter

from core.errors import DomainError
from domain.curve_features import open_arc


def record(conn, body):
    if not open_arc(body.travel_family, body.angle_deg):
        raise DomainError(409, "Reference curve must start in the normalized family release arc")
    return conn.execute(
        "INSERT INTO return_exemplars(code,travel_family,observed_class,elapsed_ms,angle_deg) "
        "VALUES (%(code)s,%(travel_family)s,%(observed_class)s,%(elapsed_ms)s,%(angle_deg)s) RETURNING *",
        body.model_dump(),
    ).fetchone()


def cohorts(conn):
    return conn.execute(
        "SELECT travel_family,observed_class,count(*) AS examples FROM return_exemplars "
        "GROUP BY travel_family,observed_class ORDER BY travel_family,observed_class",
    ).fetchall()


def snapshot(conn, family):
    rows = conn.execute(
        "SELECT observed_class,elapsed_ms,angle_deg FROM return_exemplars "
        "WHERE travel_family=%s ORDER BY code LIMIT 180", (family,),
    ).fetchall()
    support = Counter(row["observed_class"] for row in rows)
    if any(support[cls] < 8 for cls in ("normal", "drag", "bounce")):
        raise DomainError(409, "This door family requires eight prototype curves per return class")
    return rows
