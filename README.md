# Milk Hisab

Daily milk usage and expense tracking Progressive Web App (PWA) built with Django, Python, HTML/CSS, Bootstrap 5, IndexedDB, and PostgreSQL (Neon) / SQLite.

## Features
- **Daily Milk & Expense Ledger**: Quick 1-tap logging, morning/evening/full-day sessions, auto-calculated totals, monthly budget progress, and paid/unpaid tracking.
- **Authentication & Security**: Registration, login, logout, forgot password, password change, brute-force login lockout, API rate limiting, CSRF & `no-store` back-button protection, and device session revocation.
- **Direct Hisab Sharing**: Send formatted daily/monthly Hisab directly on WhatsApp or share via native OS share sheet (`navigator.share`) / clipboard.
- **Exports**: Download styled Excel (`.xlsx`) and A4 PDF (`.pdf`) statements.
- **Offline-First & Auto Sync**: Works offline via Service Worker + IndexedDB and automatically syncs pending changes (`client_uuid` idempotency + timestamp conflict resolution) when back online.
- **Installable PWA**: Installable on mobile & desktop via `manifest.webmanifest` and root-scoped Service Worker.

## Local Development

```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py runserver
```

## Testing

```powershell
.venv\Scripts\python.exe manage.py test -v 2
```

## Database & Production Deployment
- Configure `DATABASE_URL` (Neon pooled URL, `sslmode=require`) for app requests and `DATABASE_URL_UNPOOLED` (Neon direct URL, `sslmode=require`) for migrations.
- Never commit `.env` or credentials (already excluded in `.gitignore`).
- See [DEPLOY.md](DEPLOY.md) for free 24/7 deployment instructions (Render + Neon, Hugging Face Spaces, Oracle Cloud Always Free + Docker + Caddy HTTPS, or PythonAnywhere).

## Project Structure
```text
milk-hisab/
├── milk_hisab/          # Django settings, URLs, WSGI/ASGI
├── tracker/             # Models, views, API sync, exports, i18n, security, tests
├── templates/           # Responsive Bootstrap 5 + PWA HTML templates (EN/GU/HI)
├── static/              # Local Bootstrap vendor assets, CSS, SVG icon, IndexedDB/sync JS
├── scripts/             # Cross-platform build/start helper (npm run build / start)
├── Dockerfile           # Production container (Gunicorn + WhiteNoise)
├── docker-compose.yml   # Local Docker Compose
├── docker-compose.prod.yml / Caddyfile  # Production HTTPS VPS deployment
├── render.yaml          # Render Blueprint for free Docker + Neon deployment
├── neon.ts              # Neon branch & service configuration
└── requirements.txt     # Python dependencies
```
