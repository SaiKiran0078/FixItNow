<div align="center">
  <img src="frontend/public/app-icon.svg" alt="FixItNow logo" width="88" height="88" />
  <h1>FixItNow</h1>
  <p><strong>Find. Compare. Book.</strong></p>
  <p>A full-stack home-services marketplace connecting customers with local professionals.</p>
  <p>
    <img alt="Python" src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" />
    <img alt="React" src="https://img.shields.io/badge/React-149ECA?style=for-the-badge&logo=react&logoColor=white" />
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
    <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" />
    <img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" />
  </p>
</div>

<p align="center">
  <img src="docs/assets/fixitnow-desktop-preview.svg" alt="FixItNow desktop interface preview" width="100%" />
</p>

## About

FixItNow is a home-services marketplace built to make discovering, comparing and booking local service professionals easier.

The project brings customer booking workflows, professional workspaces and administrative operations together in a responsive web application.

## Core capabilities

- **Service discovery:** Browse service categories and discover professionals.
- **Professional profiles:** View service details, experience, pricing and availability information.
- **Booking workflows:** Create and manage service bookings.
- **Customer workspace:** Access bookings, saved addresses, conversations and support workflows.
- **Professional workspace:** Manage services, schedules, booking requests and earnings records.
- **Marketplace operations:** Administrative tools for users, bookings, disputes, refunds and payout records.
- **Location experience:** Search for service areas and explore location-based discovery.
- **Installable experience:** Progressive Web App support for compatible browsers.

<p align="center">
  <img src="docs/assets/fixitnow-mobile-preview.svg" alt="FixItNow mobile interface preview" width="320" />
</p>

## Technology

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, React Router |
| Maps | Leaflet, React Leaflet |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL |
| Testing | Pytest, Node.js test runner, Playwright |
| Infrastructure | Docker, Docker Compose |
| Automation | GitHub Actions |

## Run locally

### Requirements

- Docker Desktop with Docker Compose
- Or Python 3.12+ and Node.js 20.19+

### Docker setup

1. Clone the repository.
2. Copy `.env.example` to `.env`.
3. Configure the database password and a strong, unique `JWT_SECRET`.
4. Start the application from the repository root:

```bash
docker compose up --build -d
```

Open the application:

- Frontend: http://localhost:8001
- API health: http://localhost:8001/api/health
- API documentation: http://localhost:8001/docs

### Run services separately

Backend (PowerShell):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Frontend (a separate terminal):

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server is available at http://localhost:5173.

## Testing

Backend:

```powershell
cd backend
python -m pytest
```

Frontend:

```powershell
cd frontend
npm test
npm run build
```

Browser tests:

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
```

See the browser testing guide for optional authenticated test configuration.

## Demo environment

Demo data can be enabled with `SEED_DEMO=true` in an isolated development or staging environment.

Keep demo seeding disabled in production. Use dedicated test accounts and never use production credentials for automated tests.

Payment processing requires the appropriate server-side Razorpay configuration and webhook setup. The payout ledger records payout operations; it does not independently execute bank transfers.

## Documentation

- [API reference](docs/API.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Browser testing](docs/BROWSER-E2E.md)
- [Operations and financial limitations](docs/OPERATIONS.md)
- [Production checklist](docs/PRODUCTION-CHECKLIST.md)

## Security

- Never commit `.env` files, passwords, tokens or payment secrets.
- Use strong secrets and restrict administrative access.
- Keep demo configuration isolated from production.
- Back up PostgreSQL data before infrastructure or schema changes.
- Use test payment credentials in non-production environments.

---

<p align="center">
  Built as a full-stack portfolio project.
</p>