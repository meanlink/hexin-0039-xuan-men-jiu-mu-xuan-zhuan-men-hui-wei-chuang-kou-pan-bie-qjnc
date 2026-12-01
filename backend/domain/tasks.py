from core.errors import DomainError
from domain import assessments, sweep_support


def run(conn, kind, payload):
    if kind == "assess-door-return":
        return assessments.calculate(conn, payload["session_id"], payload["references"])
    if kind == "reassess-direction":
        return assessments.reassess(conn, payload)
    if kind == "sweep-grid-combo":
        return sweep_support.run_chunk(conn, payload)
    raise DomainError(400, "Unsupported exhibit bench job")
