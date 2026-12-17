# Contributing

This is a small project for one shop, but fixes and ideas are welcome. Open an issue first for anything larger than a bug fix, so we can agree on it before you write code.

The README explains how to run the app locally. Before you open a pull request, run the checks CI runs: `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` in `backend/`, and `npm run lint`, `npm run typecheck`, `npm test` and `npm run build` in `web/`. Coverage must stay above 90% on both sides.

A few house rules:

- New behaviour comes with a test. A bug fix comes with the test that failed before the fix.
- Database changes go through a new Alembic migration, never by editing an old one.
- Every text a person sees goes into both `web/src/i18n/tr.ts` and `en.ts`. TypeScript fails the build if a key is missing in one of them.
- Times are stored in UTC and shown in Europe/Istanbul.
- Commit messages follow Conventional Commits (`fix(web): ...`, `feat(api): ...`).

Security problems go through the private report described in SECURITY.md, not an issue.
