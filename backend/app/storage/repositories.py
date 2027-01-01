from __future__ import annotations

from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from app.storage.database import PostgresDatabase
from app.storage.models import (
    AuditEvent,
    Decision,
    Deployment,
    DeploymentRevision,
    Job,
    OwnedResource,
)

def _required_row(row: dict[str, object] | None, record_name: str) -> dict[str, object]:
    if row is None:
        raise RuntimeError(f"PostgreSQL did not return the created {record_name}")
    return row


def _aware_utc(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value.astimezone(timezone.utc)


class DeploymentRepository:
    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(self, *, deployment_id: str, pool_id: str, created_by: str) -> Deployment:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO deployments (deployment_id, pool_id, created_by)
                VALUES (%s, %s, %s)
                RETURNING deployment_id, pool_id, created_by, created_at
                """,
                (deployment_id, pool_id, created_by),
            ).fetchone()
        return Deployment(**_required_row(row, "deployment"))

    def find(self, deployment_id: str) -> Deployment | None:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT deployment_id, pool_id, created_by, created_at
                FROM deployments
                WHERE deployment_id = %s
                """,
                (deployment_id,),
            ).fetchone()
        return Deployment(**row) if row is not None else None


class RevisionRepository:
    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(
        self,
        *,
        deployment_id: str,
        revision: int,
        plan_id: str,
        operation: str,
        digest: str,
        document: dict[str, object],
    ) -> DeploymentRevision:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO deployment_revisions
                    (deployment_id, revision, plan_id, operation, digest, document)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING deployment_id, revision, plan_id, operation, digest, document, created_at
                """,
                (deployment_id, revision, plan_id, operation, digest, Jsonb(document)),
            ).fetchone()
        return DeploymentRevision(**_required_row(row, "deployment revision"))

    def find(self, deployment_id: str, revision: int) -> DeploymentRevision | None:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT deployment_id, revision, plan_id, operation, digest, document, created_at
                FROM deployment_revisions
                WHERE deployment_id = %s AND revision = %s
                """,
                (deployment_id, revision),
            ).fetchone()
        return DeploymentRevision(**row) if row is not None else None


class DecisionRepository:
    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(
        self,
        *,
        decision_id: str,
        deployment_id: str,
        revision: int,
        plan_id: str,
        operation: str,
        digest: str,
        reviewer_id: str,
        decision: str,
        expires_at: datetime,
    ) -> Decision:
        expires_at = _aware_utc(expires_at, "expires_at")
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO decisions
                    (decision_id, deployment_id, revision, plan_id, operation, digest,
                     reviewer_id, decision, expires_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING decision_id, deployment_id, revision, plan_id, operation, digest,
                          reviewer_id, decision, expires_at, created_at
                """,
                (
                    decision_id,
                    deployment_id,
                    revision,
                    plan_id,
                    operation,
                    digest,
                    reviewer_id,
                    decision,
                    expires_at,
                ),
            ).fetchone()
        return Decision(**_required_row(row, "decision"))

    def find(self, decision_id: str) -> Decision | None:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT decision_id, deployment_id, revision, plan_id, operation, digest,
                       reviewer_id, decision, expires_at, created_at
                FROM decisions
                WHERE decision_id = %s
                """,
                (decision_id,),
            ).fetchone()
        return Decision(**row) if row is not None else None


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for a different request."""


class JobRepository:
    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(
        self,
        *,
        job_id: str,
        deployment_id: str,
        revision: int,
        plan_id: str,
        operation: str,
        digest: str,
        decision_id: str | None,
        idempotency_key: str,
        actor_id: str,
        state: str,
    ) -> Job:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO jobs
                    (job_id, deployment_id, revision, plan_id, operation, digest, decision_id,
                     idempotency_key, actor_id, state)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (deployment_id, idempotency_key) DO NOTHING
                RETURNING job_id, deployment_id, revision, plan_id, operation, digest, decision_id,
                          idempotency_key, actor_id, state, created_at, updated_at
                """,
                (
                    job_id,
                    deployment_id,
                    revision,
                    plan_id,
                    operation,
                    digest,
                    decision_id,
                    idempotency_key,
                    actor_id,
                    state,
                ),
            ).fetchone()
            if row is None:
                existing = connection.execute(
                    """
                    SELECT job_id, deployment_id, revision, plan_id, operation, digest, decision_id,
                           idempotency_key, actor_id, state, created_at, updated_at
                    FROM jobs
                    WHERE deployment_id = %s AND idempotency_key = %s
                    FOR UPDATE
                    """,
                    (deployment_id, idempotency_key),
                ).fetchone()
                if existing is None:
                    raise RuntimeError("Idempotent job conflict disappeared before it could be read")
                request_identity = (
                    revision,
                    plan_id,
                    operation,
                    digest,
                    actor_id,
                )
                existing_identity = (
                    existing["revision"],
                    existing["plan_id"],
                    existing["operation"],
                    existing["digest"],
                    existing["actor_id"],
                )
                if existing_identity != request_identity:
                    raise IdempotencyConflict(
                        "idempotency key already belongs to a different deployment request"
                    )
                return Job(**existing)

            connection.execute(
                """
                INSERT INTO audit_events
                    (actor_id, deployment_id, revision, job_id, operation, event_type, outcome)
                VALUES (%s, %s, %s, %s, %s, 'job.created', %s)
                """,
                (actor_id, deployment_id, revision, job_id, operation, state),
            )
        return Job(**row)

    def find(self, job_id: str) -> Job | None:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT job_id, deployment_id, revision, plan_id, operation, digest, decision_id,
                       idempotency_key, actor_id, state, created_at, updated_at
                FROM jobs
                WHERE job_id = %s
                """,
                (job_id,),
            ).fetchone()
        return Job(**row) if row is not None else None


class OwnedResourceRepository:
    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def create(
        self,
        *,
        resource_id: str,
        deployment_id: str,
        job_id: str,
        provider: str,
        external_id: str,
        resource_type: str,
        attributes: dict[str, object] | None = None,
    ) -> OwnedResource:
        with self._database.connection() as connection:
            row = connection.execute(
                """
                INSERT INTO owned_resources
                    (resource_id, deployment_id, job_id, provider, external_id, resource_type,
                     attributes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING resource_id, deployment_id, job_id, provider, external_id,
                          resource_type, attributes, created_at, retired_at
                """,
                (
                    resource_id,
                    deployment_id,
                    job_id,
                    provider,
                    external_id,
                    resource_type,
                    Jsonb(attributes or {}),
                ),
            ).fetchone()
        return OwnedResource(**_required_row(row, "owned resource"))

    def find_by_deployment(self, deployment_id: str) -> tuple[OwnedResource, ...]:
        with self._database.connection() as connection:
            rows = connection.execute(
                """
                SELECT resource_id, deployment_id, job_id, provider, external_id, resource_type,
                       attributes, created_at, retired_at
                FROM owned_resources
                WHERE deployment_id = %s
                ORDER BY created_at, resource_id
                """,
                (deployment_id,),
            ).fetchall()
        return tuple(OwnedResource(**row) for row in rows)


class AuditRepository:
    def __init__(self, database: PostgresDatabase) -> None:
        self._database = database

    def list_for_deployment(self, deployment_id: str) -> tuple[AuditEvent, ...]:
        with self._database.connection() as connection:
            rows = connection.execute(
                """
                SELECT event_id, actor_id, deployment_id, revision, job_id, operation,
                       event_type, outcome, occurred_at
                FROM audit_events
                WHERE deployment_id = %s
                ORDER BY occurred_at, event_id
                """,
                (deployment_id,),
            ).fetchall()
        return tuple(AuditEvent(**row) for row in rows)
