from core.errors import DomainError
from domain.assessments import calculate


def run(conn, kind, payload):
    if kind != "assess-door-return":
        raise DomainError(400, "Unsupported exhibit bench job")
    return calculate(conn, payload["session_id"], payload["references"])
