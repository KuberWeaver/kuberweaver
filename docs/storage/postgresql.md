# PostgreSQL storage boundary

The backend storage layer uses direct parameterized Psycopg queries. It owns durable deployments, immutable plan revisions, approval decisions, job records, owned resources, audit events, human sessions and scoped agent credentials. Workflow policy and provider side effects stay outside the repositories.

## Migrations

Migration files live in `backend/migrations/` and use the `NNNN_lowercase_name.sql` format. `PostgresDatabase.migrate()` takes a PostgreSQL transaction-scoped advisory lock, applies each pending SQL migration, and records its version, name and SHA-256 checksum in `schema_migrations` in the same transaction. Re-running it is a no-op. A changed, missing or out-of-order applied migration is an error.

Migrations are forward-only. Do not edit an applied migration or add an automatic downgrade. The application does not migrate at startup; the deployment operator must run the explicit migration step before starting code that depends on a new schema. Keep changes compatible with the currently deployed application where possible, and use an expand/migrate/contract sequence when a breaking data-shape change is unavoidable.

No backup or restore automation is included. Take and verify a database backup before a production migration. Recovery is a whole-database restore using the operator's PostgreSQL backup tooling; this package does not promise selective row restoration or automatic downgrade.

## Data and identity boundaries

Composite foreign keys bind revisions, decisions, jobs and owned resources to the same deployment. A deployment-scoped idempotency key is unique, and a decision can be linked to at most one job. Revision, decision and audit rows are append-only at the database layer. Job creation and its audit event use one transaction.

The `PostgresSessionStore` exposes the `find_active`/`revoke` shape used by issue #25. It stores only a SHA-256 hash of the opaque session ID. The `PostgresAgentCredentialStore` exposes `find_by_token_hash` and revocation; it accepts and stores only a lowercase SHA-256 digest, never the bearer token. Both require timezone-aware expiration values and persist them as `TIMESTAMPTZ`.

The API does not configure these stores or issue sessions/agent tokens in this slice. Wiring a real `IdentityProvider`, exercising an authenticated request and proving an out-of-pool refusal are still needed before #25 can close.

## Real PostgreSQL tests

The integration tests use a local disposable PostgreSQL database, not the lab. They create a randomly named temporary schema, run migrations there, and drop only that schema after the test. The supplied database must end in `_dev` or `_test` and be local; the connecting role needs permission to create and drop a schema.

From the repository root, start the disposable development database with its development-only settings:

```bash
sudo docker compose --env-file .env.example -f compose.dev.yaml up -d postgres
```

From `backend/`, load those settings and run the complete backend suite against PostgreSQL:

```bash
set -a
. ../.env.example
set +a
export TEST_DATABASE_URL="postgresql://kuberweaver:${KUBERWEAVER_DB_PASSWORD}@127.0.0.1:${POSTGRES_PORT:-5432}/kuberweaver_dev"
uv run pytest
```

The regular `uv run pytest` suite skips these PostgreSQL integration tests when `TEST_DATABASE_URL` is unset. Do not point that variable at production or a shared database. If a custom password contains URL-reserved characters, percent-encode it in the connection URL.
