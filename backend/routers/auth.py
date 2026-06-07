"""Authentication router: login, logout, current user (single-user admin app)."""
import os
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from pydantic import BaseModel, field_validator
import re

from services.auth_service import (
    authenticate_user,
    create_access_token,
    is_rate_limited, record_login_attempt, clear_login_attempts,
)
from deps import get_current_user
from config import JWT_EXPIRE_MINUTES

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Cookie configuration
COOKIE_NAME = "access_token"
COOKIE_MAX_AGE = JWT_EXPIRE_MINUTES * 60  # seconds


# --- Pydantic models with strict validation ---

class LoginRequest(BaseModel):
    login: str  # email or username
    password: str

    @field_validator("login")
    @classmethod
    def validate_login_field(cls, v):
        v = v.strip()
        if not v or len(v) > 255:
            raise ValueError("Campo requerido")
        if re.search(r'[;\'"\\<>]', v):
            raise ValueError("Caracteres no permitidos")
        return v

    @field_validator("password")
    @classmethod
    def validate_password_login(cls, v):
        if not v or len(v) > 128:
            raise ValueError("Contraseña inválida")
        return v


# --- Endpoints ---

@router.post("/login")
async def login(data: LoginRequest, request: Request, response: Response):
    """Login with email/username + password."""
    # Rate limiting
    client_ip = request.client.host if request.client else "unknown"
    if is_rate_limited(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Demasiados intentos. Espera 5 minutos."
        )

    user = await authenticate_user(data.login, data.password)
    if not user:
        record_login_attempt(client_ip)
        # Generic error to prevent user enumeration
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    clear_login_attempts(client_ip)

    token = create_access_token(user.id, user.username)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        max_age=COOKIE_MAX_AGE,
        path="/",
    )

    return {"user": {"id": user.id, "email": user.email, "username": user.username}}


@router.post("/logout")
async def logout(response: Response):
    """Logout: delete the auth cookie."""
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
async def get_me(user=Depends(get_current_user)):
    """Get current authenticated user info."""
    return {"user": {"id": user.id, "email": user.email, "username": user.username}}
