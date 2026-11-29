# Vaak (वाक्) — Voice-First AI Shopping Assistant

> **Vaak (वाक्)** is an Indian-context, voice-first AI shopping assistant designed to make digital commerce effortless through natural speech, starting with grocery ordering via Zepto.

---

## Quick start with Docker Compose

From the repository root, run:

```sh
docker compose up --build
```

Open [Vaak on port 3000](http://localhost:3000). You can check the backend at [the API health endpoint](http://localhost:3000/api/v1/health).

### Local `.env` setup

Without a Sarvam API key, Vaak opens in scripted demo mode. You can follow the prompts next to the microphone and place a simulated order. With **Voice On**, Docker reads English demo replies using Piper and falls back to eSpeak NG for other languages. The first build downloads the 114 MB [Piper voice model](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/ljspeech/high/MODEL_CARD).

To enable real Sarvam voice and AI, create a root `.env` from the example if you don't already have one:

```sh
cp .env.example .env
```

Set these values in the root `.env`:

```dotenv
SARVAM_API_KEY=replace_with_your_sarvam_key
ZEPTO_REDIRECT_URI=http://localhost:8000/api/v1/auth/zepto/callback
```

Run `docker compose up --build` for the first start. After changing `.env`, run `docker compose up -d` to apply the new values. Compose uses shell values first, then the root `.env`, then the optional `services/backend/.env` for `SARVAM_API_KEY` and `ZEPTO_CLIENT_ID`. To try scripted demo mode with a saved key, run `SARVAM_API_KEY= docker compose up --build`.

With a Sarvam key, choose **Use Demo Shop** to try real voice with simulated orders, or **Connect to Zepto** to sign in with your Zepto account. Open Vaak at `localhost:3000` so the OAuth callback on `localhost:8000` can share its session cookie. Leave `ZEPTO_CLIENT_ID` unset to use the built-in public OAuth client. If you use a different client, set its ID and the exact callback URL registered for it. The OAuth flow obtains each user's MCP access token after sign-in.

Compose saves visitor sessions and demo carts to SQLite in the `visitor-data` volume. The separate `services/backend/.env.example` documents settings for running FastAPI directly.

---

## 1. Product Philosophy

- **Voice shopping**: Ask Vaak to find products and update the cart. The shopper screen shows items, quantities, and prices for review.
- **Voice checkout**: Say “Place order” to start checkout. The shopper flow reads back the cart and asks for confirmation. Once you confirm a live order, Vaak opens Zepto’s online payment page. Cash on delivery is disabled. Demo orders skip payment and delivery.
- **Cart and pricing**: The backend uses Zepto for live catalog, cart, and checkout data. The Demo Shop uses a simulated catalog and cart.
- **Multilingual Support**: Supports Indian English, Hindi, and regional Indic languages powered by Sarvam AI.

---

## 2. Monorepo Architecture

```text
vaak/
├── apps/
│   └── mobile/                # React Native + Expo SDK 58 (Expo Router, TypeScript)
│       ├── src/               # Application code, hooks, components
│       └── app.json           # Permissions and Android configuration
│
├── services/
│   └── backend/               # FastAPI + uv (Python 3.12)
│       ├── src/
│       │   ├── api/routes/    # /health, /voice, /chat, /cart, /orders, /me
│       │   ├── core/          # Config, logging, error handlers
│       │   ├── schemas/       # Pydantic v2 data models
│       │   └── services/      # Sarvam client, Zepto MCP, voice orchestrator
│       ├── tests/             # Pytest asynchronous test suite
│       └── Dockerfile         # Backend container
│
├── docker/                    # Web image and Nginx proxy
├── docker-compose.yml         # Starts the web app and API together
├── docs/                      # ARCHITECTURE, SETUP, API, INTEGRATIONS, DEPLOYMENT
├── .vscode/                   # Settings, recommended extensions, launch/task configs
└── package.json               # Root monorepo scripts
```

---

## 3. Technology Stack

- **Web and mobile client**: React Native 0.88, Expo SDK 58, Expo Router, TypeScript.
- **Backend Service**: Python 3.12, FastAPI, Pydantic v2, uv, Pytest.
- **Docker Compose**: Nginx serves the Expo web build and proxies API requests to FastAPI.
- **Voice Intelligence**: Sarvam AI (`saaras:v4` STT, `bulbul:v4-flash` TTS, `sarvam-105b-conversations` LLM).
- **Quick Commerce**: Zepto MCP Server (`https://mcp.zepto.co.in/mcp`).
- **Local storage**: SQLite stores visitor sessions, demo carts, and Zepto sign-in tokens. No separate database service is required.

---

## 4. Local Development Commands

### Local development without Docker

Use Node.js 22 with npm, plus `uv` and Python 3.12 or later. The commands below run **from the repository root**.

```sh
npm ci
```

For real Sarvam voice, create `services/backend/.env` from `services/backend/.env.example` and fill in `SARVAM_API_KEY`. The direct backend reads its own `.env`. It defaults to the callback at `http://localhost:8000/api/v1/auth/zepto/callback` and uses `services/backend/var/visitors.sqlite3` for local state.

In one terminal, start FastAPI. The npm script changes into `services/backend` and `uv run` installs Python dependencies as needed.

```sh
npm run backend
```

In another terminal, start the web app. The npm prefix runs Expo from `apps/mobile`.

```sh
npm --prefix apps/mobile run web
```

Open the URL Expo prints, usually `http://localhost:8081`. The web app calls the backend at `http://localhost:8000` by default. Install `ffmpeg` (including `ffprobe`) for audio format support and `espeak-ng` for offline demo speech.

### Other commands from the repository root

| Command | What it does |
| --- | --- |
| `npm run mobile` | Starts the Expo development server from `apps/mobile`. |
| `npm run android` | Starts Expo from `apps/mobile` and opens Android on an available emulator or connected device. |
| `npm run test:backend` | Runs pytest from `services/backend`. |
| `npm run typecheck` | Runs the mobile TypeScript check from `apps/mobile`. |
| `npm run lint` | Runs Ruff in `services/backend`, then Expo lint in `apps/mobile`. |

If you're already in `apps/mobile`, use `npm run web`, `npm start`, or `npm run android` directly. If you're already in `services/backend`, use `uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000`.

---

## 5. Environment & Manual Setup Instructions

See [docs/SETUP.md](docs/SETUP.md) for Android Studio, Android SDK, emulator, and USB debugging setup on Fedora Linux KDE.
