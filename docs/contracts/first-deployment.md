# First verified web deployment: contract v1

Use this draft and the [JSON fixture](examples/first-deployment.v1.json) to develop the first six slices in parallel. The fixture is synthetic. It describes expected behavior, not a running API, a credential or permission to operate a lab. The archived prototype is a reference for behavior, not a dependency.

## Boundary between the six slices

| Slice | Takes | Returns / proves |
| --- | --- | --- |
| API and `kwi` | Authenticated request for a blueprint and connector | Deployment ID, immutable plan revision, estimate, decision and job status; the CLI talks only to the API. |
| Cost | Quantities and declared monthly unit prices | A total in integer minor units with one explicit currency; never add different currencies or treat an unknown price as a measured zero. |
| Approval | Prepared revision, operation and independent reviewer | One decision bound to the exact plan digest. The backend checks identity, scope, expiry and single use before dispatch, including under concurrent requests. |
| Execution | An admitted job with a pinned plan and idempotency key | Durable status, inventory and audit events for just that deployment. Retry returns the prior result rather than creating a second resource. |
| Connector + blueprint | Versioned VM and web-service definitions for one authorized target | Side-effect-free planning; on admitted execution only: apply, verify and retire owned resources. Use a fake adapter locally. |
| Acceptance | The public CLI/API behavior and two independent deployment IDs | An HTTP verification, targeted removal and proof the other deployment survived. A fake run is not evidence of a physical run. |

## Shared examples and invariants

1. A request selects a blueprint and an authorized connector; it does not supply an approval, estimated price or authoritative inventory. The server materializes and stores the plan. The fixture's revision and artifact references are illustrative and must resolve to immutable inputs in a real implementation.
2. A plan includes the operation, deployment, plan ID, revision, connector, pinned inputs, quantities and estimate. For these ASCII fixtures, the digest is `sha256:` followed by SHA-256 of UTF-8 JSON with keys sorted recursively and no whitespace. The digest field itself is outside the plan. The server verifies its stored revision, including all execution-relevant inputs, before consuming a decision. Inputs and prices never come from the client at dispatch.
3. Job states for the slice: `pending_approval` → `approved` → `running` → `succeeded` or `failed`; a negative decision ends in `rejected`. A stale, expired or reused approval, an approval by the requester, or an unauthorized decision cannot dispatch. A retry of the same accepted job is not a new approval or a second dispatch. Verify the service before reporting success.
4. Retirement is a separate `retire` plan with a fresh decision for the same deployment. Verify removal by deployment ID. The control deployment must still be present; a failed check must not be reported as a successful removal. Audit the actor, job, deployment, revision, operation and outcome; keep infrastructure addresses and credentials out of evidence.

## Working agreement

Start against the fixture, not a colleague's unmerged branch. Keep each
change to one issue, branch and reviewable PR targeting `develop`.
Promote tested and release-ready changes from `develop` to `main` through
a dedicated release PR. Reference the related issue in every PR description.
Use `Closes #<number>` only when the PR fully satisfies the issue's
acceptance criteria. Use `Refs #<number>` when the PR contributes to the
issue but further work or validation remains.

Since `develop` is the default branch, merging a PR targeting `develop`
with `Closes #<number>` automatically closes the linked issue. Using
`Refs #<number>` preserves traceability without closing the issue.
A release PR targeting `main` must also retain the relevant issue
references, although merging into `main` does not automatically close
the issue.

Request review from the named peer. Keep one item in progress per person;
review or unblock someone before picking up another. Contract changes go
in a small PR with the affected producer and consumer reviewing the
example together. Leave existing workflows, checks and branch rules alone.
