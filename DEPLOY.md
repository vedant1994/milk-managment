# Free 24/7 Deployment Guide for Milk Hisab

Because Milk Hisab is a **PWA with background sync**, it needs **HTTPS** in production so phones and desktops can install it as an app and run Service Workers.

Below are the best **free** ways to publish Milk Hisab and keep it running **24 hours a day**.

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
1. Push this repo to GitHub.
2. In [render.com](https://render.com/), choose **New → Blueprint** and select your repo (uses [`render.yaml`](render.yaml)).
3. Paste your free **Neon** `DATABASE_URL` when prompted.
4. Note: Render's Free Web Service spins down after ~15 minutes of inactivity and wakes up on the next request (~30s cold start). For continuous uptime, set up a free 5-minute monitor on [UptimeRobot](https://uptimerobot.com/) or [cron-job.org](https://cron-job.org/) pointing to `https://<your-app>.onrender.com/api/health/`.

---

## Option 3: Free Python Hosting Without Docker — PythonAnywhere

If you prefer not to use Docker or add a card:
1. Create a free Beginner account at [pythonanywhere.com](https://www.pythonanywhere.com/) (`yourusername.pythonanywhere.com`, HTTPS included, persistent SQLite disk).
2. Upload/clone the repo, create a virtualenv, install `requirements.txt`, run `python manage.py migrate` and `collectstatic`.
3. Point the WSGI configuration file to `milk_hisab.wsgi.application` and set env vars (`DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY=...`, `DJANGO_ALLOWED_HOSTS=yourusername.pythonanywhere.com`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourusername.pythonanywhere.com`).
4. Note: Free PythonAnywhere accounts require clicking **"Run until 3 months from today"** in the Web tab once every 90 days.
