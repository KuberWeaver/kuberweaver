from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Principal:
    actor_id: str
    pool_id: str
    product_roles: frozenset[ProductRole]
    technical_roles: frozenset[TechnicalRole]
    scopes: frozenset[str]
    auth_method: str
    verified: bool


class ProductRole(StrEnum):
    ADMINISTRATOR = "administrator"
    TECHNICIAN = "technician"
    MANAGER = "manager"
    USER = "user"


class TechnicalRole(StrEnum):
    REQUESTER = "requester"
    REVIEWER = "reviewer"
    WORKER = "worker"


@dataclass(frozen=True, slots=True)
class Session:
    session_id: str
    principal: Principal
    csrf_token: str
    expires_at: datetime
    revoked: bool


@dataclass(frozen=True, slots=True)
class AgentCredential:
    principal: Principal
    expires_at: datetime
    revoked: bool


class SessionStore(Protocol):
    def find_active(self, session_id: str) -> Session | None: ...

    def revoke(self, session_id: str) -> None: ...


class AgentCredentialStore(Protocol):
    def find_by_token_hash(self, token_hash: str) -> AgentCredential | None: ...


class IdentityProvider(Protocol):
    def from_session(self, session_id: str, method: str, csrf_token: str | None) -> Principal | None: ...

    def from_agent_token(self, token: str) -> Principal | None: ...

    def revoke_session(self, session_id: str) -> None: ...


class IdentityResolver:
    """Resolve identity only from store-verified sessions or scoped agent tokens."""

    def __init__(
        self,
        sessions: SessionStore,
        agent_credentials: AgentCredentialStore,
    ) -> None:
        self._sessions = sessions
        self._agent_credentials = agent_credentials

    @staticmethod
    def hash_agent_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def revoke_session(self, session_id: str) -> None:
        self._sessions.revoke(session_id)

    def from_session(self, session_id: str, method: str, csrf_token: str | None) -> Principal | None:
        session = self._sessions.find_active(session_id)
        if session is None or session.revoked or _is_expired(session.expires_at):
            return None
        if not session.principal.verified or session.principal.auth_method != "session":
            return None
        if method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            if not csrf_token or not session.csrf_token or not hmac.compare_digest(csrf_token, session.csrf_token):
                return None
        return session.principal

    def from_agent_token(self, token: str) -> Principal | None:
        if not token:
            return None
        credential = self._agent_credentials.find_by_token_hash(self.hash_agent_token(token))
        if credential is None or credential.revoked or _is_expired(credential.expires_at):
            return None
        principal = credential.principal
        if not principal.verified or principal.auth_method != "agent_token":
            return None
        if principal.technical_roles != frozenset({TechnicalRole.WORKER}) or principal.product_roles:
            return None
        if not principal.scopes:
            return None
        return principal


def generate_agent_token() -> str:
    """Generate a 256-bit random bearer token; persist only its SHA-256 hash."""
    return secrets.token_urlsafe(32)


def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None or expires_at.utcoffset() is None:
        return True
    return expires_at.astimezone(timezone.utc) <= _now()


def _now() -> datetime:
    return datetime.now(timezone.utc)
