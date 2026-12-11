# Contributing

- Pick one issue or small outcome per branch (`feat/`, `fix/`, `docs/` or `chore/`). Check for overlapping work before changing a shared API contract or adding a dependency.
- Keep pull requests small. Link the issue, describe observable acceptance criteria and report the checks you ran. Ask another team member for review before merging.
- Target `main` under the current branch convention; change the integration target only by a documented team decision. Do not push directly to `main` or `develop`.
- Use `type(area): summary` commit messages. Run `git diff --check`; once tests exist, run the relevant tests for both success and failure cases. Add tooling only when a change needs it.

Read [AGENTS.md](AGENTS.md) for the architecture and first implementation slice.

## Licensing contributions

Submit only work you have the right to contribute. By opening a pull request, you license your contribution under GPL-3.0-or-later and keep your copyright. No contributor license agreement is required today; commercial relicensing requires the applicable rights.