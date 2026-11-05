from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.modules.registry.router import router as auth_router
from app.modules.registry.router_registry import router as registry_router
from app.modules.incident.router import router as incident_router
from app.modules.alerts.router import router as alerts_router
from app.modules.financial.router import router as financial_router

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(registry_router)
app.include_router(incident_router)
app.include_router(alerts_router)
app.include_router(financial_router)

@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
    }
