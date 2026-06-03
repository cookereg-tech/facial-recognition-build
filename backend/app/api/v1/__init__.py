"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import admin, auth, consent, customers, recognition, ws

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(customers.router, prefix="/customers", tags=["customers"])
api_router.include_router(consent.router, prefix="/consent", tags=["consent"])
api_router.include_router(recognition.router, prefix="/recognition", tags=["recognition"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(ws.router, tags=["recognition"])
