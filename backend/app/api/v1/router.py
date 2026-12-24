from fastapi import APIRouter

from app.api.v1 import (
    ai,
    assets,
    audit,
    auth,
    backup,
    collaboration,
    dashboard,
    deadlines,
    fees,
    health,
    notify,
    reviews,
    settings,
    team,
    todos,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["system"])
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(assets.router)
api_router.include_router(deadlines.router)
api_router.include_router(fees.router)
api_router.include_router(team.router)
api_router.include_router(reviews.router)
api_router.include_router(todos.router)
api_router.include_router(todos.tag_router)
api_router.include_router(collaboration.router)
api_router.include_router(ai.router)
api_router.include_router(settings.router)
api_router.include_router(notify.router)
api_router.include_router(backup.router)
api_router.include_router(audit.router)
