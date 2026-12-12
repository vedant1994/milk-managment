# Push & Free 24/7 Deployment Guide for Milk Hisab

Because Milk Hisab is a **PWA with background sync**, it needs **HTTPS** in production so phones and desktops can install it as an app and run Service Workers.

---

## Step 1: Verify & Push Code to GitHub

1. **Check that secrets and local files are ignored**
   Run in PowerShell inside `milk-hisab`:
   ```powershell
   git status -u
   ```
   Confirm that **`.env`**, **`db.sqlite3`**, **`.venv/`**, **`backups/`**, **`logs/`**, and **`staticfiles/`** do **not** appear in the list (they are excluded by `.gitignore`).

2. **Run tests one last time before pushing**
   ```powershell
   .venv\Scripts\python.exe manage.py test -v 2
   ```

3. **Create a new GitHub repository** at [github.com/new](https://github.com/new) (leave it empty—do not initialize with README/license).

4. **Commit and push from PowerShell**:
   ```powershell
   git add .
   git commit -m "Initial Milk Hisab PWA ready for deployment"
   git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
   git push -u origin main
   ```

---

## Step 2: Set Up Free Neon PostgreSQL (Required for Cloud PaaS)

1. Sign up free at [neon.tech](https://neon.tech/) and create a project (e.g. `milk-hisab`).
2. From the Neon **Connection Details** panel, copy **both** PostgreSQL URLs (both include `?sslmode=require`):
   - **Pooled connection** (host contains `-pooler`) -> use as `DATABASE_URL` for normal web requests.
   - **Direct connection** (host does **not** contain `-pooler`) -> use as `DIRECT_DATABASE_URL` for Django migrations.

---

## Step 3: Choose a Free 24/7 Hosting Path

---

## Option 1: True 24/7 Forever Free (Recommended) — Oracle Cloud Always Free VM + DuckDNS + Docker + Caddy

**Why this is best:**
- Truly **24/7/365** (never sleeps on inactivity).
- Persistent disk storage, so the built-in **SQLite database** (`db.sqlite3`) and automated backups work with zero external database setup.
- Free automatic **HTTPS** certificate via **Caddy** + a free subdomain from **DuckDNS** (or your own domain).

### Steps
1. **Get a Free Domain**
   - Go to [duckdns.org](https://www.duckdns.org/), sign in, and claim a free subdomain (e.g. `my-milkhisab.duckdns.org`).
2. **Create an Always Free VM**
   - Create an **Oracle Cloud Free Tier** account and launch an **Always Free** Ubuntu VM (Ampere A1 ARM or AMD Micro).
   - Open inbound TCP ports **80** and **443** in Oracle's Virtual Cloud Network (VCN) Security List **and** inside Ubuntu (`ufw allow 80,443/tcp`).
   - Point your DuckDNS subdomain to the VM's public IP address.
3. **Install Docker on the VM**
   ```bash
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER
   ```
4. **Clone Project & Configure `.env`**
   ```bash
   git clone <your-repo-url> milk-hisab
   cd milk-hisab
   cp .env.example .env
   ```
   Edit `.env`:
   ```env
   DJANGO_SECRET_KEY=<generate-50+-char-random-string>
   DJANGO_DEBUG=False
   APP_DOMAIN=my-milkhisab.duckdns.org
   DJANGO_ALLOWED_HOSTS=my-milkhisab.duckdns.org
   DJANGO_CSRF_TRUSTED_ORIGINS=https://my-milkhisab.duckdns.org
   DJANGO_SECURE_SSL_REDIRECT=False
   DJANGO_SECURE_COOKIES=True
   DJANGO_TRUST_PROXY_SSL=True
   ```
5. **Start 24/7 with Automatic HTTPS**
   ```bash
   docker compose -f docker-compose.prod.yml up --build -d
   ```
   Open `https://my-milkhisab.duckdns.org` — Caddy automatically obtains a free Let's Encrypt SSL certificate and keeps Milk Hisab online 24/7!

6. **Schedule Automatic Daily Backups (cron)**
   ```bash
   crontab -e
   # Add daily 2:00 AM backup:
   0 2 * * * docker compose -f /home/ubuntu/milk-hisab/docker-compose.prod.yml exec -T web python manage.py backup_db --output-dir /app/backups
   ```

---

## Option 2: Zero-Server Free Docker Hosting — Hugging Face Spaces or Render + Neon Free PostgreSQL

Free container PaaS platforms have **ephemeral local disks** (local SQLite files reset when the container restarts/redeploys). Connect a free managed PostgreSQL database from **Neon** (`neon.tech`) or **Supabase** via `DATABASE_URL` so your milk records stay safe permanently.

### A. Hugging Face Spaces (Free Docker, Stays Online 24/7 with Keep-Alive)
1. Create a free PostgreSQL database at [neon.tech](https://neon.tech/) and copy **both** connection strings:
   - **Pooled** connection string (`-pooler` hostname, `?sslmode=require`) -> set as `DATABASE_URL`
   - **Direct** connection string (non-pooler hostname, `?sslmode=require`) -> set as `DIRECT_DATABASE_URL` (used automatically for migrations)
2. Create a new **Space** on [huggingface.co/spaces](https://huggingface.co/spaces) choosing **Docker (Blank)** SDK.
3. Push this repository to the Space (make sure `.env` is NOT committed — `.gitignore` excludes it).
4. In Space **Settings → Variables & Secrets**, add:
   - `PORT` = `7860`
   - `DJANGO_DEBUG` = `False`
   - `DJANGO_SECRET_KEY` = `<50+ char random key>`
   - `DJANGO_ALLOWED_HOSTS` = `.hf.space`
   - `DJANGO_CSRF_TRUSTED_ORIGINS` = `https://*.hf.space`
   - `DJANGO_SECURE_SSL_REDIRECT` = `False`
   - `DJANGO_SECURE_COOKIES` = `True`
   - `DATABASE_URL` = `<Neon pooled postgresql://...sslmode=require>`
   - `DIRECT_DATABASE_URL` = `<Neon direct postgresql://...sslmode=require>`
5. *(Optional 24/7 Keep-Alive)*: Hugging Face Spaces only sleeps after 48 hours of zero traffic. Add your Space health URL (`https://<your-space>.hf.space/api/health/`) as a GitHub repo secret `APP_HEALTH_URL` to activate [`.github/workflows/keepalive.yml`](.github/workflows/keepalive.yml) (or use free [UptimeRobot](https://uptimerobot.com/)).

### B. Render Free Web Service (1-Click Blueprint via `render.yaml`)
1. Push this repo to GitHub (Step 1 above).
2. In [render.com](https://render.com/), choose **New → Blueprint**, connect GitHub, and select your repository (uses [`render.yaml`](render.yaml)).
3. When prompted for secret environment variables, paste from Neon (Step 2):
   - `DATABASE_URL` = Neon **pooled** connection string (`-pooler`, `?sslmode=require`)
   - `DATABASE_URL_UNPOOLED` = Neon **direct** connection string (no `-pooler`, `?sslmode=require`)
4. Every future `git push origin main` will automatically rebuild and deploy.
5. Note: Render's Free Web Service spins down after ~15 minutes of inactivity and wakes up on the next request (~30s cold start). For continuous 24h uptime, set up a free 5-minute monitor on [UptimeRobot](https://uptimerobot.com/) or [cron-job.org](https://cron-job.org/) pointing to `https://<your-app>.onrender.com/api/health/`.

---

## Option 3: Free Python Hosting Without Docker — PythonAnywhere

If you prefer not to use Docker or add a card:
1. Create a free Beginner account at [pythonanywhere.com](https://www.pythonanywhere.com/) (`yourusername.pythonanywhere.com`, HTTPS included, persistent SQLite disk).
2. Upload/clone the repo, create a virtualenv, install `requirements.txt`, run `python manage.py migrate` and `collectstatic`.
3. Point the WSGI configuration file to `milk_hisab.wsgi.application` and set env vars (`DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY=...`, `DJANGO_ALLOWED_HOSTS=yourusername.pythonanywhere.com`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourusername.pythonanywhere.com`, `DJANGO_ALLOW_SQLITE=True`).
4. Note: Free PythonAnywhere accounts require clicking **"Run until 3 months from today"** in the Web tab once every 90 days.

---

## Step 4: Post-Deployment Verification Checklist

1. Open `https://<your-live-domain>/api/health/` — verify it returns `{"status": "ok", "authenticated": false}`.
2. Open `https://<your-live-domain>/accounts/register/` — create your account and log in.
3. Add a milk entry, toggle **Offline** in browser DevTools, add another entry, reconnect, and verify **Auto-Sync** turns green (`Synced`).
4. Test **Excel** and **PDF** download buttons and **Send WhatsApp Hisab**.
5. Click **Install App** (or browser address-bar install icon) to install the PWA on mobile/desktop.
6. Whenever you update code locally, push changes with:
   ```powershell
   git add .
   git commit -m "Describe your update"
   git push origin main
   ```
   *(On Oracle Cloud VM, SSH in and run `git pull && docker compose -f docker-compose.prod.yml up --build -d`.)*
