from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import door_catalog, reference_library
from domain.contracts import Code, DoorSpec, ReferenceEntry

router = APIRouter(tags=["Exhibit prototypes"])


@router.get("/exhibit-doors/{code}")
def door(code: Code, _user=Depends(allow())):
    with transaction() as conn:
        return door_catalog.detail(conn, code)


@router.post("/exhibit-doors", status_code=201)
def add_door(body: DoorSpec, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return door_catalog.register(conn, body)


@router.get("/prototype-curves")
def reference_classes(_user=Depends(allow())):
    with transaction() as conn:
        return {"cohorts": reference_library.cohorts(conn)}


@router.post("/prototype-curves", status_code=201)
def add_reference(body: ReferenceEntry, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return reference_library.record(conn, body)
