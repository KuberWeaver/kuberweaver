from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Deployment:
    deployment_id: str
    pool_id: str
    created_by: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DeploymentRevision:
    deployment_id: str
    revision: int
    plan_id: str
    operation: str
    digest: str
    document: dict[str, object]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Decision:
    decision_id: str
    deployment_id: str
    revision: int
    plan_id: str
    operation: str
    digest: str
    reviewer_id: str
    decision: str
    expires_at: datetime
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Job:
    job_id: str
    deployment_id: str
    revision: int
    plan_id: str
    operation: str
    digest: str
    decision_id: str | None
    idempotency_key: str
    actor_id: str
    state: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class OwnedResource:
    resource_id: str
    deployment_id: str
    job_id: str
    provider: str
    external_id: str
    resource_type: str
    attributes: dict[str, object]
    created_at: datetime
    retired_at: datetime | None


@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_id: int
    actor_id: str
    deployment_id: str | None
    revision: int | None
    job_id: str | None
    operation: str | None
    event_type: str
    outcome: str
    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class StoredPrincipal:
    actor_id: str
    pool_id: str
    product_roles: frozenset[str]
    technical_roles: frozenset[str]
    scopes: frozenset[str]
    auth_method: str
    verified: bool


@dataclass(frozen=True, slots=True)
class StoredSession:
    session_id: str
    principal: StoredPrincipal
    csrf_token: str
    expires_at: datetime
    revoked: bool


@dataclass(frozen=True, slots=True)
class StoredAgentCredential:
    principal: StoredPrincipal
    expires_at: datetime
    revoked: bool
