import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.storage.database import PostgresDatabase, discover_migrations
from app.storage.identity_store import PostgresAgentCredentialStore, PostgresSessionStore
from app.storage.models import Decision, StoredPrincipal


def test_decision_model_uses_contract_field_name() -> None:
    now = datetime.now(timezone.utc)
    decision = Decision(
        decision_id="decision-a",
        deployment_id="demo-a",
        revision=1,
        plan_id="plan-a",
        operation="apply",
        digest="sha256:" + "a" * 64,
        reviewer_id="reviewer-a",
        decision="approved",
        expires_at=now,
        created_at=now,
    )

    assert decision.decision == "approved"


def test_discover_migrations_orders_versioned_sql_files(tmp_path: Path) -> None:
    (tmp_path / "0002_add_jobs.sql").write_text("CREATE TABLE jobs (id text);")
    (tmp_path / "0001_initial.sql").write_text("CREATE TABLE deployments (id text);")
    (tmp_path / "README.md").write_text("ignored")

    migrations = discover_migrations(tmp_path)

    assert [migration.version for migration in migrations] == [1, 2]
    assert [migration.name for migration in migrations] == ["0001_initial", "0002_add_jobs"]
    assert migrations[0].checksum == hashlib.sha256(b"CREATE TABLE deployments (id text);").hexdigest()
    assert migrations[0].sql == "CREATE TABLE deployments (id text);"


def test_discover_migrations_rejects_duplicate_versions(tmp_path: Path) -> None:
    (tmp_path / "0001_initial.sql").write_text("SELECT 1;")
    (tmp_path / "0001_repeat.sql").write_text("SELECT 2;")

    with pytest.raises(ValueError, match="duplicate migration version 1"):
        discover_migrations(tmp_path)


def test_discover_migrations_rejects_invalid_migration_filename(tmp_path: Path) -> None:
    (tmp_path / "initial.sql").write_text("SELECT 1;")

    with pytest.raises(ValueError, match="invalid migration filename"):
        discover_migrations(tmp_path)


def test_session_store_rejects_naive_expiration_before_connecting() -> None:
    database = PostgresDatabase("postgresql://not-used")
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
        PostgresSessionStore(database).create(
            session_id="session-a",
            principal=principal,
            csrf_token="csrf-fixture",
            expires_at=datetime.now() + timedelta(minutes=5),
        )


def test_agent_store_rejects_plaintext_or_malformed_token_lookup() -> None:
    database = PostgresDatabase("postgresql://not-used")
    store = PostgresAgentCredentialStore(database)
    principal = StoredPrincipal(
        actor_id="worker-a",
        pool_id="pool-a",
        product_roles=frozenset(),
        technical_roles=frozenset({"worker"}),
        scopes=frozenset({"pool:pool-a:job:read"}),
        auth_method="agent_token",
        verified=True,
    )

    with pytest.raises(ValueError, match="SHA-256"):
        store.create(
            token_hash="plaintext-agent-token",
            principal=principal,
            expires_at=datetime.now().astimezone() + timedelta(minutes=5),
        )
    assert store.find_by_token_hash("plaintext-agent-token") is None


def test_agent_store_rejects_naive_expiration_before_connecting() -> None:
    database = PostgresDatabase("postgresql://not-used")
    principal = StoredPrincipal(
        actor_id="worker-a",
        pool_id="pool-a",
        product_roles=frozenset(),
        technical_roles=frozenset({"worker"}),
        scopes=frozenset({"pool:pool-a:job:read"}),
        auth_method="agent_token",
        verified=True,
    )

    with pytest.raises(ValueError, match="timezone-aware"):
        PostgresAgentCredentialStore(database).create(
            token_hash="a" * 64,
            principal=principal,
            expires_at=datetime.now() + timedelta(minutes=5),
        )
