from fastapi import APIRouter

from app.api.v1 import agents, auctions, decisions, metrics

router = APIRouter(prefix="/v1")
router.include_router(agents.router)
router.include_router(auctions.router)
router.include_router(metrics.router)
router.include_router(decisions.router)
