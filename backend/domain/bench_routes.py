from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import assessments, bench, bench_reads, corrections, return_traces
from domain.contracts import AssessRequest, Code, CorrectionEntry, MarkEntry, TraceEntry

router = APIRouter(tags=["Return trace witnessing"])


@router.post("/exhibit-doors/{code}/bench-sessions", status_code=201)
def open_bench(code: Code, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return bench.create(conn, code, user["id"])


@router.get("/bench-sessions/{session_id}")
def ledger(session_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return bench_reads.ledger(conn, session_id)


@router.post("/bench-sessions/{session_id}/traces", status_code=201)
def trace(session_id: int, body: TraceEntry, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return return_traces.add(conn, session_id, body, user["id"])


@router.post("/bench-sessions/{session_id}/assess", status_code=202)
def score(session_id: int, body: AssessRequest, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return assessments.queue(conn, session_id, body, user["id"])


@router.post("/bench-sessions/{session_id}/corrections", status_code=201)
def correct(session_id: int, body: CorrectionEntry, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return corrections.apply(conn, session_id, body, user["id"])


@router.post("/bench-sessions/{session_id}/marks", status_code=201)
def mark(session_id: int, body: MarkEntry, user=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return bench.record_mark(conn, session_id, body, user["id"])


@router.post("/bench-sessions/{session_id}/witness")
def witness(session_id: int, user=Depends(allow("admin"))):
    with transaction() as conn:
        return bench.witness(conn, session_id, user["id"])
