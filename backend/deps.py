"""Shared dependencies for FastAPI route protection."""
from fastapi import HTTPException, Request
from services.auth_service import decode_access_token, get_user_by_id

COOKIE_NAME = "access_token"


async def get_current_user(request: Request):
    """Extract and validate the current user from the httpOnly cookie."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="No autenticado")

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Sesión expirada")

    user = await get_user_by_id(payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Usuario no válido")

    return user
