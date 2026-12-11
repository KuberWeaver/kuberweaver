# KuberWeaver

KuberWeaver is a self-hosted control plane for small infrastructure teams that manage their own servers. It is designed to turn requests for temporary environments into deployments that can be reviewed, tracked and removed, without replacing the infrastructure already in place [3][4].

When a request moves through tickets and separate scripts, it can be hard to tell what will change, what it will cost, who approved it and what is still running. KuberWeaver brings those decisions and their evidence into one workflow [2][4].

## From request to verified removal

1. **Compose a deployment.** Choose resource and service modules from a catalog and combine them into a reusable **blueprint**. Select a connector for an authorized target on existing infrastructure [1][4].
2. **Preview the plan and estimated cost.** Review what will change and the estimated monthly cost before making a decision. The estimate comes from declared module costs; it is not measured billing data [1][4].
3. **Approve the exact plan.** A separate human reviewer approves an immutable plan revision. No execution starts without approval, and a change to the approved plan requires a new decision [1][2][4].
4. **Execute and verify.** Run the approved plan, check the deployed service and record the result in the inventory and audit log under its deployment ID [1][2][4].
5. **Decommission by deployment ID.** For an approved removal, target only the resources owned by that deployment. Verify their removal without affecting other deployments [1][2][4].

## First milestone: a temporary web service

The MVP is a lab demonstration on an existing, authorized target. It is intended to show that an operator can request a temporary web service through the `kw` reference CLI and the self-hosted API, that unapproved or changed plans are rejected before execution, and that an HTTP check and an isolated teardown produce evidence tied to the deployment [2][4].

Public-cloud provisioning, container orchestration, Windows support and high availability are outside this first milestone. A production web portal is not required for the CLI pilot [2][4].

## Architecture and repository layout

The design uses one API for authorization, planning and execution. Both the CLI and the frontend go through it rather than calling infrastructure providers directly. Provider-specific tools, such as OpenTofu for provisioning and Ansible for configuring services, sit behind execution adapters. Credentials stay out of plans, logs and client responses [1][4].

These directories document where each part of the design belongs. A directory containing only `.gitkeep` is a placeholder, not an implemented feature.

- `backend/` — the control plane API and its rules: authorization, planning, approval, execution, inventory and audit.
- `frontend/` — the operator interface for requesting deployments, reviewing plans and following jobs through the API.
- `modules/` — the catalog of reusable infrastructure and service definitions, with their parameters and declared costs [1][4].
  - `modules/ressources/` — definitions of infrastructure resources to provision, such as a virtual machine [1][4].
  - `modules/services/` — definitions of software to configure on a resource, such as a web server [1][4].
- `blueprints/` — reusable recipes that combine modules into a deployment and describe dependencies between them, for example configuring a web server after provisioning its VM [1][4].
- `extensions/` — plugins that add capabilities such as connectors for infrastructure targets without changing the backend core [1][4].
- `tests/` — checks for the deployment lifecycle, including rejecting unapproved or altered plans, verifying the deployed service and confirming that removal leaves other deployments untouched [2][4].

## Contributing

- [AGENTS.md](AGENTS.md) — architecture and engineering practices.
- [CONTRIBUTING.md](CONTRIBUTING.md) — branch, review and test conventions.
- [SUPPORT.md](SUPPORT.md) and [SECURITY.md](SECURITY.md) — how to report issues.
- [LICENSE](LICENSE) and [COMMERCIAL-LICENSE.md](COMMERCIAL-LICENSE.md) — licensing terms.
- [PLAYBOOKS] Good coding practices - https://github.com/EMRD95/pstack-hermes

## Sources

Internal design references (private links omitted):

1. V4 project specification — deployment workflow and governance.
2. KuberWeaver Project Brief — MVP scope and lab demonstration.
3. SME persona analysis — primary infrastructure operator and user needs.
4. KuberWeaver project specification — acceptance criteria and operational boundaries.
