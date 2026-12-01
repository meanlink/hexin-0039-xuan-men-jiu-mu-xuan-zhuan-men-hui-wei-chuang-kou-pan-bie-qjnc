from fastapi import APIRouter

from domain.bench_routes import router as bench
from domain.catalog_routes import router as catalog

router = APIRouter()
router.include_router(bench)
router.include_router(catalog)
