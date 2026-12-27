# Contributing to FixItNow

Thanks for helping improve FixItNow! Here is how to get a change merged.

## Getting started
1. Fork the repo and clone your fork.
2. Follow the **Quick start** section of the [README](README.md#-quick-start).
3. Create a branch: `git checkout -b feat/short-description`.

## Branch & commit style
- Branches: `feat/...`, `fix/...`, `docs/...`, `chore/...`
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/):
  `feat: add provider search by name`, `fix: reject impossible dates`, `docs: update API table`.

## Before opening a pull request
- `cd backend && pytest` passes (add tests for new behaviour).
- `cd frontend && npm test && npm run build` succeed.
- No secrets, `.env` files or uploaded documents in the diff.
- Update `docs/API.md` if you changed an endpoint.

## Code guidelines
- Validate every request body in `backend/app/schemas.py` (messages written for people); never trust client input.
- Money is integer paise everywhere (`domain/pricing.py`). No floats for amounts.
- Business rules live in `app/domain/` (pure Python, no database or framework) and are unit-tested; SQL lives in `app/services/` using `?` placeholders so it runs on SQLite and PostgreSQL.
- Every booking route must verify the caller is a party to the booking (`bookings.load_mine`); strangers get 404.
- Keep route handlers in `routes.py` thin.

## Reporting bugs
Open an issue with steps to reproduce, expected vs actual behaviour, and your OS, Python and Node versions.
