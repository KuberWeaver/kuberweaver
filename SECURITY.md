# Security policy

Report suspected vulnerabilities privately. Use **Report a vulnerability** on the repository's Security tab if it is available; otherwise contact the maintainers through an existing private channel. Do not open a public issue or discussion for a vulnerability.

Include the affected commit, the component and the impact. Do not share credentials, private keys or real infrastructure data. This early-stage project does not guarantee response or fix times.

## Vulnerability management

Repository maintainers are responsible for reviewing
Dependabot, CodeQL and secret scanning alerts.

| Severity | Remediation priority |
| --- | --- |
| Critical | Immediate investigation |
| High | High priority |
| Moderate | Planned remediation |
| Low | Backlog |

New high and critical dependency vulnerabilities
must be blocked during pull-request validation.

Security alert dismissals require documented
justification and peer review.

Exposed credentials must be revoked or rotated
before repository history cleanup.