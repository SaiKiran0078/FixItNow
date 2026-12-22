<div align="center">
  <img src="frontend/public/app-icon.svg" alt="FixItNow logo" width="84" height="84" />
  <h1>FixItNow</h1>
  <p><strong>Find. Compare. Book.</strong><br />A home-services marketplace connecting customers with local professionals.</p>
  <p>
    <img alt="Release 3.1" src="https://img.shields.io/badge/release-3.1-6558e8?style=for-the-badge" />
    <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" />
    <img alt="React 18" src="https://img.shields.io/badge/React-18-149ECA?style=for-the-badge&logo=react&logoColor=white" />
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
    <img alt="PostgreSQL 16" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" />
  </p>
</div>

<p align="center">
  <img src="docs/assets/fixitnow-desktop-preview.svg" alt="FixItNow desktop interface preview" width="100%" />
</p>

## ✦ Marketplace

- **Discover professionals** by service, city, price, rating and distance.
- **Compare profiles** with experience, reviews, rates, availability and map discovery.
- **Book and manage services** with quotes, saved addresses, updates, invoices and private conversations.
- **Manage professional work** with service profiles, schedules, quote responses, jobs and earnings.
- **Support operations** with protected account controls, disputes, refunds, payout records and audit history.

<p align="center">
  <img src="docs/assets/fixitnow-mobile-preview.svg" alt="FixItNow mobile interface preview" width="320" />
</p>

## ⚙️ Technology

| Layer | Stack |
|---|---|
| Frontend | React 18, Vite, React Router, Leaflet |
| Backend | Python 3.12, FastAPI, Pydantic |
| Database | PostgreSQL 16; SQLite for local tests |
| Delivery | Docker, Docker Compose, GitHub Actions |

## 🚀 Run locally

**Docker (recommended)**

1. Copy `.env.example` to `.env`.
2. Set a unique `JWT_SECRET` and database password.
3. Start from the repository root:

```bash
docker compose up --build -d
```

Open **http://localhost:8001**.

**Run frontend and backend separately**

```powershell
# Terminal 1 — backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

## 🧪 Checks

```bash
cd backend && python -m pytest -q
cd ../frontend
npm install
npm test
npm run build
```

## 🧩 Demo data

Set `SEED_DEMO=true` only in an isolated demo or staging environment. It creates sample professionals, customers, reviews and bookings; it does not clear existing records. Keep it disabled in production.

Online payments remain unavailable until the server-side Razorpay configuration is complete. Use test credentials only in a demo environment.

## 📚 References

[API](docs/API.md) · [Architecture](docs/ARCHITECTURE.md) · [Production checklist](docs/PRODUCTION-CHECKLIST.md) · [Release notes](docs/RELEASE-NOTES-3.1.md)

## 🔐 Security

Never commit `.env`, database credentials, JWT secrets or payment secrets. Back up PostgreSQL before upgrades. Do not enable live payment credentials in a demo deployment.
