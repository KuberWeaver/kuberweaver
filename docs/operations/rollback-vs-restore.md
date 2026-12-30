# Rollback vs. database restore

**Status:** planning note for [#33](https://github.com/KuberWeaver/kuberweaver/issues/33). The rehearsal depends on the control-plane promotion in [#32](https://github.com/KuberWeaver/kuberweaver/issues/32). No lab action or recovery result is claimed here.

## Decision

### Roll back the control-plane release

Use rollback when a newly promoted application or control-plane digest causes a release failure, while the database remains consistent and the previous application version is compatible with the current schema and data.

Revert the desired state through a reviewed Git change to the exact previously validated digest. Wait for reconciliation, then verify the requested and running revisions, readiness, smoke result, job outcome, and audit events. Record the observed recovery time and manual interventions.

If schema or data compatibility is unknown, stop promotion and do not downgrade blindly. Escalate to the release owner before choosing a recovery action.

### Restore a database backup

Consider restore when data is corrupted or missing, or a failed migration leaves the database inconsistent and an application rollback cannot safely recover it.

For this rehearsal, restore only into a separate, isolated, disposable database copy. Confirm the backup point and the application/schema compatibility needed to inspect it. Verify deployment ownership and audit history in the restored copy. Never overwrite the active lab database as part of this exercise, and do not move restored data into an active environment without a separate approved procedure.

## Signals to observe

Use the actual interfaces and alert route established by #32. The list below names required observations; it does not assert that a particular dashboard, alert, or operator surface already exists.

| Signal | What to record | Stop or escalation condition |
| --- | --- | --- |
| Requested vs. running revision and digest | Desired Git revision and digest; observed revision and digest | They do not converge to the approved target, or the running digest is unknown. |
| Readiness and smoke result | Timestamped healthy/unhealthy result and the check used | Readiness or the smoke check fails after recovery. |
| Failed job | Sanitized job identifier, stage, outcome, and failure time | The job outcome is unclear or ownership of resources cannot be established. |
| Audit events | Actor, approved operation and revision, decision, and outcome | The approval or resulting operation cannot be traced to the tested revision. |
| Alert and owner | Actual alert source, responsible role, and recovery contact | No owner or response path is defined; stop and establish one before the rehearsal. |

Do not include credentials, private addresses, raw lab logs, or private document links in published evidence.

## Failure scenario to rehearse

On a disposable copy of the promoted environment, begin from a recorded, healthy control-plane digest. Request a candidate digest and introduce one controlled failure that prevents readiness, using a method approved for that disposable environment. Do not inject a failure into the active lab.

1. Capture the requested and running revisions, readiness result, failed job, and related audit events.
2. Stop further promotion. Confirm that the database state is consistent and that the previous validated digest is compatible with its schema and data.
3. If compatibility is confirmed, revert desired state through a reviewed Git change to the previous digest. Verify convergence, readiness, and the smoke check; record recovery time and manual interventions.
4. In a separate isolated database copy, restore a selected backup and verify database consistency, deployment ownership, and audit history. Keep the restored copy isolated and disposable.
5. If compatibility cannot be established, do not roll back. Record the stop decision, alert the agreed owner, and agree on a safe recovery path before continuing.

The exact failure mechanism, backup selection, alert route, and named responders must be confirmed with the owners during the #32 handoff. This note does not authorize or report a real lab exercise.

## Evidence to complete after the rehearsal

- Tested source revision, image digest, and environment revision.
- Sanitized failure signal and the rollback-or-restore decision with its reason.
- Observed convergence, readiness, job, and audit results.
- Recovery duration, manual intervention count, responsible owner, and contact path.
- Restore-copy consistency, deployment ownership, and audit-history result.
- Residual risks, redaction check, and any follow-up issues.
