<div align="center">

<img src="apps/mobile/assets/images/favicon.png" alt="Vaak Logo" width="88" height="88" />

# Vaak (वाक्)

### Voice-First AI Quick-Commerce Assistant Built for Elderly Shoppers

Vaak makes quick commerce effortless for elderly users and Indian families. Instead of navigating dense menus, tiny buttons, or complex checkout screens, users speak naturally in Indian English, Hindi, or 10 regional Indic languages to search groceries, review their cart visually, and place orders via **Zepto**.

[![Expo SDK 58](https://img.shields.io/badge/Expo-SDK%2058-000020?style=flat-square&logo=expo&logoColor=white)](apps/mobile/package.json)
[![React Native 0.88](https://img.shields.io/badge/React%20Native-0.88-61DAFB?style=flat-square&logo=react&logoColor=black)](apps/mobile/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?style=flat-square&logo=fastapi&logoColor=white)](services/backend/pyproject.toml)
[![Sarvam AI](https://img.shields.io/badge/Voice%20AI-Sarvam%20AI-6366F1?style=flat-square)](docs/INTEGRATIONS.md)
[![Zepto MCP](https://img.shields.io/badge/Commerce-Zepto%20MCP-7C3AED?style=flat-square)](docs/INTEGRATIONS.md)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](docker-compose.yml)

[Built for Elderly Shoppers](#built-for-elderly-shoppers) · [Choose Your Mode](#choose-your-mode) · [Quick Start](#quick-start) · [Environment Variables](#environment-variables-and-api-keys) · [60-Second Walkthrough](#interactive-60-second-walkthrough) · [Architecture](#architecture) · [API Explorer](#api-explorer) · [Documentation](#documentation)

</div>

---

## Built for Elderly Shoppers

There are **48 million urban seniors in India** (UNFPA 2023), yet only **5% use online shopping services independently** (HelpAge India). Around **66% say apps have confusing design** and **51% fear transaction errors**. Over **70% of elderly parents depend on their children for ordering** (NITI Aayog 2024) — and working adult children often forget or miss orders, especially during workdays.

Quick-commerce apps have made ordering items very easy, but they are still very hard to use for elderly people in Indian households. They end up constantly asking a family member for even a simple order.

**Vaak** solves this. It is a voice-first AI assistant that lets older people order on quick-commerce platforms by speaking in their own language. For example, they can start by saying:

> *"Mujhe 1 kilo pyaaz aur 1 kilo gobhi chahiye."*

Vaak figures out what they need, searches for it via the Zepto MCP integration, continues the conversation naturally — offering cheaper alternatives, warning about poor-reviewed products, suggesting substitutes — and once the cart is final, asks for confirmation before redirecting to UPI payment. The entire quick-commerce experience feels like a natural conversation.

We go voice-first because elderly people find it hard to navigate complex interfaces, type things out, or decode e-commerce jargon. They are far more comfortable speaking in their own language. With Vaak, they no longer have to wait for their children.

### Product Goals

- More than **70% voice checkout completion** for users aged 60+
- End-to-end order creation under **120 seconds** for a 3–4 item basket
- At least **4 monthly orders per active senior user**, replacing routine kirana runs and calls to children

### What Makes Vaak Different

- **Patient, Jargon-Free Voice Companion** — Speaks warmly and concisely (1–2 short sentences at a time) in Indian English, Hindi, or 10 regional Indic languages via Sarvam AI (`saaras:v4` STT, `sarvam-105b-conversations` LLM, `bulbul:v4-flash` TTS), without technical jargon.
- **Calm, Accessible Shopper Interface** — Uses high-legibility `Atkinson Hyperlegible Next` typography, a high-contrast paper-and-ink palette, reduced-motion support, and a clean single-focus microphone view by default (advanced developer tabs stay hidden unless toggled on).
- **Voice-First, Not Voice-Only** — Every spoken action is paired with visual product cards, pack sizes, unit prices, and live cart totals so elders can verify items before paying.
- **Deterministic Backend Guardrails** — The LLM extracts intent and issues structured tool calls (capped at 2 per turn); FastAPI deterministically validates cart math, pricing, and checkout state.
- **Zero-Key Demo Out of the Box** — No API keys? Run Docker Compose and test the full 3-turn voice shopping and checkout flow locally with offline Piper / eSpeak NG speech.

---

## Choose Your Mode

Vaak adapts automatically based on your environment variables and shop selection in the app:

| Mode | Requirements | Voice Engine | Catalog & Orders | Best For |
| --- | --- | --- | --- | --- |
| **1. Scripted Demo Mode** | None (works out of the box) | Scripted 3-turn prompts + Piper (EN) / eSpeak NG TTS | Simulated Demo Shop (SQLite) with 40+ grocery items | Trying Vaak immediately with zero setup |
| **2. Demo Shop + Real Voice** | `SARVAM_API_KEY` | Live Sarvam STT, LLM (`sarvam-105b-conversations`), and Indic TTS | Simulated Demo Shop (SQLite) with 40+ items and multilingual Indic search aliases | Testing Hindi/Hinglish/Indic speech without placing real orders |
| **3. Live Zepto + Real Voice** | `SARVAM_API_KEY` + Zepto OAuth login | Live Sarvam STT, LLM, and Indic TTS | Live Zepto MCP (`https://mcp.zepto.co.in/mcp`) | Real grocery search, cart sync, and checkout via UPI payment or opt-in COD |

> [!NOTE]
> Live Zepto orders use **online payment (UPI) by default**: after Vaak confirms your cart, it redirects to Zepto's payment page where you open a UPI app (GooglePay, PhonePe, etc.) and enter your PIN unassisted — the voice assistant is silent during this step. **Cash on Delivery (COD)** is opt-in: toggle it on in the bottom right of the shopper screen. Note that COD may still require UPI QR scanning if the delivery rider does not carry exact change, and quick-commerce platforms sometimes temporarily disable COD. Users must already know how to use a UPI app.

---

## Quick Start

Expand the setup path that matches how you want to run Vaak:

<details open>
<summary><strong>Option A: Docker Compose (Recommended — Web + API in one command)</strong></summary>

1. **Start in Scripted Demo Mode** (no `.env` required):

   ```sh
   docker compose up --build
   ```

   > The first backend build downloads the 114 MB [Piper English voice model](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/ljspeech/high/MODEL_CARD) and installs `espeak-ng` for offline fallback speech.

2. **Open the app**:
   - Web UI: [http://localhost:3000](http://localhost:3000)
   - Backend Health: [http://localhost:3000/api/v1/health](http://localhost:3000/api/v1/health)

3. **Enable Real Sarvam Voice & Live Zepto** (optional):

   ```sh
   cp .env.example .env
   ```

   Edit `.env` at the repository root:

   ```dotenv
   SARVAM_API_KEY=replace_with_your_sarvam_key
   ZEPTO_REDIRECT_URI=http://localhost:8000/api/v1/auth/zepto/callback
   ```

   Apply changes:

   ```sh
   docker compose up -d
   ```

   - Choose **Use Demo Shop** for real voice with simulated orders, or **Connect to Zepto** to sign in via Zepto PKCE OAuth.
   - Always open Vaak at `http://localhost:3000` so the OAuth callback on `http://localhost:8000` shares the `localhost` session cookie.
   - Leave `ZEPTO_CLIENT_ID` unset to use the built-in public OAuth client, or set both `ZEPTO_CLIENT_ID` and its exact registered callback URL.
   - To force Scripted Demo Mode even with a saved `.env` key:

     ```sh
     SARVAM_API_KEY= docker compose up --build
     ```

   Docker Compose persists visitor sessions and demo carts to SQLite inside the `visitor-data` volume.

</details>

<details>
<summary><strong>Option B: Local Development Without Docker (FastAPI + Expo Web)</strong></summary>

**Prerequisites**: Node.js 22, `uv`, Python 3.12+, `ffmpeg` (including `ffprobe` for audio validation), and `espeak-ng` (for offline demo TTS).

1. **Install JavaScript workspace dependencies** from the repository root:

   ```sh
   npm ci
   ```

2. **Configure backend environment** (optional — skip for Scripted Demo Mode):

   ```sh
   cp services/backend/.env.example services/backend/.env
   ```

   Add your `SARVAM_API_KEY` inside `services/backend/.env`. Direct FastAPI reads `services/backend/.env` and stores local state in `services/backend/var/visitors.sqlite3`.

3. **Start the backend** (Terminal 1):

   ```sh
   npm run backend
   ```

   FastAPI starts at [http://localhost:8000](http://localhost:8000) with interactive OpenAPI docs at [http://localhost:8000/docs](http://localhost:8000/docs).

4. **Start the web client** (Terminal 2):

   ```sh
   npm --prefix apps/mobile run web
   ```

   Open the URL printed by Expo (usually [http://localhost:8081](http://localhost:8081)).

</details>

<details>
<summary><strong>Option C: Mobile & Android Emulator / Physical Device</strong></summary>

From the repository root (with the backend running via `npm run backend`):

```sh
# Start the Expo dev server (scan QR with Expo Go / dev client)
npm run mobile

# Start Expo with tunneling (helpful across restrictive networks)
npm run mobile:tunnel

# Launch directly on a connected Android device or emulator
npm run android
```

See [docs/SETUP.md](docs/SETUP.md) for full Android Studio, SDK, emulator, and USB debugging instructions.

</details>

---

## Environment Variables and API Keys

Docker Compose resolves variables in priority order: **shell environment -> root `.env` -> `services/backend/.env`**. Direct local FastAPI runs read `services/backend/.env`.

<details>
<summary><strong>View all Backend, Docker, and Client Environment Variables</strong></summary>

### API Keys & Authentication

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `SARVAM_API_KEY` | Optional | `""` | Sarvam AI API key. Leave empty for Scripted Demo Mode; set it to enable real Indic STT/TTS/LLM and Zepto live mode. |
| `ZEPTO_CLIENT_ID` | Optional | `576d1696ca6ecbf3f9eb0db780546d50` | Public Zepto PKCE OAuth client ID. Override only if using your own registered client. |
| `ZEPTO_REDIRECT_URI` | Optional | `http://localhost:8000/api/v1/auth/zepto/callback` | Exact OAuth callback URL registered for `ZEPTO_CLIENT_ID`. |
| `ZEPTO_CLIENT_SECRET` | Optional | `""` | Optional client secret (not required by the default public PKCE client). |

### Backend Service & Integrations (`services/backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | Runtime environment (`development` / `production`). |
| `DEBUG` | `true` | FastAPI debug flag (`false` in Docker Compose). |
| `HOST` | `0.0.0.0` | Bind host for Uvicorn. |
| `PORT` | `8000` | Bind port for Uvicorn. |
| `CORS_ORIGINS` | `http://localhost:8081,http://localhost:19006,exp://localhost:8081,*` | Comma-separated allowed CORS origins. |
| `SARVAM_STT_ENDPOINT` | `wss://api.sarvam.ai/speech-to-text-realtime/ws` | Sarvam Speech-to-Text endpoint. |
| `SARVAM_TTS_ENDPOINT` | `wss://api.sarvam.ai/text-to-speech/ws` | Sarvam Text-to-Speech endpoint. |
| `SARVAM_LLM_MODEL` | `sarvam-105b-conversations` | Conversational LLM model identifier. |
| `ZEPTO_MCP_ENDPOINT` | `https://mcp.zepto.co.in/mcp` | Hosted Zepto MCP endpoint. |
| `VISITOR_DB_PATH` | `var/visitors.sqlite3` | Path to SQLite file storing visitor sessions, demo carts, and OAuth tokens (`/app/var/visitors.sqlite3` in Docker). |
| `DATABASE_URL` | `""` | Optional PostgreSQL URL reserved for future Neon/Hyperdrive deployment. |

### Web & Mobile Client (`apps/mobile`)

| Variable | Default | Description |
| --- | --- | --- |
| `EXPO_PUBLIC_API_URL` | `""` | Explicit backend base URL override for Expo builds (auto-detects `localhost:8000` on web or Metro LAN IP on mobile if unset). |
| `EXPO_PUBLIC_SAME_ORIGIN` | `false` | Set to `true` (used in `docker/web.Dockerfile`) so web requests use same-origin `/api/*` via Nginx. |

</details>

---

## Interactive 60-Second Walkthrough

Try a complete voice shopping journey right after opening Vaak. Click each turn below to see what to say, how Vaak responds, and what runs under the hood:

<details open>
<summary><strong>Turn 1 — Search & Discover:</strong> <em>"I need two litres of milk and six eggs"</em></summary>

- **In Scripted Demo Mode**: Tap the microphone button (the prompt hint next to the mic shows the exact phrase for the current turn).
- **With Sarvam AI**: Speak naturally in English, Hindi, or Hinglish (for example, *"2 litre doodh aur 6 eggs chahiye"*).
- **What happens**:
  1. Audio duration/format is pre-validated locally (`src/utils/audio_validator.py`) before any STT call.
  2. `POST /api/v1/voice/transcribe` transcribes speech and detects the language.
  3. `POST /api/v1/chat/message` routes to `sarvam-105b-conversations`, invoking `search_products` / `search_multiple_products`.
  4. Vaak speaks a concise 1–2 sentence reply while displaying visual product cards with prices and pack sizes.

</details>

<details>
<summary><strong>Turn 2 — Confirm Cart Addition:</strong> <em>"Yes, add them to my cart"</em></summary>

- **In Scripted Demo Mode**: Tap the mic for the second scripted prompt.
- **With Sarvam AI**: Say *"Yes, add them to my cart"* or *"Haan daal do"*.
- **What happens**:
  1. The orchestrator calls `update_cart` for the selected items.
  2. FastAPI updates the authoritative cart state (SQLite-backed Demo Shop cart or Zepto MCP cart) and recalculates INR totals deterministically.
  3. In Live Zepto mode, cart mutations go through `apply_live_cart_update()` which verifies the change was actually reflected by Zepto before confirming. The `updated_cart` field in the chat response carries the refreshed cart state directly — no extra round-trip needed.
  4. Your Cart updates immediately on screen for visual verification.

</details>

<details>
<summary><strong>Turn 3 — Voice Checkout:</strong> <em>"Place order"</em></summary>

- **In Scripted Demo Mode**: Tap the mic for *"Place order"* — Vaak completes a simulated order with confirmation.
- **With Sarvam AI + Live Zepto**: Say *"Place order"* or *"ऑर्डर कर दो"*.
- **What happens**:
  1. The orchestrator triggers deterministic checkout validation.
  2. In **Demo Shop**, the order is confirmed immediately without payment.
  3. In **Live Zepto** (online payment, default): Vaak reads back your cart and total. After you confirm, it redirects to Zepto's payment page. You then open a UPI app (GooglePay, PhonePe, etc.) independently and enter your PIN to complete the transaction — **the voice assistant is silent during this redirect**.
  4. In **Live Zepto** (COD, opt-in): With the Cash on Delivery switch toggled on, confirming places the order directly. Important: COD may still require UPI QR scanning if the rider does not carry exact change. Quick-commerce platforms also sometimes temporarily disable COD — in that case the online UPI flow applies.

</details>

<details>
<summary><strong>Supported Languages (11 Spoken Profiles)</strong></summary>

Vaak maps automatic or explicit language codes to regional Sarvam `bulbul:v4-flash` speakers:

| Language | Code | Language | Code |
| --- | --- | --- | --- |
| Indian English | `en-IN` | Hindi | `hi-IN` |
| Bengali | `bn-IN` | Gujarati | `gu-IN` |
| Kannada | `kn-IN` | Marathi | `mr-IN` |
| Punjabi | `pa-IN` | Tamil | `ta-IN` |
| Telugu | `te-IN` | Malayalam | `ml-IN` |
| Odia | `od-IN` / `or-IN` | | |

</details>

---

## Payment Flow and Known Limitations

Understanding how Vaak handles payment helps set expectations for your users:

**Online UPI Payment (Default for Live Zepto)**
- Vaak confirms the cart verbally, then redirects the user to Zepto's secure payment page.
- The user must open a UPI app (GooglePay, PhonePe, Paytm, etc.) and enter their PIN independently. **The voice assistant goes silent during this redirect** — there is no voice guidance on the UPI app itself.
- Users must already know how to use a UPI app before using Vaak.

**Cash on Delivery (Opt-In)**
- Toggle **Cash on Delivery** in the bottom-right corner of the shopper screen.
- When enabled, confirmed checkouts place the order via `create_order` with `payment_method="COD"` — no payment page redirect.
- **Caveat**: Even with COD, delivery riders may not carry exact change. If that happens, the user must scan the rider's UPI QR code to pay — which also requires UPI familiarity.
- Quick-commerce platforms sometimes temporarily disable COD entirely. When disabled, the standard online UPI flow applies automatically.

**Demo Shop**
- Orders are confirmed immediately with no payment step — ideal for testing without real transactions.

---

## Architecture

### System Topology

```mermaid
flowchart LR
    Client["Expo App (Web / Android / iOS)\nReact Native 0.88 + TypeScript"]
    Proxy["Nginx Reverse Proxy\n(Docker Compose :3000)"]
    API["FastAPI Backend\nPython 3.12 + SQLite"]
    Sarvam["Sarvam AI\nSTT (saaras:v4) · LLM (sarvam-105b-conversations) · TTS (bulbul:v4-flash)"]
    Offline["Offline Demo Voice\nPiper (EN) + eSpeak NG"]
    Zepto["Zepto MCP Server\nhttps://mcp.zepto.co.in/mcp"]
    Demo["Demo Shop\nSimulated Catalog & Cart (40+ items)"]

    Client -->|"/api/* (Docker) or :8000 (Local)"| Proxy
    Proxy --> API
    Client -.->|"Direct Local Dev :8000"| API
    API <--> Sarvam
    API -.->|"Keyless Demo Fallback"| Offline
    API <-->|"Live Mode (PKCE OAuth)"| Zepto
    API <-->|"Demo Mode"| Demo
```

### Dual-Channel Voice Turn Flow

```mermaid
sequenceDiagram
    actor User
    participant App as Expo Client
    participant API as FastAPI Orchestrator
    participant STT as Sarvam STT / Demo Turn
    participant LLM as Sarvam 105B Agent
    participant Shop as Zepto MCP / Demo Shop
    participant TTS as Sarvam TTS / Piper

    User->>App: Speaks grocery request
    App->>API: POST /api/v1/voice/transcribe
    API->>API: Validate audio duration & format
    API->>STT: Transcribe audio
    STT-->>API: Transcript + detected language
    App->>API: POST /api/v1/chat/message
    API->>LLM: User intent + conversation memory
    LLM->>Shop: Tool calls (max 2 per turn)
    Shop-->>API: Structured products / cart state
    API->>TTS: Synthesize concise reply (<= 350 chars)
    API-->>App: Spoken audio + reply_text + visual ProductCards + updated_cart
    App-->>User: Plays audio & renders cart/cards for review
```

---

## Developer Mode and Zepto MCP Console

The app includes a built-in **Developer Mode** switch in the **top-right corner** of the header:

<details>
<summary><strong>What unlocks when you toggle Developer Mode ON?</strong></summary>

- **Tab Navigation Bar**: Reveals the bottom tabs (`Voice`, `Cart`, and `Zepto MCP` when connected to a live Zepto shop).
- **Voice Diagnostics & Activity Modal**: Inspect live tool execution logs, conversation turn history, audio file sizes, and microphone hardware metering.
- **Zepto MCP Interactive Console** (`apps/mobile/src/app/zepto.tsx`):
  - Ping `https://mcp.zepto.co.in/mcp` and measure upstream latency.
  - Inspect schemas and run non-destructive Zepto MCP tools directly (`search_products`, `search_multiple_products`, `get_product_details`, `list_saved_addresses`, `get_location_serviceability`, `view_cart`, `update_cart`, `list_order_history`, `get_order_detail`, `check_payment_status`, and more) with editable JSON payloads and full JSON-RPC request/response inspection.
  - Destructive order placement tools are intentionally filtered out of the manual test runner.

</details>

---

## API Explorer

When running the backend directly (`npm run backend`), explore and test every endpoint interactively at **[http://localhost:8000/docs](http://localhost:8000/docs)** (Swagger UI) or **[http://localhost:8000/redoc](http://localhost:8000/redoc)**.

<details>
<summary><strong>Try the API from your terminal (copy-ready <code>curl</code> examples)</strong></summary>

**1. Check health & configured integrations:**

```sh
curl -s http://localhost:3000/api/v1/health
```

*(Replace `:3000` with `:8000` if running FastAPI directly without Docker.)*

**2. Check active shop mode & demo prompt:**

```sh
curl -s http://localhost:3000/api/v1/shop
```

**3. Send a conversational shopping turn:**

```sh
curl -s -X POST http://localhost:3000/api/v1/chat/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "c1f729f2-2ea9-42b4-82a1-fae792b0fa1a",
    "message": "I need two litres of milk and six eggs",
    "language": "en-IN",
    "generate_audio": false
  }'
```

**4. Inspect the active cart:**

```sh
curl -s http://localhost:3000/api/v1/cart
```

</details>

---

## Monorepo Layout and Commands

```text
vaak/
├── apps/
│   └── mobile/                # React Native 0.88 + Expo SDK 58 (Expo Router, TypeScript)
│       ├── src/
│       │   ├── app/           # Screens: index (Voice), explore (Cart), zepto (MCP Console)
│       │   ├── components/    # ShopPicker, ShopperVoice, AppTabs, DeveloperMode
│       │   ├── hooks/         # Voice recorder & metering
│       │   └── services/      # Typed Vaak API client & voice-level helpers
│       └── app.json           # Permissions & Android configuration
│
├── services/
│   └── backend/               # FastAPI + uv (Python 3.12)
│       ├── src/
│       │   ├── api/routes/    # /health, /shop, /auth, /voice, /chat, /cart, /orders, /me, /zepto/mcp
│       │   ├── core/          # Config, logging, error handlers, SQLite visitor state
│       │   ├── schemas/       # Pydantic v2 models
│       │   ├── services/      # Sarvam client, Zepto MCP client, voice orchestrator
│       │   └── utils/         # Audio duration/format validator
│       ├── tests/             # Pytest asynchronous test suite
│       ├── wrangler.jsonc     # Cloudflare Python Worker config
│       └── Dockerfile         # Backend container (Piper + eSpeak NG + ffmpeg)
│
├── docker/                    # Expo web Nginx image & proxy configuration
├── docker-compose.yml         # Full-stack web + backend orchestration
└── docs/                      # Architecture, API, integrations, setup & deployment guides
```

### Root Workspace Scripts

| Command | Description | Where it runs |
| --- | --- | --- |
| `npm run backend` | Start FastAPI with `--reload` on port `8000` | `services/backend` |
| `npm --prefix apps/mobile run web` | Start Expo web app on port `8081` | `apps/mobile` |
| `npm run mobile` | Start Expo dev server | `apps/mobile` |
| `npm run mobile:tunnel` | Start Expo dev server with `--tunnel` | `apps/mobile` |
| `npm run android` | Start Expo and launch on Android device/emulator | `apps/mobile` |
| `npm run test:backend` | Run `uv run pytest` | `services/backend` |
| `npm run typecheck` | Run TypeScript check (`tsc --noEmit`) | `apps/mobile` |
| `npm run lint` | Run Ruff (`services/backend`) + Expo lint (`apps/mobile`) | Monorepo |

---

## Troubleshooting and FAQ

<details>
<summary><strong>Why is "Connect to Zepto" disabled in the Shop Picker?</strong></summary>

Zepto voice shopping requires a valid `SARVAM_API_KEY`. When `SARVAM_API_KEY` is missing or empty, Vaak automatically limits the experience to **Demo Shop** so you can still test the full flow safely.

</details>

<details>
<summary><strong>Zepto OAuth login completes, but the app doesn't switch to Live mode</strong></summary>

Make sure you opened Vaak at `http://localhost:3000` (not `127.0.0.1:3000`) when using Docker Compose. The Zepto OAuth callback lands on `http://localhost:8000/api/v1/auth/zepto/callback`, and the browser needs matching `localhost` hostnames to share the visitor session cookie.

</details>

<details>
<summary><strong>"Connect to Zepto" shows a warning before sign-in starts</strong></summary>

Before initiating Zepto PKCE OAuth, Vaak performs a preflight check of the authorization URL. If Zepto's authorization server returns a `domain_not_whitelisted` error, Vaak shows a warning that Zepto has not yet approved this website's redirect URI. This is expected in certain development or staging environments where the OAuth client's callback URL hasn't been registered yet.

</details>

<details>
<summary><strong>Can I place a Cash on Delivery (COD) order?</strong></summary>

Yes, COD is an opt-in option for connected Live Zepto mode. Toggle **Cash on Delivery** in the bottom right of the shopper screen — the card turns yellow and shows **Using COD by default**. Ask Vaak to place your order and confirm the cart review.

**Important caveats**:
- Even with COD, delivery riders may not carry exact change. If that happens, you will need to scan the rider's UPI QR code — which requires you to know how to use a UPI app.
- Quick-commerce platforms (including Zepto) sometimes temporarily disable COD. When disabled, the standard online UPI payment flow is used automatically.
- With COD off (the default), confirming checkout redirects you to Zepto's online payment page. You then open a UPI app (GooglePay, PhonePe, etc.) and enter your PIN independently to complete the payment.

</details>

<details>
<summary><strong>Voice recording stops or returns an empty transcript</strong></summary>

The backend inspects uploaded audio (`src/utils/audio_validator.py`) before calling Sarvam STT to avoid unnecessary API billing on silent, corrupted, or near-zero-duration recordings. In local non-Docker setups, verify `ffmpeg` and `ffprobe` are installed on your `PATH`.

</details>

---

## Documentation

| Guide | What's Inside |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | High-level design, core tenets, credential isolation, directory layout |
| [docs/API.md](docs/API.md) | Endpoint contracts and sample payloads across voice, chat, shop, auth, cart, and MCP |
| [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) | Sarvam AI models, Zepto PKCE OAuth, cart caching, opt-in COD, and SQLite persistence |
| [docs/SETUP.md](docs/SETUP.md) | Android Studio, Java/SDK paths, emulator, and USB debugging setup |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker Compose deployment and deferred Cloudflare Python Workers + Neon/Hyperdrive guide |