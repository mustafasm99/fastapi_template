from fastapi import APIRouter

from .auth_router import auth_router
from .items_router import items_router
from .system_router import health_router

router = APIRouter()

router.include_router(health_router.router)
router.include_router(auth_router.router)
router.include_router(items_router.router)
