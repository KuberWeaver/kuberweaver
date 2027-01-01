from __future__ import annotations

import hashlib
import os
import uuid
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from app.storage.database import PostgresDatabase
from app.storage.identity_store import PostgresAgentCredentialStore, PostgresSessionStore
from app.storage.models import StoredPrincipal
from app.storage.repositories import (
    AuditRepository,
    DecisionRepository,
    DeploymentRepository,
    IdempotencyConflict,
    JobRepository,
    OwnedResourceRepository,
    RevisionRepository,
)


@pytest.fixture
def postgres_database() -> Iterator[PostgresDatabase]:
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_DATABASE_URL to a disposable local PostgreSQL database")

    schema = f"kwi_test_{uuid.uuid4().hex}"
    with psycopg.connect(dsn, autocommit=True) as admin:
        if admin.info.dbname is None or not (
            admin.info.dbname.endswith("_test") or admin.info.dbname.endswith("_dev")
        ):
            pytest.fail("TEST_DATABASE_URL must target a database ending in _test or _dev")
        if admin.info.host not in {None, "", "localhost", "127.0.0.1", "::1"}:
            pytest.fail("Storage integration tests are restricted to a local PostgreSQL host")
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))

    connect_kwargs = {"options": f"-c search_path={schema}"}
    database = PostgresDatabase(dsn, connect_kwargs=connect_kwargs)
    try:
        yield database
    finally:
        with psycopg.connect(dsn, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_migration_is_repeatable_and_deployment_survives_new_connection(
    postgres_database: PostgresDatabase,
) -> None:
    assert postgres_database.migrate() == (1,)
    assert postgres_database.migrate() == ()

    created = DeploymentRepository(postgres_database).create(
        deployment_id="demo-a",
        pool_id="pool-a",
        created_by="human-a",
    )
    restarted_database = PostgresDatabase(
        postgres_database.dsn,
        connect_kwargs=postgres_database.connect_kwargs,
    )

    assert DeploymentRepository(restarted_database).find("demo-a") == created


def _seed_revision(
    database: PostgresDatabase,
    *,
    deployment_id: str,
    revision: int,
    plan_id: str,
    operation: str = "apply",
    digest: str | None = None,
):
    database.migrate()
    DeploymentRepository(database).create(
        deployment_id=deployment_id,
        pool_id=f"pool-{deployment_id}",
        created_by="requester-a",
    )
    return RevisionRepository(database).create(
        deployment_id=deployment_id,
        revision=revision,
        plan_id=plan_id,
        operation=operation,
        digest=digest or f"sha256:{revision:064x}",
        document={"plan_id": plan_id, "operation": operation},
    )


def test_modified_applied_migration_fails_checksum_validation(
    postgres_database: PostgresDatabase,
    tmp_path: Path,
) -> None:
    migration_path = tmp_path / "0001_create_checksum_probe.sql"
    original_sql = "CREATE TABLE checksum_probe (id integer);"
    migration_path.write_text(original_sql)
    database = PostgresDatabase(
        postgres_database.dsn,
        migrations_dir=tmp_path,
        connect_kwargs=postgres_database.connect_kwargs,
    )
    assert database.migrate() == (1,)

    migration_path.write_text("SELECT 1;")

    with pytest.raises(RuntimeError, match="was modified after application"):
        database.migrate()

    with postgres_database.connection() as connection:
        stored = connection.execute(
            "SELECT checksum FROM schema_migrations WHERE version = 1"
        ).fetchone()
        column = connection.execute(
            """
            SELECT data_type FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'checksum_probe'
              AND column_name = 'id'
            """
        ).fetchone()

    assert stored["checksum"] == hashlib.sha256(original_sql.encode()).hexdigest()
    assert column["data_type"] == "integer"


def test_failed_migration_rolls_back_only_its_own_version(
    postgres_database: PostgresDatabase,
    tmp_path: Path,
) -> None:
    (tmp_path / "0001_create_first.sql").write_text(
        "CREATE TABLE migration_probe_1 (id integer);"
    )
    (tmp_path / "0002_create_then_fail.sql").write_text(
        "CREATE TABLE migration_probe_2 (id integer); SELECT 1 / 0;"
    )
    database = PostgresDatabase(
        postgres_database.dsn,
        migrations_dir=tmp_path,
        connect_kwargs=postgres_database.connect_kwargs,
    )

    with pytest.raises(psycopg.errors.DivisionByZero):
        database.migrate()

    with postgres_database.connection() as connection:
        applied = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall()
        first_table = connection.execute("SELECT to_regclass('migration_probe_1') AS name").fetchone()
        failed_table = connection.execute(
            "SELECT to_regclass('migration_probe_2') AS name"
        ).fetchone()

    assert [row["version"] for row in applied] == [1]
    assert first_table["name"] == "migration_probe_1"
    assert failed_table["name"] is None


def test_workflow_records_survive_new_repository_connections(
    postgres_database: PostgresDatabase,
) -> None:
    revision = _seed_revision(
        postgres_database,
        deployment_id="demo-a",
        revision=1,
        plan_id="plan-a",
    )
    decision = DecisionRepository(postgres_database).create(
        decision_id="decision-a",
        deployment_id=revision.deployment_id,
        revision=revision.revision,
        plan_id=revision.plan_id,
        operation=revision.operation,
        digest=revision.digest,
        reviewer_id="reviewer-a",
        decision="approved",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )
    job = JobRepository(postgres_database).create(
        job_id="job-a",
        deployment_id=revision.deployment_id,
        revision=revision.revision,
        plan_id=revision.plan_id,
        operation=revision.operation,
        digest=revision.digest,
        decision_id=decision.decision_id,
        idempotency_key="apply-a",
        actor_id="requester-a",
        state="approved",
    )
    resource = OwnedResourceRepository(postgres_database).create(
        resource_id="resource-a",
        deployment_id=revision.deployment_id,
        job_id=job.job_id,
        provider="fixture-provider",
        external_id="vm-a",
        resource_type="vm",
        attributes={"name": "demo-a-vm"},
    )
    restarted_database = PostgresDatabase(
        postgres_database.dsn,
        connect_kwargs=postgres_database.connect_kwargs,
    )

    assert DeploymentRepository(restarted_database).find("demo-a") is not None
    assert RevisionRepository(restarted_database).find("demo-a", 1) == revision
    assert DecisionRepository(restarted_database).find("decision-a") == decision
    assert JobRepository(restarted_database).find("job-a") == job
    assert OwnedResourceRepository(restarted_database).find_by_deployment("demo-a") == (resource,)


def test_revision_is_immutable_in_postgresql(postgres_database: PostgresDatabase) -> None:
    revision = _seed_revision(
        postgres_database,
        deployment_id="demo-a",
        revision=1,
        plan_id="plan-a",
    )

    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        with postgres_database.connection() as connection:
            connection.execute(
                "UPDATE deployment_revisions SET digest = %s WHERE deployment_id = %s AND revision = %s",
                ("sha256:" + "f" * 64, revision.deployment_id, revision.revision),
            )

    assert RevisionRepository(postgres_database).find("demo-a", 1) == revision


def test_duplicate_job_returns_existing_and_keeps_audit_event(
    postgres_database: PostgresDatabase,
) -> None:
    revision = _seed_revision(
        postgres_database,
        deployment_id="demo-a",
        revision=1,
        plan_id="plan-a",
    )
    decision = DecisionRepository(postgres_database).create(
        decision_id="decision-a",
        deployment_id=revision.deployment_id,
        revision=revision.revision,
        plan_id=revision.plan_id,
        operation=revision.operation,
        digest=revision.digest,
        reviewer_id="reviewer-a",
        decision="approved",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )
    jobs = JobRepository(postgres_database)
    job = jobs.create(
        job_id="job-a",
        deployment_id=revision.deployment_id,
        revision=revision.revision,
        plan_id=revision.plan_id,
        operation=revision.operation,
        digest=revision.digest,
        decision_id=decision.decision_id,
        idempotency_key="apply-a",
        actor_id="requester-a",
        state="approved",
    )

    duplicate = jobs.create(
        job_id="job-b",
        deployment_id=revision.deployment_id,
        revision=revision.revision,
        plan_id=revision.plan_id,
        operation=revision.operation,
        digest=revision.digest,
        decision_id=None,
        idempotency_key="apply-a",
        actor_id="requester-a",
        state="pending_approval",
    )

    assert duplicate == job
    events = AuditRepository(postgres_database).list_for_deployment("demo-a")
    assert len(events) == 1
    assert events[0].job_id == job.job_id
    assert events[0].actor_id == "requester-a"


def test_idempotency_key_cannot_be_reused_for_another_revision(
    postgres_database: PostgresDatabase,
) -> None:
    revision_a = _seed_revision(
        postgres_database,
        deployment_id="demo-a",
        revision=1,
        plan_id="plan-a",
    )
    revision_b = RevisionRepository(postgres_database).create(
        deployment_id="demo-a",
        revision=2,
        plan_id="plan-b",
        operation="apply",
        digest="sha256:" + "b" * 64,
        document={"plan_id": "plan-b"},
    )
    jobs = JobRepository(postgres_database)
    job = jobs.create(
        job_id="job-a",
        deployment_id=revision_a.deployment_id,
        revision=revision_a.revision,
        plan_id=revision_a.plan_id,
        operation=revision_a.operation,
        digest=revision_a.digest,
        decision_id=None,
        idempotency_key="same-key",
        actor_id="requester-a",
        state="pending_approval",
    )

    with pytest.raises(IdempotencyConflict):
        jobs.create(
            job_id="job-b",
            deployment_id=revision_b.deployment_id,
            revision=revision_b.revision,
            plan_id=revision_b.plan_id,
            operation=revision_b.operation,
            digest=revision_b.digest,
            decision_id=None,
            idempotency_key="same-key",
            actor_id="requester-a",
            state="pending_approval",
        )

    events = AuditRepository(postgres_database).list_for_deployment("demo-a")
    assert len(events) == 1
    assert events[0].job_id == job.job_id


def test_composite_foreign_keys_reject_cross_deployment_job_and_resource_writes(
    postgres_database: PostgresDatabase,
) -> None:
    revision_a = _seed_revision(
        postgres_database,
        deployment_id="demo-a",
        revision=1,
        plan_id="plan-a",
    )
    revision_b = _seed_revision(
        postgres_database,
        deployment_id="demo-b",
        revision=1,
        plan_id="plan-b",
    )
    decision_a = DecisionRepository(postgres_database).create(
        decision_id="decision-a",
        deployment_id=revision_a.deployment_id,
        revision=revision_a.revision,
        plan_id=revision_a.plan_id,
        operation=revision_a.operation,
        digest=revision_a.digest,
        reviewer_id="reviewer-a",
        decision="approved",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        JobRepository(postgres_database).create(
            job_id="job-cross-pool",
            deployment_id=revision_b.deployment_id,
            revision=revision_b.revision,
            plan_id=revision_b.plan_id,
            operation=revision_b.operation,
            digest=revision_b.digest,
            decision_id=decision_a.decision_id,
            idempotency_key="cross-pool-job",
            actor_id="requester-b",
            state="approved",
        )

    job_a = JobRepository(postgres_database).create(
        job_id="job-a",
        deployment_id=revision_a.deployment_id,
        revision=revision_a.revision,
        plan_id=revision_a.plan_id,
        operation=revision_a.operation,
        digest=revision_a.digest,
        decision_id=decision_a.decision_id,
        idempotency_key="apply-a",
        actor_id="requester-a",
        state="approved",
    )
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        OwnedResourceRepository(postgres_database).create(
            resource_id="resource-cross-pool",
            deployment_id=revision_b.deployment_id,
            job_id=job_a.job_id,
            provider="fixture-provider",
            external_id="vm-a",
            resource_type="vm",
            attributes={},
        )


def test_postgres_session_store_finds_and_revokes_verified_session(
    postgres_database: PostgresDatabase,
) -> None:
    postgres_database.migrate()
    principal = StoredPrincipal(
        actor_id="human-a",
        pool_id="pool-a",
        product_roles=frozenset({"user"}),
        technical_roles=frozenset({"requester"}),
        scopes=frozenset(),
        auth_method="session",
        verified=True,
    )
    store = PostgresSessionStore(postgres_database)
    session = store.create(
        session_id="opaque-session-a",
        principal=principal,
        csrf_token="csrf-fixture",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    assert store.find_active(session.session_id) == session
    with postgres_database.connection() as connection:
        columns = connection.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'human_sessions'
            """
        ).fetchall()
    column_names = {column["column_name"] for column in columns}
    assert "session_id_hash" in column_names
    assert "session_id" not in column_names

    store.revoke(session.session_id)
    assert store.find_active(session.session_id) is None


def test_postgres_agent_store_looks_up_only_by_token_hash(
    postgres_database: PostgresDatabase,
) -> None:
    postgres_database.migrate()
    principal = StoredPrincipal(
        actor_id="worker-a",
        pool_id="pool-a",
        product_roles=frozenset(),
        technical_roles=frozenset({"worker"}),
        scopes=frozenset({"pool:pool-a:job:read"}),
        auth_method="agent_token",
        verified=True,
    )
    token_hash = "a" * 64
    store = PostgresAgentCredentialStore(postgres_database)
    credential = store.create(
        token_hash=token_hash,
        principal=principal,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    assert store.find_by_token_hash(token_hash) == credential
    store.revoke(token_hash)
    assert store.find_by_token_hash(token_hash) is None
    with postgres_database.connection() as connection:
        columns = connection.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'agent_credentials'
            """
        ).fetchall()
    assert "token_hash" in {column["column_name"] for column in columns}
    assert "token" not in {column["column_name"] for column in columns}


def test_identity_stores_reject_naive_expiration_timestamps(
    postgres_database: PostgresDatabase,
) -> None:
    principal = StoredPrincipal(
        actor_id="human-a",
        pool_id="pool-a",
        product_roles=frozenset({"user"}),
        technical_roles=frozenset({"requester"}),
        scopes=frozenset(),
        auth_method="session",
        verified=True,
    )

    with pytest.raises(ValueError, match="timezone-aware"):
        PostgresSessionStore(postgres_database).create(
            session_id="naive-session",
            principal=principal,
            csrf_token="csrf-fixture",
            expires_at=datetime.now() + timedelta(minutes=5),
        )
