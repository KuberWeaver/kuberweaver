# Working on KuberWeaver

This is a clean start, not a runnable application. `backend/` and `frontend/` are the only application directories. The sections below describe the intended design, not existing features.

## Technical direction

Build a self-hosted control plane for requesting, approving and tracking infrastructure changes. Start with one backend and one frontend. Add libraries, containers or new directories only when a reviewed change needs them.

- `frontend/`: operator UI for submitting requests, inspecting plans, approving or rejecting them, and following jobs. Call the backend through its HTTP/JSON API only. Never call infrastructure providers directly or decide permissions in the browser.
- `backend/`: authoritative API, authorization and request validation. Keep HTTP handlers thin: call the domain logic for planning, approval and job transitions instead of implementing those rules in handlers. Python/FastAPI is the reference from the archive, not an installed dependency. The frontend stack and persistent store are not decided by this scaffold.
- Execution and state: put provider calls behind an adapter with a fake for tests. Keep plan revisions, approvals, job state and audit records behind backend interfaces. Use in-memory state for the first fake-provider demonstration; require durable state before connecting a real provider.

## Lifecycle and invariants

`request → validation → plan → explicit approval → execution → result and audit`

- Plan generation and preview never change infrastructure. An approval authorizes one immutable plan revision, not future edits to that plan.
- The backend checks authorization and the approved revision before dispatch. Missing, rejected, expired or stale approval must result in no provider call.
- Give operations a stable job ID. Retrying or replaying a request must not execute the same job twice. Record the actor, plan revision, decision and outcome without storing credentials in logs or responses.

## First slice and teamwork

Agree on a small API contract first: request and response shapes, plan and job identifiers, allowed transitions and error cases. Build one end-to-end slice that previews a plan, explicitly approves it and runs a fake provider. Test both successful execution and refusal paths, including that an unapproved or stale plan never reaches the provider. The frontend can start against the same contract with mock responses.

Use [CONTRIBUTING.md](CONTRIBUTING.md) to coordinate small, independently reviewable PRs. Keep real credentials and infrastructure state out of the repo and test fixtures.

For Hermes-assisted work, use [pstack-hermes](https://github.com/EMRD95/pstack-hermes) as the engineering workflow reference: choose the playbook for the task, verify the proposed change against actual tests or checks, then review the diff. It is an optional agent tool, not a project dependency or permission to write to GitHub. Repository rules and team decisions take precedence.
