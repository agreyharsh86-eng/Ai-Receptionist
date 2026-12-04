"""
Authentication & Authorization Service
Handles JWT generation, HttpOnly cookie + Bearer extraction, CSRF validation,
and Role-Based Access Control (RBAC).
"""
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import jwt
from fastapi import Depends, HTTPException, Request, WebSocket, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

import app.config as config
from app.database_mongo import find_user_by_id

# Security scheme (optional header so HttpOnly cookies also work seamlessly)
security_bearer = HTTPBearer(auto_error=False)
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def create_access_token(user_data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generate signed JWT access token for authenticated user."""
    to_encode = {
        "id": str(user_data.get("id") or user_data.get("_id") or ""),
        "role": user_data.get("role", "patient"),
        "email": user_data.get("email"),
        "phone_number": user_data.get("phone_number"),
        "name": user_data.get("name"),
    }
    now = datetime.now(timezone.utc)

    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=config.JWT_EXPIRE_MINUTES)

    to_encode.update({
        "exp": expire,
        "iat": now,
        "sub": to_encode["id"],
    })

    return jwt.encode(to_encode, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate JWT access token."""
    try:
        return jwt.decode(
            token,
            config.JWT_SECRET,
            algorithms=[config.JWT_ALGORITHM],
        )
    except (jwt.PyJWTError, Exception):
        return None


def _extract_token_from_request(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials],
) -> tuple[Optional[str], bool]:
    """Return (jwt_token, is_cookie_auth)."""
    if credentials and credentials.credentials:
        return credentials.credentials, False
    cookie_token = request.cookies.get(config.SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    return None, False


def _enforce_csrf_for_cookie(request: Request) -> None:
    """Validate double-submit CSRF token on unsafe HTTP methods for cookie-authenticated requests."""
    if request.method.upper() not in UNSAFE_METHODS:
        return
    csrf_cookie = request.cookies.get(config.CSRF_COOKIE_NAME, "")
    csrf_header = request.headers.get("X-CSRF-Token", "")
    if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )


async def get_optional_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
) -> Optional[Dict[str, Any]]:
    """Extract authenticated user if valid Bearer token or HttpOnly cookie is present."""
    token, is_cookie = _extract_token_from_request(request, credentials)
    if not token:
        return None

    payload = decode_access_token(token)
    if not payload:
        return None

    if is_cookie:
        _enforce_csrf_for_cookie(request)

    user_id = payload.get("sub")
    if not user_id:
        return None

    user = await find_user_by_id(user_id)
    if not user or not user.get("is_active", True):
        return None
    return user


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
) -> Dict[str, Any]:
    """Enforce authentication via Bearer token or HttpOnly session cookie and return user dict."""
    token, is_cookie = _extract_token_from_request(request, credentials)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if is_cookie:
        _enforce_csrf_for_cookie(request)

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject identifier",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await find_user_by_id(user_id)
    if not user or not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def require_admin(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Enforce administrator role on sensitive administrative routes."""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required",
        )
    return current_user


async def authenticate_websocket(websocket: WebSocket) -> Optional[Dict[str, Any]]:
    """Validate WebSocket session from HttpOnly cookie or query token."""
    token = websocket.cookies.get(config.SESSION_COOKIE_NAME) or websocket.query_params.get("token")
    if not token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        return None

    payload = decode_access_token(token)
    if not payload:
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    user = await find_user_by_id(user_id)
    if not user or not user.get("is_active", True):
        return None
    return user
