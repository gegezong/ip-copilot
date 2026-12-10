from fastapi import APIRouter

from app.api.v1 import (
    ai,
    auth,
    assets,
    collaboration,
    dashboard,
    deadlines,
    health,
    notify,
    reviews,
    settings,
    team,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["system"])
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(assets.router)
api_router.include_router(deadlines.router)
api_router.include_router(team.router)
api_router.include_router(reviews.router)
api_router.include_router(collaboration.router)
api_router.include_router(ai.router)
api_router.include_router(settings.router)
api_router.include_router(notify.router)
