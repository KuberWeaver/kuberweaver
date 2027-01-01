from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
_MIGRATION_NAME = re.compile(r"^(?P<version>[0-9]{4})_(?P<name>[a-z0-9_]+)$")
_MIGRATION_LOCK_NAME = "kuberweaver.backend.schema-migrations"


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    path: Path
    checksum: str
    sql: str


def discover_migrations(directory: Path = DEFAULT_MIGRATIONS_DIR) -> tuple[Migration, ...]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Migration directory does not exist: {directory}")

    migrations: list[Migration] = []
    seen_versions: set[int] = set()
    for path in sorted(directory.glob("*.sql")):
        match = _MIGRATION_NAME.fullmatch(path.stem)
        if match is None:
            raise ValueError(f"invalid migration filename: {path.name}")

        version = int(match.group("version"))
        if version in seen_versions:
            raise ValueError(f"duplicate migration version {version}")
        seen_versions.add(version)

        content = path.read_bytes()
        if not content.strip():
            raise ValueError(f"migration is empty: {path.name}")
        try:
            sql = content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError(f"migration is not UTF-8: {path.name}") from error
        migrations.append(
            Migration(
                version=version,
                name=path.stem,
                path=path,
                checksum=hashlib.sha256(content).hexdigest(),
                sql=sql,
            )
        )

    return tuple(sorted(migrations, key=lambda migration: migration.version))


class PostgresDatabase:
    """Small connection and migration boundary for PostgreSQL repositories."""

    def __init__(
        self,
        dsn: str,
        *,
        migrations_dir: Path = DEFAULT_MIGRATIONS_DIR,
        connect_kwargs: Mapping[str, Any] | None = None,
    ) -> None:
        if not dsn.strip():
            raise ValueError("A PostgreSQL DSN is required")
        self.dsn = dsn
        self.migrations_dir = migrations_dir
        self._connect_kwargs = dict(connect_kwargs or {})

    @property
    def connect_kwargs(self) -> Mapping[str, Any]:
        return dict(self._connect_kwargs)

    @contextmanager
    def connection(
        self,
        *,
        autocommit: bool = False,
    ) -> Iterator[psycopg.Connection[dict_row]]:
        kwargs = dict(self._connect_kwargs)
        kwargs["row_factory"] = dict_row
        kwargs["autocommit"] = autocommit
        with psycopg.connect(self.dsn, **kwargs) as connection:
            yield connection

    def _read_applied_migrations(
        self,
        connection: psycopg.Connection[dict_row],
        migrations: tuple[Migration, ...],
    ) -> dict[int, tuple[str, str]]:
        applied_rows = connection.execute(
            "SELECT version, name, checksum FROM schema_migrations ORDER BY version"
        ).fetchall()
        applied = {
            row["version"]: (row["name"], row["checksum"])
            for row in applied_rows
        }
        known = {migration.version: migration for migration in migrations}

        unknown = {
            version: name_checksum[0]
            for version, name_checksum in applied.items()
            if version not in known
        }
        if unknown:
            raise RuntimeError(f"Database contains unknown migrations: {unknown}")
        for version, (name, checksum) in applied.items():
            migration = known[version]
            if migration.name != name:
                raise RuntimeError(
                    f"Migration {version:04d} name mismatch: database has {name}, "
                    f"code has {migration.name}"
                )
            if migration.checksum != checksum:
                raise RuntimeError(f"Migration {migration.name} was modified after application")

        applied_versions = set(applied)
        ordered_versions = [migration.version for migration in migrations]
        applied_in_order = [version for version in ordered_versions if version in applied_versions]
        if applied_in_order != ordered_versions[: len(applied_in_order)]:
            raise RuntimeError("Migration history is not an applied prefix")
        return applied

    def migrate(self) -> tuple[int, ...]:
        migrations = discover_migrations(self.migrations_dir)
        if not migrations:
            raise RuntimeError(f"No SQL migrations found in {self.migrations_dir}")

        newly_applied: list[int] = []
        with self.connection(autocommit=True) as connection:
            with connection.transaction():
                connection.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (_MIGRATION_LOCK_NAME,),
                )
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version integer PRIMARY KEY,
                        name text NOT NULL UNIQUE,
                        checksum text NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
                        applied_at timestamptz NOT NULL DEFAULT now()
                    )
                    """
                )
                self._read_applied_migrations(connection, migrations)

            for migration in migrations:
                with connection.transaction():
                    connection.execute(
                        "SELECT pg_advisory_xact_lock(hashtext(%s))",
                        (_MIGRATION_LOCK_NAME,),
                    )
                    applied = self._read_applied_migrations(connection, migrations)
                    applied_versions = set(applied)
                    if migration.version in applied_versions:
                        continue
                    if applied_versions and migration.version < max(applied_versions):
                        raise RuntimeError(
                            f"Cannot apply migration {migration.name} before a later applied migration"
                        )
                    connection.execute(migration.sql, prepare=False)
                    connection.execute(
                        "INSERT INTO schema_migrations (version, name, checksum) "
                        "VALUES (%s, %s, %s)",
                        (migration.version, migration.name, migration.checksum),
                    )
                    newly_applied.append(migration.version)

        return tuple(newly_applied)
