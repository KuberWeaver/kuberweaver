# KuberWeaver

KuberWeaver is a self-hosted control plane for small infrastructure teams that manage their own servers. It is designed to turn requests for temporary environments into deployments that can be reviewed, tracked and removed, without replacing the infrastructure already in place.

When a request moves through tickets and separate scripts, it can be hard to tell what will change, what it will cost, who approved it and what is still running. KuberWeaver brings those decisions and their evidence into one workflow.

## From request to verified removal

1. **Compose a deployment.** Choose resource and service modules from a catalog and combine them into a reusable **blueprint**. Select a connector for an authorized target on existing infrastructure.
2. **Preview the plan and estimated cost.** Review what will change and the estimated monthly cost before making a decision. The estimate comes from declared module costs; it is not measured billing data.
3. **Approve the exact plan.** A separate human reviewer approves an immutable plan revision. No execution starts without approval, and a change to the approved plan requires a new decision.
4. **Execute and verify.** Run the approved plan, check the deployed service and record the result in the inventory and audit log under its deployment ID.
5. **Decommission by deployment ID.** For an approved removal, target only the resources owned by that deployment. Verify their removal without affecting other deployments.

## First milestone: a temporary web service

The MVP is a lab demonstration on an existing, authorized target. It is intended to show that an operator can request a temporary web service through the CLI and the self-hosted API, that unapproved or changed plans are rejected before execution, and that an HTTP check and an isolated teardown produce evidence tied to the deployment.

The planned command for the KuberWeaver CLI is `kwi`.

Public-cloud provisioning, container orchestration, Windows support and high availability are outside this first milestone. A production web portal is not required for the CLI pilot.

## Architecture and repository layout

The design uses one API for authorization, planning and execution. Both the CLI and the frontend go through it rather than calling infrastructure providers directly. Provider-specific tools, such as OpenTofu for provisioning and Ansible for configuring services, sit behind execution adapters. Credentials stay out of plans, logs and client responses.

These directories document where each part of the design belongs. A directory containing only `.gitkeep` is a placeholder, not an implemented feature.

- `backend/` — the control plane API and its rules: authorization, planning, approval, execution, inventory and audit.
- `frontend/` — the operator interface for requesting deployments, reviewing plans and following jobs through the API.
- `modules/` — the catalog of reusable infrastructure and service definitions, with their parameters and declared costs.
  - `modules/ressources/` — definitions of infrastructure resources to provision, such as a virtual machine.
  - `modules/services/` — definitions of software to configure on a resource, such as a web server.
- `blueprints/` — reusable recipes that combine modules into a deployment and describe dependencies between them, for example configuring a web server after provisioning its VM.
- `extensions/` — plugins that add capabilities such as connectors for infrastructure targets without changing the backend core.
- `tests/` — checks for the deployment lifecycle, including rejecting unapproved or altered plans, verifying the deployed service and confirming that removal leaves other deployments untouched.

## Local development environment

### Prerequisites

- Docker Engine or Docker Desktop
- Docker Compose

### Start PostgreSQL

Copy `.env.example` to `.env`, then run:

```bash
docker compose -f compose.dev.yaml up -d --wait
```

### Optional database administration

Start PostgreSQL with pgAdmin:

```bash
docker compose -f compose.dev.yaml --profile tools up -d --wait
```

pgAdmin is available at http://localhost:5050.
Use the credentials defined in `.env`.

The KuberWeaver database connection is preconfigured.
Use `KUBERWEAVER_DB_PASSWORD` to connect.

### Database connection

| Parameter | Value |
| --- | --- |
| Host | `127.0.0.1` |
| Port | `5432` by default |
| Database | `kuberweaver_dev` |
| Username | `kuberweaver` |
| Password | `KUBERWEAVER_DB_PASSWORD` |

### Stop the environment

```bash
docker compose -f compose.dev.yaml --profile tools down
```

Database data is preserved across container recreation.

### Reset the development environment

Warning: this permanently deletes local PostgreSQL data
and pgAdmin configuration.

```bash
docker compose -f compose.dev.yaml --profile tools down -v
```

### Security

This environment is intended for local development only.
Published ports are bound to the loopback interface.
Never use production credentials or data in this environment.
Do not commit `.env` files.

## Contributing

- [AGENTS.md](AGENTS.md) — architecture and engineering practices.
- [CONTRIBUTING.md](CONTRIBUTING.md) — branch, review and test conventions.
- [SUPPORT.md](SUPPORT.md) and [SECURITY.md](SECURITY.md) — how to report issues.
- [LICENSE](LICENSE) and [COMMERCIAL-LICENSE.md](COMMERCIAL-LICENSE.md) — licensing terms.

## Local containerized control plane

This environment builds and runs a local release candidate.
It is not intended for production deployment.

It is independent of `compose.dev.yaml` and uses its own
PostgreSQL volume.

Copy `.env.example` to `.env` if it does not already exist.

### Build and start

```bash
docker compose -f compose.local.yaml config --quiet
docker compose -f compose.local.yaml up -d --build --wait
```

The web interface is available at http://localhost:8080
by default. The port can be configured through `LOCAL_PORT`.

### Supported architecture

The local release candidate has been validated on `linux/amd64`.
Other architectures have not been tested yet.

### Verify services

```bash
docker compose -f compose.local.yaml ps
curl -fsS http://localhost:8080/healthz
curl -fsS http://localhost:8080/api/health
```

The frontend and API health endpoints verify process liveness.
They do not guarantee application-level database readiness.

### Stop

```bash
docker compose -f compose.local.yaml down
```

PostgreSQL data is preserved across container recreation.

### Security

- Application containers run as non-root.
- Application containers use read-only root filesystems.
- Unnecessary Linux capabilities are dropped.
- Only the frontend port is published on the loopback interface.
- PostgreSQL and the backend are not directly exposed.
- Base images are pinned by digest.
- Never use production credentials or data.
- Do not commit `.env` files.