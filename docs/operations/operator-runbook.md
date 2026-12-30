# Operator runbook and release record

**Status:** outline only. Complete and validate this runbook after physical workload acceptance in [#18](https://github.com/KuberWeaver/kuberweaver/issues/18) and the operations rehearsal in [#33](https://github.com/KuberWeaver/kuberweaver/issues/33). This outline is not an installation procedure and does not claim that a release or lab run has been validated.

## 1. Scope and contacts

- **Milestone:** first web deployment on an authorized lab target.
- **Validated release:** _to be recorded after #18_.
- **Release owner:** _confirm during handoff_.
- **Lab operator and escalation contact:** _confirm with the lab owner_.
- **Independent reviewer:** _record name and review date_.
- **Out of scope:** customer production, public-cloud support, and any unqualified provider.

Before use, record the approved lab boundary, maintenance window, authorized operator, and stop conditions. Keep exact inventory and access details in the approved private system, not in this document or a public issue.

## 2. Install and promote the control plane

Complete this section with the actual validated release procedure after #32 and #18. Do not copy commands from a development setup and present them as a lab installation procedure.

- Source revision and release tag: _to record_.
- Container image digest: _to record; do not use a floating tag_.
- Integration and lab environment revisions: _to record_.
- Required database migration and compatibility result: _to record_.
- Reviewed promotion change and independent approval: _link after validation_.
- Observed running revision, readiness, and smoke result: _record after promotion_.
- Manual steps or interventions: _record exactly_.

Stop if the source, digest, environment revision, or migration compatibility cannot be verified. Promote only the reviewed digest; do not rebuild a different image during promotion.

## 3. Use KuberWeaver

Fill in the tested command and API details after #18. The operator procedure must demonstrate the complete approved flow:

1. Select the validated web-service blueprint and authorized connector.
2. Submit the request and record the deployment ID, plan revision, and monthly estimate.
3. Have an independent reviewer approve the exact plan revision.
4. Observe execution and verify the service with the approved HTTP check.
5. Record the observed result and audit reference without publishing private addresses, credentials, or raw logs.

Document expected outputs, errors, and the actual time from accepted request to verified service. Do not treat an estimate as measured billing.

## 4. Diagnose a failed or unhealthy deployment

Record where the operator observes each signal in the validated product:

| Signal | Actual location or command | Operator action |
| --- | --- | --- |
| Requested vs. running revision and digest | _fill after #32_ | Stop promotion if they do not converge; identify the approved target. |
| Readiness and HTTP smoke result | _fill after #18_ | Treat an unhealthy result as failure; do not report success. |
| Failed job and stage | _fill after #32_ | Preserve the sanitized failure and identify the responsible owner. |
| Audit events and approval | _fill after #32_ | Check actor, plan revision, operation, decision, and outcome. |
| Alert route and escalation contact | _confirm after #32_ | Escalate to the named owner; do not guess or repeat an unsafe action. |

Use the decision criteria in [Rollback vs. database restore](rollback-vs-restore.md). Roll back only to a compatible, previously validated digest. Rehearse database restore only in an isolated disposable copy; never reset or overwrite the active lab database as a diagnostic step.

## 5. Retire a deployment

Fill in the tested command and provider verification after #18. Retirement must be a separate plan with a fresh approval and must target resources owned by the selected deployment ID.

1. Record the deployment ID and inspect the retirement plan.
2. Obtain approval for that exact retirement plan.
3. Submit the retirement and record the job and audit outcome.
4. Verify absence of the retired deployment in provider inventory and active KuberWeaver inventory.
5. Verify the independent control deployment remains present and serves HTTP.

A failed HTTP probe alone does not prove that resources were removed. If ownership or absence cannot be verified, stop and escalate; do not delete by guesswork.

## 6. Release record and evidence

Complete this record only from a reviewed, validated run. Sanitize all evidence before attaching or linking it.

| Item | Result |
| --- | --- |
| Source commit, release tag, and image digest | _to record_ |
| Integration and lab environment revisions | _to record_ |
| Authorized run reference and date | _to record_ |
| Time from accepted request to verified HTTP service | _to measure_ |
| Manual intervention count and description | _to record_ |
| Retirement result and control deployment result | _to record_ |
| Rollback/restore rehearsal result and recovery time | _to record after #33_ |
| Remaining exceptions and follow-up issues | _to record_ |

## 7. Go/no-go

### Go only when

- A second operator has followed the install, use, diagnose, and retire procedures against the approved lab environment.
- The tested source, release tag, immutable image digest, environment revisions, and migration result are recorded.
- The workload passed HTTP verification, and a separately approved retirement was verified without affecting the control deployment.
- Jobs, readiness, approvals, and audit evidence are traceable; recovery ownership and contacts are known.
- Manual interventions, observed delivery and recovery times, residual exceptions, and evidence redaction have been reviewed.
- EMRD95 and the independent reviewer have recorded the go decision.

### No-go when

- #18 physical acceptance or #33 recovery evidence is incomplete.
- The requested and running revisions disagree, readiness or HTTP verification fails, or a job outcome is unexplained.
- Approval, resource ownership, retirement, migration compatibility, backup handling, or recovery contacts are uncertain.
- Evidence contains secrets, raw lab logs, private addresses, or private document links.

Record the decision, reviewers, date, accepted exceptions, and follow-up issues here after the evidence is reviewed. Until then, leave the sign-off blank and do not imply production or public-cloud readiness.
