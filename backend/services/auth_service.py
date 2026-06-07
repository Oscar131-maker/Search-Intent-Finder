"""Authentication service: password hashing, JWT tokens, security utilities."""
import os
import re
import uuid
import time
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from collections import defaultdict

import bcrypt
import jwt
from sqlalchemy import select, update as sa_update
from database import async_session, User
from config import JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES

# --- Rate Limiting (in-memory, per IP) ---
_login_attempts: Dict[str, list] = defaultdict(list)
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300  # 5 minutes


def is_rate_limited(ip: str) -> bool:
    """Check if an IP has exceeded login attempt limits."""
    now = time.time()
    # Clean old attempts
    _login_attempts[ip] = [t for t in _login_attempts[ip] if now - t < LOGIN_WINDOW_SECONDS]
    return len(_login_attempts[ip]) >= MAX_LOGIN_ATTEMPTS


def record_login_attempt(ip: str):
    """Record a failed login attempt for rate limiting."""
    _login_attempts[ip].append(time.time())


def clear_login_attempts(ip: str):
    """Clear login attempts after successful login."""
    _login_attempts.pop(ip, None)


# --- Password Security ---

def hash_password(password: str) -> str:
    """Hash a password with bcrypt (salt included automatically)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


# --- Input Validation ---

def validate_email(email: str) -> bool:
    """Validate email format strictly."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email)) and len(email) <= 255


def validate_username(username: str) -> bool:
    """Validate username: alphanumeric + underscore, 3-50 chars."""
    pattern = r'^[a-zA-Z0-9_]{3,50}$'
    return bool(re.match(pattern, username))


def validate_password_strength(password: str) -> Optional[str]:
    """Validate password strength. Returns error message or None if valid."""
    if len(password) < 8:
        return "La contraseña debe tener al menos 8 caracteres"
    if len(password) > 128:
        return "La contraseña no puede exceder 128 caracteres"
    if not re.search(r'[A-Z]', password):
        return "La contraseña debe tener al menos una mayúscula"
    if not re.search(r'[a-z]', password):
        return "La contraseña debe tener al menos una minúscula"
    if not re.search(r'[0-9]', password):
        return "La contraseña debe tener al menos un número"
    return None


# --- JWT Tokens ---

def create_access_token(user_id: str, username: str) -> str:
    """Create a JWT access token."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "username": username,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),  # Unique token ID
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT token. Returns payload or None."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


# --- User CRUD ---

async def create_user(email: str, username: str, password: str) -> Optional[User]:
    """Create a new user. Returns the user or None if email/username exists."""
    hashed = hash_password(password)
    async with async_session() as session:
        async with session.begin():
            # Check existing
            existing = await session.execute(
                select(User).where((User.email == email) | (User.username == username))
            )
            if existing.scalar_one_or_none():
                return None

            user = User(
                id=str(uuid.uuid4()),
                email=email.lower().strip(),
                username=username.strip(),
                hashed_password=hashed,
            )
            session.add(user)
    return user


async def authenticate_user(login: str, password: str) -> Optional[User]:
    """Authenticate by email or username. Returns user or None."""
    async with async_session() as session:
        result = await session.execute(
            select(User).where(
                (User.email == login.lower().strip()) | (User.username == login.strip())
            )
        )
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None

        # Update last login
        await session.execute(
            sa_update(User).where(User.id == user.id).values(last_login=datetime.utcnow())
        )
        await session.commit()
        return user


async def get_user_by_id(user_id: str) -> Optional[User]:
    """Get user by ID."""
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()


async def ensure_admin_exists():
    """Create admin user on startup if it doesn't exist. Single-user app."""
    from config import ADMIN_EMAIL, ADMIN_USERNAME, ADMIN_PASSWORD

    if not ADMIN_PASSWORD:
        print("[AUTH] WARNING: ADMIN_PASSWORD not set in .env - cannot create admin user")
        return

    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.username == ADMIN_USERNAME)
        )
        existing = result.scalar_one_or_none()

        if existing:
            if not verify_password(ADMIN_PASSWORD, existing.hashed_password):
                await session.execute(
                    sa_update(User).where(User.id == existing.id).values(
                        hashed_password=hash_password(ADMIN_PASSWORD),
                        email=ADMIN_EMAIL.lower().strip(),
                    )
                )
                await session.commit()
                print(f"[AUTH] Admin password updated for '{ADMIN_USERNAME}'")
            else:
                print(f"[AUTH] Admin user '{ADMIN_USERNAME}' already exists")
        else:
            admin = User(
                id=str(uuid.uuid4()),
                email=ADMIN_EMAIL.lower().strip(),
                username=ADMIN_USERNAME.strip(),
                hashed_password=hash_password(ADMIN_PASSWORD),
            )
            session.add(admin)
            await session.commit()
            print(f"[AUTH] Admin user '{ADMIN_USERNAME}' created successfully")
