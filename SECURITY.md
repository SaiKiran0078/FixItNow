# Security Policy

## Supported versions

The latest code on the `main` branch is the supported development version. This project is a portfolio application and is not currently represented as a managed production service.

## Reporting a vulnerability

Please do not report security vulnerabilities in public issues or pull requests.

Use GitHub's **Report a vulnerability** option in the repository's Security tab if private vulnerability reporting is enabled. If it is unavailable, contact the repository owner through the GitHub profile and request a private channel. Include:

- A concise description and potential impact.
- Reproduction steps or a proof of concept that does not access other people's data.
- Affected commit, route, component, or dependency.
- Any suggested mitigation.

Please allow reasonable time for investigation and a fix before public disclosure. Do not include real credentials, personal data, payment information, or production customer records in a report.

## Secret handling

- Never commit `.env` files, credentials, API keys, signing keys, database URLs containing passwords, or customer data.
- Use the checked-in `.env.example` files only as templates; replace every placeholder locally.
- If a credential is exposed, revoke or rotate it immediately. Removing it from the latest commit is not sufficient because Git history may retain it.
- Keep demo accounts and seeded data confined to isolated local/test environments. Never enable demo seeding in production.

## Deployment note

Before exposing an instance to the internet, follow [the production checklist](docs/PRODUCTION-CHECKLIST.md), configure unique secrets, TLS, backups, monitoring, and reviewed payment/webhook settings. This policy does not imply that the hosted demo or portfolio code has undergone an independent penetration test.
