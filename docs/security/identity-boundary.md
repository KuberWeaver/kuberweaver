# Backend identity and authorization boundary

This note describes the current authorization slice for issue #25. It does not claim that a complete login or credential-issuance flow is deployed.

## Action matrix

The product-role defaults below follow the CDC. `Reviewer` is an explicit technical grant rather than an automatic administrator privilege, so approval remains a distinct role assignment. Product roles and all grants are scoped to one pool.

| Role | Read | Request | Approve | Execute | Manage accounts |
| --- | --- | --- | --- | --- | --- |
| Administrator | Yes | Yes | Only with explicit reviewer grant | Yes, in its pool | Yes, in its pool |
| Technician | Yes | Only with explicit requester grant | Only with explicit reviewer grant | No by default | No |
| Manager | Yes | No | No | No | No |
| User | Yes | Yes | No | No | No |
| Agent worker | Yes | Yes, with exact scope | No | No | No |

An agent worker may also validate plans and follow jobs when it has the corresponding pool/action scopes. The worker credential cannot approve or execute. Technician permissions beyond read are represented as explicit technical-role grants because the CDC describes them as case-dependent.

Administrator execution permission does not bypass the separate plan-approval/admission checks in issue #17. A reviewer must be an authorized human identity. The policy does not enforce that the reviewer differs from the requester; that governance rule belongs to issue #17.

## Authentication boundary

A route opts into authentication and authorization with `require_action(action)`. The dependency resolves identity from either:

- the `kwi_session` cookie, verified by the configured `IdentityProvider`; unsafe HTTP methods require `X-CSRF-Token`; or
- an `Authorization: Bearer <agent-token>` credential, resolved by the configured provider. Bearer authentication does not require CSRF.

The request body is not an identity source. The dependency returns 401 for missing or invalid credentials, 403 for a valid identity that lacks the action or pool permission, and 503 when the application has no identity provider configured. If a provider returns a principal with `verified=False`, policy rejects it with 403 before the handler/provider is called. Protected routes must expose `{pool_id}` as a path parameter; a query-string pool ID is not accepted.

Session cookies are issued with `HttpOnly`, `SameSite=Lax`, path `/`, and a positive lifetime. `Secure` is controlled by `COOKIE_SECURE` (defaults to `true`; set it to `false` only for local HTTP development). Logout verifies CSRF, revokes the server-side session, and expires the cookie with the same attributes. A future login flow must issue a fresh session identifier; no login/session-issuance endpoint exists in this slice.

Agent tokens are generated from 32 random bytes. Only their SHA-256 hash is intended for persistence; the plaintext token must be shown once at issuance and must never be logged. Since generated tokens have high entropy, a fast cryptographic hash is appropriate for lookup. No token plaintext is logged by this code.

`IdentityResolver` checks session and credential expiry/revocation. Expiration values must be timezone-aware; naive timestamps are rejected fail-closed. The #27 PostgreSQL store should use `TIMESTAMPTZ` for expiry columns and return timezone-aware UTC values. `SessionStore` and `AgentCredentialStore` are interfaces; durable PostgreSQL implementations and migrations are not part of this slice and must be coordinated with issue #27.

## Local tests versus lab identity

Automated tests use synthetic principals and fake stores. They prove policy and request-boundary behavior only; they do not prove that a human logged in, that an agent credential was issued securely, or that a lab identity is valid. A lab deployment must configure a real `IdentityProvider` backed by verified sessions and scoped, expiring, revocable agent credentials. No shared privileged account or request-supplied actor is supported.

The current API scaffold has no identity issuance endpoints and does not configure a production provider by default. Routes that use `require_action` fail closed until the application configures one. Session-file permissions for CLI authentication are outside this backend slice.
