# Working on KuberWeaver

This is the engineering reference for contributors and coding agents. Use [README.md](README.md) for what the project currently supports and [CONTRIBUTING.md](CONTRIBUTING.md) for the branch and review workflow. Verify behavior against the code and tests. When a lasting architectural decision or working agreement changes, update this guide in the same pull request.

## Architecture and responsibilities

KuberWeaver is a self-hosted control plane for planning, approving and tracking infrastructure changes. Keep the boundaries clear as the project grows:

- `frontend/` owns the operator experience: submitting requests, reviewing plans and decisions, and following jobs. It uses the backend API. It does not enforce permissions, contact providers directly or receive provider credentials.
- `cli/` owns `kwi`, a thin command-line client. It uses the backend API over HTTP and follows the same limits as the frontend: no permission decisions, provider access or provider credentials.
- `backend/` owns authorization, validation and workflow state. Keep HTTP handlers thin and put business rules for plans, approvals and job transitions in the domain or application layer. Agree on request and response shapes, identifiers, errors and state transitions before changing the API contract.
- Keep provider-specific behavior behind adapters so the workflow can be tested without real infrastructure. Keep plans, approvals, job state and audit records under backend ownership. Use durable state for real operations; use fakes and disposable state in tests.

## Execution invariants

`request → validation → plan → explicit approval → execution → result and audit`

- Planning and previews must not change infrastructure. Approval applies to a single immutable plan revision; a changed plan requires a new approval.
- Enforce authorization and verify the approved revision on the backend before dispatch. A missing, rejected, expired or stale approval must never reach an execution adapter.
- Identify each job consistently. Retries must not repeat side effects. Record the actor, plan revision, decision and outcome without exposing credentials or private infrastructure data in logs, responses or fixtures.

## How to make changes

1. Read the issue and the relevant implementation and tests. Agree on the expected outcome and coordinate changes to shared contracts before coding in parallel.
2. Keep one reviewable outcome per branch and PR. Follow the existing structure and naming; avoid unrelated refactors and do not overwrite someone else's work. Add dependencies, abstractions or directories only when a concrete change needs them.
3. Test the behavior you change. Cover both success and refusal paths, and assert that rejected operations have no side effects. Use fakes for provider calls in automated tests. Never weaken validation, authorization, approval or verification to make a test pass.
4. Review the diff, run `git diff --check` and the relevant project checks, and report what you actually ran and what remains unverified. Update affected contracts and user-facing documentation. Describe supported behavior, not planned capabilities, as available.

## Working with coding agents

Use [pstack-hermes](https://github.com/EMRD95/pstack-hermes) as an optional reference for Hermes-assisted design, implementation, testing and review. Choose the playbook that fits the task and verify results against the actual code and checks. It is not a project dependency and grants no permission to publish changes. Repository rules and team decisions take precedence.
