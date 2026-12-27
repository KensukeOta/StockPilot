from fastapi import APIRouter

from app.api.health import router as health_router
from app.modules.auth.router import router as auth_router
from app.modules.operations.router import router as operations_router
from app.modules.setup.router import router as setup_router

router = APIRouter(prefix="/api/v1")
router.include_router(health_router)
router.include_router(auth_router)
router.include_router(setup_router)
router.include_router(operations_router)
