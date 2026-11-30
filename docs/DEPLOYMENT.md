# Vaak (वाक्) — Deployment Guide

This guide covers containerized local/self-hosted deployment via Docker Compose and the deferred Cloudflare Python Workers + Neon PostgreSQL setup.

> [!NOTE]
> Cloudflare hosting and public deployment are deferred until local verification is finalized. Docker Compose is the primary supported way to run the full stack today.

---

## 1. Docker Compose Deployment (Current)

The repository includes a complete production-style two-container setup (`docker-compose.yml`):
- **`web` (`docker/web.Dockerfile` + `docker/nginx.conf`)**: Exports the Expo web app with `EXPO_PUBLIC_SAME_ORIGIN=true`, serves static assets via Nginx on port `3000` (and `127.0.0.1:8000` for local OAuth callback routing), and proxies `/api/*` and `/health` to `backend`.
- **`backend` (`services/backend/Dockerfile`)**: Runs FastAPI on Python 3.12 with `uv`, `ffmpeg`, `espeak-ng`, and the 114 MB Piper English voice model (`en_US-ljspeech-high.onnx`), persisting SQLite state in the `visitor-data` volume (`/app/var/visitors.sqlite3`).

```sh
docker compose up --build
```

---

## 2. Cloudflare Python Worker Setup (Deferred)

`services/backend/src/main.py` already exposes the Cloudflare Workers ASGI entrypoint (`Default = asgi.entrypoint(app)`), and `services/backend/wrangler.jsonc` configures `compatibility_flags: ["python_workers"]`.

### Steps to Deploy (Future):
1. **Authenticate Wrangler**:
   ```sh
   npx wrangler login
   ```
2. **Review `services/backend/wrangler.jsonc`**:
   Confirms `main: "src/main.py"` and `compatibility_flags: ["python_workers"]`.
3. **Local Worker Simulation**:
   ```sh
   cd services/backend
   npx wrangler dev
   ```
4. **Deploy to Cloudflare Workers**:
   ```sh
   cd services/backend
   npx wrangler deploy
   ```

---

## 3. Neon PostgreSQL & Hyperdrive Configuration (Deferred)

Currently, Vaak persists visitor sessions, demo carts, Zepto OAuth tokens, and COD preferences in SQLite (`VISITOR_DB_PATH`). When migrating to stateless edge Workers:

1. Create a serverless PostgreSQL database on [Neon](https://neon.tech).
2. Add an async PostgreSQL driver (such as `asyncpg`) to `services/backend/pyproject.toml` and wire `DATABASE_URL` in `services/backend/src/core/`.
3. Configure Cloudflare Hyperdrive:
   ```sh
   npx wrangler hyperdrive create vaak-db-hyperdrive \
     --connection-string="postgres://[user]:[password]@[neon-host]/[dbname]?sslmode=require"
   ```
4. Uncomment and populate the `hyperdrive` block in `services/backend/wrangler.jsonc`:
   ```jsonc
   "hyperdrive": [
     {
       "binding": "HYPERDRIVE",
       "id": "<YOUR_HYPERDRIVE_ID>"
     }
   ]
   ```

---

## 4. Secrets Management

Never commit secrets to Git or include them in client builds. Set server secrets via Wrangler CLI when deploying to Cloudflare:

```sh
cd services/backend
npx wrangler secret put SARVAM_API_KEY
```

*(Note: The default Zepto integration uses a public PKCE OAuth client via `ZEPTO_CLIENT_ID` and `ZEPTO_REDIRECT_URI` and does not require `ZEPTO_CLIENT_SECRET` unless you register a confidential OAuth client.)*
