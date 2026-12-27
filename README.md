<div align="center">

<img src="docs/assets/banner.svg" alt="FixItNow: home services, from search to sorted" width="100%" />

<br />

**A full-stack home-services marketplace that connects customers with local professionals.**

![React](https://img.shields.io/badge/React-149ECA?style=for-the-badge&logo=react&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![PWA](https://img.shields.io/badge/PWA-installable-5A0FC8?style=for-the-badge&logo=pwa&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)

[✨ Features](#-features) • [📸 Screenshots](#-screenshots) • [🧭 How it works](#-how-it-works) • [🚀 Quick start](#-quick-start) • [⚙️ Configuration](#️-configuration) • [🧪 Testing](#-testing) • [🚢 Deployment](#-deployment)

</div>

---

## 🌟 Overview

FixItNow helps people find the right help for their home, pick a time, follow the job and leave a review. Professionals list their service in four short steps, set their hours and manage requests. Administrators handle users, disputes, refunds and payout records from a protected console.

| 👤 Customers | 🛠️ Professionals | 🛡️ Administrators |
|---|---|---|
| Search, compare and book | List a service and set hours | Monitor marketplace activity |
| Request quotes with photos | Confirm, decline and complete jobs | Suspend or reactivate accounts |
| Track, chat, pay and review | Follow earnings and payouts | Resolve disputes and refunds |

## ✨ Features

### 🔍 Discovery
- 18 service categories with plain-language search such as “tap leaking”
- Filters for rating, price and distance, with a list and a map view
- Location picker with GPS, place search and a draggable pin

### 📅 Booking
- Live availability with 1 to 8 hour jobs
- Double booking prevented by a database constraint
- Status tracking, private messages, notifications and printable invoices with GST

### 🧰 For professionals
- Guided **List your service** form with a live preview and a saved draft
- Weekly hours, days off and a verification request for the **Verified** badge
- Earnings summary and payout ledger

### 💎 Experience
- Light and dark themes, responsive from 320 px phones to desktop
- Installable Progressive Web App with an offline page
- Keyboard friendly forms and reduced-motion support

### 🔐 Trust and safety
- Salted scrypt password hashes and signed tokens
- Rate-limited sign-in, strict Content-Security-Policy and ownership checks on private data
- Phone numbers shown only after a booking is confirmed

## 📸 Screenshots

> Captured from the app running with demo data.

<table>
<tr>
<td width="50%"><img src="docs/assets/screens/home.jpg" alt="Home page, light theme" /><p align="center"><b>🏠 Home</b></p></td>
<td width="50%"><img src="docs/assets/screens/home-dark.jpg" alt="Home page, dark theme" /><p align="center"><b>🌙 Dark theme</b></p></td>
</tr>
<tr>
<td><img src="docs/assets/screens/how-it-works.jpg" alt="How it works page" /><p align="center"><b>🧭 How it works</b></p></td>
<td><img src="docs/assets/screens/list-your-service.jpg" alt="List your service form with live preview" /><p align="center"><b>🧰 List your service</b></p></td>
</tr>
<tr>
<td colspan="2"><img src="docs/assets/screens/provider-profile.jpg" alt="Professional profile with booking panel" /><p align="center"><b>📅 Profile and booking</b></p></td>
</tr>
</table>

<p align="center">
  <img src="docs/assets/screens/mobile-home.jpg" alt="Home on a phone" width="240" />
  <img src="docs/assets/screens/mobile-how.jpg" alt="How it works on a phone" width="240" />
  <img src="docs/assets/screens/mobile-list.jpg" alt="List your service on a phone" width="240" />
</p>

## 🧭 How it works

### 👤 Book a service

| Step | What to do |
|:---:|---|
| 1️⃣ | **Find the right help.** Search by service and location. |
| 2️⃣ | **Pick your time.** Choose a date, a start time and your address. |
| 3️⃣ | **Stay in the loop.** Follow the status in *My bookings* and send messages. |
| 4️⃣ | **Share your experience.** Rate the job once it is complete. |

### 🛠️ Offer a service

| Step | What to do |
|:---:|---|
| 1️⃣ | Open **List your service** and describe what you do. |
| 2️⃣ | Set your hourly rate, city and travel distance. |
| 3️⃣ | Choose your working days and hours. |
| 4️⃣ | Create your professional account and publish. |

### 🔄 Booking lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: customer requests
    Pending --> Confirmed: professional accepts
    Pending --> Rejected: professional declines
    Pending --> Expired: start time passes
    Pending --> Cancelled
    Confirmed --> Completed: job done
    Confirmed --> Cancelled: within the rules
    Completed --> [*]: invoice and review
```

## 🏗️ Architecture

```mermaid
flowchart LR
    B["🌐 React SPA + PWA"] -->|JSON over HTTPS| A["⚡ FastAPI"]
    A --> S["🧩 Services"]
    S --> D["📐 Domain rules"]
    S --> DB[("🐘 PostgreSQL or SQLite")]
    B -.-> M["🗺️ Map tiles and place search"]
    A -.-> P["💳 Razorpay (optional)"]
```

In production one container serves both the API (`/api/*`) and the built web app. More detail: [Architecture](docs/ARCHITECTURE.md).

| Layer | Technology |
|---|---|
| 🎨 Frontend | React, Vite, React Router |
| 🗺️ Maps | Leaflet, React Leaflet |
| ⚙️ Backend | Python, FastAPI, Pydantic |
| 🗄️ Database | PostgreSQL (SQLite for local development) |
| 🧪 Testing | Pytest, Node.js test runner, Playwright |
| 📦 Delivery | Docker, Docker Compose, GitHub Actions, Dependabot |

## 🚀 Quick start

### 🐳 Option A: Docker (recommended)

```bash
cp .env.example .env      # set POSTGRES_PASSWORD and JWT_SECRET
docker compose up --build -d
```

| Service | Address |
|---|---|
| 🌐 Application | http://localhost:8001 |
| 💚 Health check | http://localhost:8001/api/health |
| 📘 Interactive API docs | http://localhost:8001/api/docs |

Generate a secret with `openssl rand -hex 32`.

> The interactive docs page loads its interface from a CDN, which the app's security policy blocks. The raw schema is at `/api/openapi.json`, and the written [API reference](docs/API.md) covers the endpoints.

### 💻 Option B: Run the services separately

**Requirements:** Python 3.12 or newer, and Node.js 20.19+ or 22.12+.

**Backend** (port 8000, uses SQLite by default)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

**Frontend** (second terminal)

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

### 🎭 Demo data

Set `SEED_DEMO=true` to create sample professionals, bookings and reviews.

| Role | Email | Password |
|---|---|---|
| 👤 Customer | `customer@demo.test` | `password123` |
| 🛠️ Professional | `ravi@demo.test` | `password123` |

> [!WARNING]
> Demo accounts are public knowledge. Keep `SEED_DEMO=false` on any live deployment.

## ⚙️ Configuration

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `production` enforces a strong secret | `development` |
| `DATABASE_URL` | `sqlite:///…` or `postgres://…` | `sqlite:///fixitnow.db` |
| `JWT_SECRET` | 32+ random characters, **required in production** | development value |
| `POSTGRES_PASSWORD` | Database password for Docker Compose | none |
| `APP_TIMEZONE` | Time zone used for bookings | `Asia/Kolkata` |
| `CANCEL_CUTOFF_HOURS` | Latest cancellation of a confirmed booking | `2` |
| `RATE_LIMIT_MAX` | Sign-in attempts per 15 minutes | `30` |
| `TRUST_PROXY` | Enable only behind your own reverse proxy | `false` |
| `ADMIN_DASHBOARD_TOKEN` | Unlocks `/internal/admin` (32+ characters) | disabled |
| `ADMIN_REVIEW_TOKEN` | Unlocks `/internal/verification-review` | disabled |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Online payments | disabled |
| `PLATFORM_COMMISSION_BPS` | Commission in basis points | `1000` |

See [`.env.example`](.env.example) and [`backend/.env.example`](backend/.env.example).

## 🧪 Testing

```bash
cd backend  && python -m pytest          # API, rules and concurrency
cd frontend && npm test && npm run build # unit checks and production build
cd frontend && npx playwright install chromium && npm run test:e2e
```

The browser tests need a running app. See [Browser testing](docs/BROWSER-E2E.md).

## 🚢 Deployment

1. Set strong, unique secrets and keep `.env` out of version control.
2. Serve over **HTTPS** behind a trusted reverse proxy.
3. Back up the PostgreSQL volume and test a restore.
4. Work through the [Production checklist](docs/PRODUCTION-CHECKLIST.md).

> [!NOTE]
> The payout ledger records transfers made by an administrator. It does not move money. See [Operations](docs/OPERATIONS.md).

## 📁 Project structure

```text
FixItNow/
├── backend/
│   ├── app/            # routes, services, domain rules, schema
│   └── tests/
├── frontend/
│   ├── src/            # pages, components, hooks, styles
│   ├── public/         # PWA manifest, service worker, icons
│   ├── tests/          # unit checks
│   └── e2e/            # Playwright tests
├── docs/               # reference documents and images
├── .github/            # CI, E2E, Dependabot
├── Dockerfile
└── docker-compose.yml
```

## 📚 Documentation

| Document | Contents |
|---|---|
| 📘 [API reference](docs/API.md) | Endpoints, rules and error format |
| 🏗️ [Architecture](docs/ARCHITECTURE.md) | Layers, data model, design decisions |
| 🧪 [Browser testing](docs/BROWSER-E2E.md) | Playwright setup |
| 🧾 [Operations](docs/OPERATIONS.md) | Admin features and financial limits |
| ✅ [Production checklist](docs/PRODUCTION-CHECKLIST.md) | Steps before launch |
| 📝 [Changelog](CHANGELOG.md) | What changed |
| 🤝 [Contributing](CONTRIBUTING.md) | Local development and pull requests |

## 🗺️ Roadmap ideas

- One account that can both book and offer services
- Live notifications instead of polling
- Email and SMS alerts
- Automated provider payouts

## 📄 License

Released under the [MIT License](LICENSE).

---

<div align="center">
  <sub>Built as a full-stack portfolio project. ⭐ Star the repository if you find it useful.</sub>
</div>
