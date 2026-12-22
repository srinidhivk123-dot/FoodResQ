
from fastapi import FastAPI

from app.core.config import settings
from app.routers.health import router as health_router
from app.routers.auth import router as auth_router
from app.routers.admin import router as admin_router
from app.routers.donations import router as donations_router
from app.routers.ngo import router as ngo_router
from app.routers.matching import router as matching_router
from app.routers.volunteer import router as volunteer_router
from app.routers.analytics import router as analytics_router
from app.routers.prediction import router as prediction_router
from app.routers.coordination import router as coordination_router


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-Powered Food Waste Rescue and Redistribution System"
)


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(donations_router)
app.include_router(ngo_router)
app.include_router(matching_router)
app.include_router(volunteer_router)
app.include_router(analytics_router)
app.include_router(prediction_router)
app.include_router(coordination_router)
