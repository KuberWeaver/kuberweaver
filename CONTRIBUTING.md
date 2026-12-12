# Contributing

- Pick one issue or small outcome per branch (`feat/`, `fix/`, `docs/` or `chore/`). Check for overlapping work before changing a shared API contract or adding a dependency.
- Keep pull requests small. Describe the observable changes, link the related issue with `Closes #<number>` when the PR completes the issue, or `Refs #<number>` when it contributes to the issue but further work remains. Report the checks you ran and request review from another team member.
- Target `develop` for normal development and integration work. Promote tested and release-ready changes from `develop` to `main` through a dedicated release pull request. Do not push directly to either protected branch.
- Use Conventional Commits in the format `type(scope): summary`. Types and scopes must be lowercase, the message must be non-empty and must not end with a period. Run `git diff --check` and, once tests exist, run the relevant tests for both success and failure cases.
- Keep documentation and contracts aligned with implemented behavior. Coordinate changes to shared contracts with their affected contributors.

Read [AGENTS.md](AGENTS.md) for the architecture and first implementation slice.

## Licensing contributions

Submit only work you have the right to contribute. By opening a pull request, you license your contribution under GPL-3.0-or-later and keep your copyright. No contributor license agreement is required today; commercial relicensing requires the applicable rights.
