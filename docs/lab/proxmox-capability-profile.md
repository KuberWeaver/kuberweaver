# Proxmox VE capability profile

Scope: one disposable Linux VM running an HTTP service (#26). The probe
tests service availability, not the end-to-end deployment workflow.

## Capabilities and limits

- Proxmox VE is licensed under GNU AGPLv3. Its REST API does not require
  a paid subscription.[1]
- The test covered ISO selection, VM creation, boot configuration, power
  operations and an HTTP probe. It did not establish capacity for concurrent
  deployments or prove isolated removal.
- Use a dedicated resource pool and an isolated guest network. Pool permissions
  restrict resource access, not network traffic.

## Adapter requirements

- Resolve `PROXMOX_VE_ENDPOINT` and `PROXMOX_VE_API_TOKEN` at runtime.
- Before a live operation, confirm the scope with the lab owner named in
  [ADR 0001](../architecture/0001-first-deployment.md). Check capacity,
  network isolation and effective API permissions.
  Stop if TLS trust or scoped write access is missing.
- Scope VM creation, configuration and power operations to the approved pool,
  storage and network. Removal requires separate approval. Delete only resources
  owned by that deployment and verify their absence in the provider inventory.

## HTTP qualification

To repeat the check on an authorized disposable service, send `GET /health`
from the same client before, during and after a controlled service stop.
Restore the service even if the second check gives an unexpected result.

| Service state | Observed with backend `3219d21` |
| --- | --- |
| Running | `{"status":"ok"}` |
| Stopped | Connection failed (curl exit code `7`) |
| Restarted | `{"status":"ok"}` |

A failed probe does not prove that the VM was removed.

## Sources

[1] https://www.proxmox.com/en/products/proxmox-virtual-environment/features — Proxmox VE: licensing and REST API
