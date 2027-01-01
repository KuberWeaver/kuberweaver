from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

from app.storage.database import PostgresDatabase
from app.storage.models import StoredAgentCredential, StoredPrincipal, StoredSession

_TOKEN_HASH = re.compile(r"^[0-9a-f]{64}$")


def _session_id_hash(session_id: str) -> str:
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("expires_at must be timezone-aware")
    return value.astimezone(timezone.utc)


def _role_values(roles: frozenset[str]) -> list[str]:
    return sorted(str(role) for role in roles)


def _principal_from_row(row: dict[str, object], auth_method: str) -> StoredPrincipal:
    return StoredPrincipal(
        actor_id=row["actor_id"],
        pool_id=row["pool_id"],
        product_roles=frozenset(row["product_roles"]),
        technical_roles=frozenset(row["technical_roles"]),
        scopes=frozenset(row["scopes"]),
        auth_method=auth_method,
        verified=row["verified"],
    )


class PostgresSessionStore:
    """PostgreSQL implementation of the #25 SessionStore shape."""

    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(
        self,
        *,
        session_id: str,
        principal: StoredPrincipal,
        csrf_token: str,
        expires_at: datetime,
    ) -> StoredSession:
        if principal.auth_method != "session":
            raise ValueError("A session store requires a session principal")
        expires_at = _aware_utc(expires_at)
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO human_sessions
                    (session_id_hash, actor_id, pool_id, product_roles, technical_roles, scopes,
                     csrf_token, expires_at, verified)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING actor_id, pool_id, product_roles, technical_roles, scopes,
                          csrf_token, expires_at, revoked, verified
                """,
                (
                    _session_id_hash(session_id),
                    principal.actor_id,
                    principal.pool_id,
                    _role_values(principal.product_roles),
                    _role_values(principal.technical_roles),
                    _role_values(principal.scopes),
                    csrf_token,
                    expires_at,
                    principal.verified,
                ),
            ).fetchone()
        if row is None:
            raise RuntimeError("PostgreSQL did not return the created session")
        return StoredSession(
            session_id=session_id,
            principal=_principal_from_row(row, "session"),
            csrf_token=row["csrf_token"],
            expires_at=row["expires_at"],
            revoked=row["revoked"],
        )

    def find_active(self, session_id: str) -> StoredSession | None:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT actor_id, pool_id, product_roles, technical_roles, scopes,
                       csrf_token, expires_at, revoked, verified
                FROM human_sessions
                WHERE session_id_hash = %s AND NOT revoked AND expires_at > now()
                """,
                (_session_id_hash(session_id),),
            ).fetchone()
        if row is None:
            return None
        return StoredSession(
            session_id=session_id,
            principal=_principal_from_row(row, "session"),
            csrf_token=row["csrf_token"],
            expires_at=row["expires_at"],
            revoked=row["revoked"],
        )

    def revoke(self, session_id: str) -> None:
        with self._database.connection() as connection:
            connection.execute(
                "UPDATE human_sessions SET revoked = true WHERE session_id_hash = %s",
                (_session_id_hash(session_id),),
            )


class PostgresAgentCredentialStore:
    """PostgreSQL implementation of the #25 AgentCredentialStore shape."""

    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(
        self,
        *,
        token_hash: str,
        principal: StoredPrincipal,
        expires_at: datetime,
    ) -> StoredAgentCredential:
        if not _TOKEN_HASH.fullmatch(token_hash):
            raise ValueError("token_hash must be a lowercase SHA-256 hex digest")
        if principal.auth_method != "agent_token":
            raise ValueError("An agent credential store requires an agent-token principal")
        expires_at = _aware_utc(expires_at)
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO agent_credentials
                    (token_hash, actor_id, pool_id, product_roles, technical_roles, scopes,
                     expires_at, verified)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING actor_id, pool_id, product_roles, technical_roles, scopes,
                          expires_at, revoked, verified
                """,
                (
                    token_hash,
                    principal.actor_id,
                    principal.pool_id,
                    _role_values(principal.product_roles),
                    _role_values(principal.technical_roles),
                    _role_values(principal.scopes),
                    expires_at,
                    principal.verified,
                ),
            ).fetchone()
        if row is None:
            raise RuntimeError("PostgreSQL did not return the created agent credential")
        return StoredAgentCredential(
            principal=_principal_from_row(row, "agent_token"),
            expires_at=row["expires_at"],
            revoked=row["revoked"],
        )

    def revoke(self, token_hash: str) -> None:
        if not _TOKEN_HASH.fullmatch(token_hash):
            return
        with self._database.connection() as connection:
            connection.execute(
                "UPDATE agent_credentials SET revoked = true WHERE token_hash = %s",
                (token_hash,),
            )

    def find_by_token_hash(self, token_hash: str) -> StoredAgentCredential | None:
        if not _TOKEN_HASH.fullmatch(token_hash):
            return None
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT actor_id, pool_id, product_roles, technical_roles, scopes,
                       expires_at, revoked, verified
                FROM agent_credentials
                WHERE token_hash = %s AND NOT revoked AND expires_at > now()
                """,
                (token_hash,),
            ).fetchone()
        if row is None:
            return None
        return StoredAgentCredential(
            principal=_principal_from_row(row, "agent_token"),
            expires_at=row["expires_at"],
            revoked=row["revoked"],
        )
