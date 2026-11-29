# Vaak (वाक्) — Voice-First AI Shopping Assistant

> **Vaak (वाक्)** is an Indian-context, voice-first AI shopping assistant designed to make digital commerce effortless through natural speech, starting with grocery ordering via Zepto.

---

## 1. Product Philosophy

- **Voice-First, Never Voice-Only**: Speech drives natural conversational discovery and cart building, while a visual interface allows users to inspect items, adjust quantities, review itemized prices, and make informed choices.
- **Voice Checkout**: Say “Place order” to check out. Connected Zepto orders require payment on Zepto’s UPI page. Cash on delivery is disabled. Demo orders skip payment and delivery.
- **Deterministic Business Logic**: The LLM extracts intents and suggests actions; the backend strictly computes prices, checks stock, and maintains authoritative cart state.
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
│       └── wrangler.jsonc     # Cloudflare Python Workers configuration
│
├── docs/                      # ARCHITECTURE, SETUP, API, INTEGRATIONS, DEPLOYMENT
├── .vscode/                   # Settings, recommended extensions, launch/task configs
└── package.json               # Root monorepo scripts
```

---

## 3. Technology Stack

- **Mobile Client**: React Native 0.88, Expo SDK 58, Expo Router, TypeScript.
- **Backend Service**: Python 3.12, FastAPI, Pydantic v2, uv, Pytest.
- **Cloud Runtime**: Cloudflare Python Workers (ASGI integration).
- **Voice Intelligence**: Sarvam AI (`saaras:v4` STT, `bulbul:v4-flash` TTS, `sarvam-105b-conversations` LLM).
- **Quick Commerce**: Zepto MCP Server (`https://mcp.zepto.co.in/mcp`).
- **Database & Pooling**: Neon PostgreSQL + Cloudflare Hyperdrive.

---

## 4. Quick Start Commands

### Docker Compose

From the repository root, run:

```sh
docker compose up --build
```

Open [Vaak on port 3000](http://localhost:3000). The frontend and backend use that same port. You can check the backend at [the API health endpoint](http://localhost:3000/api/v1/health).

With no `.env` file or credentials, the Voice screen opens in demo mode. Follow the prompts next to the microphone to add sample groceries and place a simulated order. Turn on **Developer Mode** to see the last simulated order in **Cart**. With **Voice On**, the Docker backend reads English demo replies aloud using Piper's female US English voice. It falls back to eSpeak NG for other languages. The first Docker build downloads the 114 MB voice model. To try demo mode with a saved key, run `SARVAM_API_KEY= docker compose up --build`. Demo checkout does not charge you or create a delivery. [Piper voice model](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/ljspeech/high/MODEL_CARD)

To use real Sarvam voice and AI, copy `services/backend/.env.example` to `services/backend/.env`, fill in `SARVAM_API_KEY`, and run `docker compose up --build` from the repository root. Compose loads the optional backend file when it starts the container. Vaak opens the shop selection page before the Voice screen:

- **Connect Zepto** signs in with your Zepto account. Open Vaak using `localhost:3000` so the browser can share the session cookie with the callback. Compose maps port `8000` on loopback for the registered callback at `http://localhost:8000/api/v1/auth/zepto/callback`. Stop the standalone backend before starting Compose if it already uses that port.
- **Continue without Zepto (simulated order)** uses real Sarvam with the demo shop and needs no Zepto login. Choose this if your OAuth callback is unavailable.

Compose reads `SARVAM_API_KEY` and `ZEPTO_CLIENT_ID` from the shell first, the root `.env` second, and `services/backend/.env` third. To customize the Compose OAuth callback, register the exact URL for your Zepto client and set `ZEPTO_REDIRECT_URI` in the root `.env` or export it in your shell. Zepto rejects the old Compose callback on port `3000`, so remove that override if it is still set.

After changing the env file, run `docker compose up -d` to apply the configuration. `docker compose build` only builds the images. Check [backend health](http://localhost:3000/api/v1/health) after startup. The Sarvam status is `configured` when the backend has a key and `development_mock` when it runs the scripted demo. An empty `SARVAM_API_KEY` exported in your shell overrides the file value. Run `unset SARVAM_API_KEY` to use the file.

Use **Switch shop** to change your selection. The same browser or app install keeps its shop choice and cart across refreshes and backend restarts. Compose stores visitor sessions in the `visitor-data` volume. Keep that volume to retain the data. A keyless demo cart remains available if you add a Sarvam key later.

### Local development without Docker

The same shop selection and demo behavior apply. Run the backend and Expo app in separate terminals. Optional backend settings go in `services/backend/.env`, using that directory's `.env.example` as the template. Local Zepto OAuth defaults to the port `8000` callback. The backend uses SQLite at `services/backend/var/visitors.sqlite3` by default. Set `VISITOR_DB_PATH` to override the path.

Install `espeak-ng` on your system and make it available on `PATH` to generate demo audio when running the backend without Docker.

### Root Workspace Commands

```bash
# 1. Start the FastAPI backend locally (with auto-reload)
npm run backend

# 2. Run backend test suite (Pytest)
npm run test:backend

# 3. Start Expo development server for the mobile app
npm run mobile

# 4. Launch mobile app on connected Android emulator or phone
npm run android

# 5. Run TypeScript typecheck on mobile
npm run typecheck

# 6. Run linting across backend (Ruff) and mobile (ESLint)
npm run lint
```

---

## 5. Environment & Manual Setup Instructions

Please consult [docs/SETUP.md](file:///home/anushtikoo/Desktop/hackathons/scalarxwisprflow/Vaak/docs/SETUP.md) for full instructions on setting up Android Studio, Android SDK platforms, emulator, and connecting a physical Android device via USB debugging on Fedora Linux KDE.
