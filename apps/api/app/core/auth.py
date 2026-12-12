"""Supabase Auth ES256 JWKS JWT verification for FastAPI."""

import asyncio
import logging
import time
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import httpx
import jwt
from jwt import PyJWK
from pydantic import BaseModel

from app.core.config import get_settings

logger = logging.getLogger(__name__)

ALLOWED_JWT_ALGORITHMS = ["ES256"]
EXPECTED_AUDIENCE = "authenticated"
_MIN_JWKS_REFRESH_COOLDOWN_SECONDS = 10.0

_bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    """Verified Supabase Auth user principal extracted from a validated JWT."""

    user_id: UUID
    email: str | None = None
    role: str = "authenticated"


class SupabaseJwksVerifier:
    """Fetches, caches, and rotates Supabase public JWKS keys for ES256 JWTs."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._keys_by_kid: dict[str, Any] = {}
        self._expires_at: float = 0.0
        self._last_fetch_at: float = 0.0

    def clear_cache(self) -> None:
        """Clear cached JWKS keys (primarily for tests)."""
        self._keys_by_kid.clear()
        self._expires_at = 0.0
        self._last_fetch_at = 0.0

    async def _fetch_jwks(self, jwks_url: str, ttl_seconds: int) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    jwks_url,
                    headers={"Accept": "application/json"},
                )
        except httpx.TimeoutException as exc:
            logger.warning("Supabase JWKS fetch timed out.")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is temporarily unavailable.",
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("Supabase JWKS fetch failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is temporarily unavailable.",
            ) from exc

        if response.status_code != 200:
            logger.warning("Supabase JWKS returned HTTP %s", response.status_code)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is temporarily unavailable.",
            )

        payload = response.json()
        raw_keys = payload.get("keys") if isinstance(payload, dict) else None
        if not isinstance(raw_keys, list) or not raw_keys:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication signing keys are unavailable.",
            )

        parsed_keys: dict[str, Any] = {}
        for jwk_dict in raw_keys:
            if not isinstance(jwk_dict, dict):
                continue
            kid = jwk_dict.get("kid")
            alg = jwk_dict.get("alg")
            if not isinstance(kid, str) or not kid:
                continue
            if alg and alg not in ALLOWED_JWT_ALGORITHMS:
                continue
            try:
                parsed_keys[kid] = PyJWK.from_dict(jwk_dict).key
            except Exception:
                continue

        if not parsed_keys:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No trusted signing keys available.",
            )

        now = time.monotonic()
        self._keys_by_kid = parsed_keys
        self._last_fetch_at = now
        self._expires_at = now + ttl_seconds
        return self._keys_by_kid

    async def get_signing_key(
        self,
        kid: str | None,
        jwks_url: str,
        ttl_seconds: int,
    ) -> Any:
        """Return the cached public key for kid, refreshing on expiry or key rotation."""
        now = time.monotonic()
        if kid and kid in self._keys_by_kid and now < self._expires_at:
            return self._keys_by_kid[kid]

        async with self._lock:
            now = time.monotonic()
            if kid and kid in self._keys_by_kid and now < self._expires_at:
                return self._keys_by_kid[kid]

            # Refresh if cache expired or unknown kid (respecting cooldown).
            should_refresh = (
                not self._keys_by_kid
                or now >= self._expires_at
                or (
                    kid is not None
                    and kid not in self._keys_by_kid
                    and (now - self._last_fetch_at) >= _MIN_JWKS_REFRESH_COOLDOWN_SECONDS
                )
            )
            if should_refresh:
                await self._fetch_jwks(jwks_url, ttl_seconds)

        if not kid or kid not in self._keys_by_kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or unrecognized token signing key.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return self._keys_by_kid[kid]

    async def verify_token(self, token: str) -> AuthenticatedUser:
        """Verify a Supabase Auth ES256 JWT and return an AuthenticatedUser."""
        settings = get_settings()
        if not settings.supabase_url:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is not configured.",
            )

        try:
            unverified_header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

        alg = unverified_header.get("alg")
        if alg not in ALLOWED_JWT_ALGORITHMS:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unsupported token signing algorithm.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        kid = unverified_header.get("kid")
        jwks_url = f"{settings.supabase_url}/auth/v1/.well-known/jwks.json"
        expected_issuer = f"{settings.supabase_url}/auth/v1"

        signing_key = await self.get_signing_key(
            kid=kid if isinstance(kid, str) else None,
            jwks_url=jwks_url,
            ttl_seconds=settings.supabase_jwks_cache_ttl_seconds,
        )

        try:
            claims = jwt.decode(
                token,
                key=signing_key,
                algorithms=ALLOWED_JWT_ALGORITHMS,
                audience=EXPECTED_AUDIENCE,
                issuer=expected_issuer,
                options={
                    "require": ["exp", "sub"],
                    "verify_exp": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
        except jwt.ExpiredSignatureError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication token has expired.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

        if claims.get("is_anonymous") is True or claims.get("role") != "authenticated":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authenticated user session required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            user_uuid = UUID(str(claims["sub"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token subject is not a valid user identifier.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

        email = claims.get("email")
        return AuthenticatedUser(
            user_id=user_uuid,
            email=str(email) if isinstance(email, str) else None,
            role=str(claims.get("role", "authenticated")),
        )


_jwks_verifier = SupabaseJwksVerifier()


def get_jwks_verifier() -> SupabaseJwksVerifier:
    """Return the shared SupabaseJwksVerifier instance."""
    return _jwks_verifier


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> AuthenticatedUser:
    """FastAPI dependency enforcing a verified Supabase Auth Bearer token."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await _jwks_verifier.verify_token(credentials.credentials.strip())
