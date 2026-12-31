# ADR 0001: First web deployment on Proxmox VE

**Proposed for review** · [#20](https://github.com/KuberWeaver/kuberweaver/issues/20) · Owner: EMRD95 · Reviewer: alex-267

An operator needs a temporary web service. With separate tickets and scripts, it is hard to tell which resources an approval covers. The first demonstration must answer one question: **can we remove deployment A while deployment B keeps serving HTTP?**

## Decision and scope

Use **Proxmox VE first** in the existing lab. The adapter needs API write access to create and remove VMs. The free ESXi license [restricts those writes](https://knowledge.broadcom.com/external/article/325053/vcenter-server-installation-hangs-at-0-o.html). Defer the ESXi connector until a supported write path is available.

Run the API and PostgreSQL on a Linux control host outside the workload adapter's deletion scope. Restrict changes to a dedicated pool on an isolated network. A pool limits access to resources; it does not isolate traffic. Use OpenTofu for the VM, Cloud-Init for first boot and Ansible for NGINX behind the adapter. Keep [contract v1](../contracts/first-deployment.md) and its [synthetic example](../contracts/examples/first-deployment.v1.json) provider-neutral.

- **Must:** reproducible setup and recovery, reviewed platform delivery, one Linux VM and HTTP service per deployment, cost preview, independent approvals, inventory, audit and verified removal.
- **Should:** export a redacted audit report. **Could:** prototype a read-only portal.
- **Won't have this release:** a second hypervisor, public cloud, Kubernetes, high availability or a claim of production readiness.

## 1 · Ship KuberWeaver itself

```mermaid
flowchart TD
  A[Reviewed PR into develop] --> B[Release PR from develop to main]
  B --> C[Publish a versioned image from an approved tag]
  C --> D[Integration environment PR pins the digest]
  D --> E[Integration pulls and checks the release]
  E --> F{Healthy and approved for the lab?}
  F -->|No| G[Stop promotion]
  F -->|Yes| H[Lab environment PR pins the same digest]
  H --> I[Lab pulls and reports revision and health]
```

Integrate changes into `develop`. Reserve `develop` → `main` for release PRs. **Neither branch triggers deployment by itself.** Each environment pulls its reviewed desired state. CI never pushes into the lab. A release approval cannot authorize a workload.

| Proposed owner | Input → output | On failure |
| --- | --- | --- |
| nayren23 · release authority (#29, #9) | Validated release revision and approved version tag → traceable image digest | Withhold publication if validation fails. |
| nayren23 · environment definitions (#30) | Digest, configuration and migration revisions, secret references → reviewed declaration | Reject floating images and incomplete references. |
| nayren23 · reconciliation (#31) | Reviewed declaration → observed revision, digest and health | Report failure to EMRD95. Never promote an unhealthy revision. |
| EMRD95 · lab owner and promotion (#26, #32) | Passing integration smoke test, compatible migration, lab window and independent approval from alex-267 → same digest verified in the lab | Stop. Review a revert if compatible; otherwise hand off recovery to L4KK4S (#33). |

## 2 · Run a workload through the deployed product

```mermaid
flowchart TD
  A[Request deployment A through kwi and the API] --> B[Store plan revision and estimate]
  B --> C{Independent approval for this digest?}
  C -->|No| D[Record refusal without dispatch]
  C -->|Yes| E[Apply once and record ownership]
  E --> F{HTTP check passed?}
  F -->|No| K[Record failure and preserve inventory]
  F -->|Yes| G[Operator requests a separate retirement plan for A]
  G --> H{Fresh approval for the retirement digest?}
  H -->|No| D
  H -->|Yes| I[Retire only resources owned by A]
  I --> J[Verify A is absent and B still serves HTTP]
```

| Owner | Input → output | If the step fails |
| --- | --- | --- |
| PriyankSolanki · #21, #14 | `kwi` request → API deployment ID, plan and status | Return an explicit error. The client never calls the provider. |
| EMRD95 · #23 | Versioned module and blueprint definitions → validated catalog and examples | Reject invalid values or unresolved references. An explicit zero price is valid. |
| alex-267 · #15, #27 | Declared prices and stored records → monthly estimate and durable records | Reject unknown prices or mixed currencies. An explicit zero is valid. |
| EMRD95 · #28 | Blueprint, authorized connector and estimate → immutable plan revision and digest | Reject unresolved inputs. Planning never changes infrastructure. |
| alex-267 · #25, #17 | Actor, scope, deployment, operation, revision and digest → single-use decision | Block dispatch on missing, stale, expired, self-approved or reused decisions. |
| nayren23 · #13 | Admitted revision and job key → durable status and audit | A retry returns the existing job. Reconcile uncertain outcomes before further action. |
| nayren23 · catalog content (#24) | VM and service definitions → versioned blueprint and a synthetic handoff example agreed with EMRD95 | Reject unresolved versions. The blueprint does not provision infrastructure. |
| nayren23 · OpenTofu (#16) | Approved VM inputs → owned Proxmox VM IDs and a ready target reference for Ansible. A separately approved retirement removes only that deployment's VM. | Preserve ownership records. Do not start configuration if provisioning fails or delete anything without proof of ownership. |
| nayren23 · Ansible (#52) | Ready target for the same deployment and pinned service inputs → NGINX configuration and HTTP verification result | Report configuration or HTTP failure to the worker. Keep the VM in inventory; Ansible never creates or deletes VMs. |

## How to judge the result

1. **Lab qualification (#26).** EMRD95 verifies capacity and isolation with nayren23 (VM permissions and cleanup limits); L4KK4S verifies service reachability. Stop if TLS trust or scoped write access is missing. Test HTTP up and down only on an authorized disposable service. This is not product acceptance.
2. **Integration (#12).** Use the real CLI, API and PostgreSQL with simulated provider transport. Check that refusals produce zero new calls and that a restart preserves inventory and audit records. Label the result simulated.
3. **Physical acceptance (#18).** Start with a healthy control deployment B. Request A through `kwi`. L4KK4S records seconds from accepted request to first HTTP 200, time waiting for approval, and the number of manual interventions beyond required approvals. After a separately approved retirement, verify that `demo-a` has no remaining resources at the provider or in the active inventory. Check that `demo-b` retains its resources and still returns HTTP 200. An unreachable A alone is not proof of removal.

Keep #18 open until an independent reviewer checks the physical evidence. Publish only a sanitized result with the tested revision and evidence reference. This proposal authorizes no lab changes.
