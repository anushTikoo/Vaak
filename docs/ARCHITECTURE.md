# Vaak (वाक्) — System Architecture

## 1. High-Level System Architecture

```text
          Vaak Web & Mobile Client
    (React Native 0.88 + Expo SDK 58)
                     │
     HTTPS / HTTP (/api/* via Nginx :3000
         or direct FastAPI :8000)
                     │
                     ▼
              FastAPI Backend
           (Python 3.12 + Uvicorn)
       [Cloudflare Workers ASGI optional]
                     │
       ┌─────────────┼─────────────┐
       │             │             │
       ▼             ▼             ▼
   Sarvam AI     Zepto MCP       SQLite
 (STT/TTS/LLM)  (Catalog/Cart) (visitors.sqlite3)
       │             │
       ▼             ▼
  Piper / eSpeak  Demo Shop
 (Keyless Demo)  (40+ items, multilingual)
```

---

## 2. Core Tenets

1. **Voice-First, Not Voice-Only (Built for Elderly Shoppers)**:
   - Designed for Indian families and older adults (`VAAK_105B_SYSTEM_PROMPT` in `services/backend/src/services/voice/orchestrator.py`): Vaak responds in 1–2 warm, jargon-free sentences across Indian English, Hindi, and 10 regional Indic languages.
   - The shopper UI uses `Atkinson Hyperlegible Next` typography, high-contrast colors, reduced-motion support, and a single-focus microphone view by default (tabs and diagnostics stay hidden unless **Developer Mode** is toggled on).
   - Product cards, pack sizes, unit prices, and live cart totals remain visible on screen alongside spoken audio.
   - Checkout supports review confirmation (`review_checkout`), online UPI payment (default — redirects to Zepto's payment page; voice assistant goes silent during this redirect), and opt-in Cash on Delivery (`PUT /api/v1/shop/cash-on-delivery`) for live Zepto orders.

2. **Zero Deterministic Decisions in LLMs**:
   - The conversational LLM (`sarvam-105b-conversations`) extracts user intent and invokes structured tools (capped at `MAX_TOOL_CALLS_PER_TURN = 2` to avoid upstream rate spikes).
   - All pricing, cart totals, payment method rules, and checkout state transitions are enforced deterministically in FastAPI (`src/api/routes/cart.py` and `src/services/voice/orchestrator.py`).
   - Demo Shop tool call routing uses retry logic to ensure the correct tool is selected when the LLM response requires correction.

3. **Strict Credential & Network Isolation**:
   - The Expo web and mobile clients talk exclusively to the Vaak backend (`vaak_visitor` HttpOnly cookie on web, `X-Vaak-Visitor` header on native clients).
   - No Sarvam API keys or Zepto OAuth access/refresh tokens are ever exposed to client code.

4. **Zero-Key Local Demo & Offline Voice**:
   - When `SARVAM_API_KEY` is unset, Vaak runs in Scripted Demo Mode using deterministic 3-turn prompts (`DEMO_VOICE_PHRASES`), Piper neural TTS for English (`en_US-ljspeech-high.onnx`), `espeak-ng` fallback for other languages, and the SQLite-backed Demo Shop.
   - The Demo Shop catalog is defined in `demo_catalog.py` with 40+ grocery items spanning vegetables, fruits, dairy, grains, pulses, oils, and spices. Each item carries multilingual search aliases in Hindi, Tamil, Telugu, Bengali, Marathi, Punjabi, Gujarati, Kannada, Malayalam, and Odia — enabling natural queries like *"pyaaz"*, *"doodh"*, *"tamatar"*, *"chawal"*, *"dal"*.
   - When running with a Sarvam key in Demo Shop mode (`configured_demo` context), the full Sarvam LLM + live voice pipeline is active but all orders go through the simulated Demo Shop. Cart quantities and catalog context are injected into the 105B system prompt.

---

## 3. Directory Structure

```text
vaak/
├── apps/
│   └── mobile/                      # React Native 0.88 + Expo SDK 58 (Expo Router, TypeScript)
│       ├── assets/                  # App icons (favicon.png), fonts (AtkinsonHyperlegibleNext.ttf)
│       ├── src/
│       │   ├── app/
│       │   │   ├── _layout.tsx      # Root layout, ShopPicker gate, COD switch, Developer Mode switch
│       │   │   │                    #   (connectionWarning, preparedLogin, readyToConnect state,
│       │   │   │                    #    AbortController for preflight sign-in cancellation)
│       │   │   ├── index.tsx        # Primary Voice Home screen & shopper experience
│       │   │   ├── explore.tsx      # Cart screen (exposed in Developer Mode)
│       │   │   └── zepto.tsx        # Zepto MCP diagnostic console (Developer Mode + Live shop)
│       │   ├── components/          # ShopperVoice, ShopPicker, AppTabs, DeveloperMode, ShopContext
│       │   ├── hooks/               # useVoiceRecorder (mic capture & metering)
│       │   └── services/            # VaakApi client & audio level sampling
│       └── app.json                 # Expo & Android permissions configuration
│
├── services/
│   └── backend/                     # FastAPI backend (Python 3.12 + uv)
│       ├── src/
│       │   ├── api/routes/          # /health, /shop, /auth, /voice, /chat, /cart, /orders, /me, /zepto/mcp
│       │   ├── core/                # Config (Pydantic Settings), logging, errors, SQLite visitor state
│       │   ├── schemas/             # Pydantic v2 request/response models
│       │   ├── services/
│       │   │   ├── sarvam/          # Sarvam STT, TTS, and LLM client
│       │   │   ├── zepto/
│       │   │   │   ├── client.py    # Zepto MCP JSON-RPC client
│       │   │   │   └── demo_catalog.py  # 40+ grocery items with multilingual Indic aliases
│       │   │   └── voice/           # Voice orchestrator (intent routing, tool dispatch, TTS synthesis)
│       │   ├── utils/               # Audio duration & format pre-validator
│       │   └── main.py              # FastAPI app, visitor middleware, Cloudflare ASGI entrypoint
│       ├── tests/                   # Pytest asynchronous test suite
│       ├── Dockerfile               # Backend container (uv + Piper + eSpeak NG + ffmpeg)
│       ├── wrangler.jsonc           # Optional Cloudflare Python Worker configuration
│       └── pyproject.toml           # Managed via uv (Python >= 3.12)
│
├── docker/                          # Web Nginx image (web.Dockerfile, nginx.conf, backend.env)
├── docker-compose.yml               # Orchestrates Nginx web (:3000) + FastAPI backend + visitor-data volume
├── docs/                            # Architecture, API, integrations, setup & deployment guides
└── package.json                     # Root monorepo workspace scripts
```