# Twiggy Genie

Chat-based food ordering. You type what you want (“something spicy under 300, no peanuts, I am vegetarian”), and Genie searches, fills the cart, shows a preview and waits for your “yes” before ordering.

It includes a FastAPI commerce backend, a remote MCP server and a Next.js web app.

## Demo

| | Link |
|---|---|
| Demo video | **[▶ Watch on Google Drive](https://drive.google.com/file/d/1koFxdXvC_VaKE5imbLa_QqhZ3O2OgEQ1/view?usp=sharing)** |
| Demo video (copy in this repository, 43 s) | [docs/demo.mp4](docs/demo.mp4) |
| Live web app | Not deployed yet |
| Live API | Not deployed yet |

The screenshots and the repository video were recorded before the dish photos were added.

### Screenshots

| Login | Order preview |
|---|---|
| ![Login](docs/screenshots/01-login.png) | ![Preview](docs/screenshots/02-preview.png) |

| Order tracking | Allergy handling |
|---|---|
| ![Tracking](docs/screenshots/03-order-tracking.png) | ![Allergies](docs/screenshots/04-allergies.png) |

| Jain food | Past orders |
|---|---|
| ![Jain](docs/screenshots/05-jain.png) | ![Orders](docs/screenshots/06-orders.png) |

<img src="docs/screenshots/07-mobile.png" alt="Mobile view" width="320">

## Features

- Streaming chat with a visible tool trace and a live cart
- Multi-turn edits, such as “make it two”, and past-order memory (“the usual”)
- Hinglish requests, such as “kuch teekha chahiye, 300 ke andar”
- Allergy and diet restrictions (veg, eggetarian, Jain) enforced on the server
- Live order tracking over server-sent events
- Eight MCP tools for external clients
- Photos for all 46 dish names

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python 3.11+, FastAPI, SQLAlchemy |
| Database | PostgreSQL (Docker and production), SQLite (quick local runs) |
| AI and tools | Official MCP SDK, Anthropic SDK, rule-based fallback planner |
| DevOps | Docker Compose, GitHub Actions, Render, Vercel, Neon |

## Architecture

```mermaid
flowchart LR
  B[Next.js web app] -->|REST and SSE| A[FastAPI]
  A --> G[Genie agent]
  G -->|Streamable HTTP| M["/mcp"]
  E[External MCP clients] --> M
  A --> S[services.py]
  M --> S
  S --> D[(PostgreSQL or SQLite)]
```

One process serves both REST and `/mcp`. More detail is in [ARCHITECTURE.md](ARCHITECTURE.md).

## Project structure

```
apps/api/twiggy       API, guardrails, order simulator, Genie agent
apps/mcp/twiggy_mcp   MCP server
apps/web              Web app (dish photos in public/food)
data/                 120 restaurants, 3,000 dishes, 40 intents
tests/                pytest suite
evals/                end-to-end evaluation cases and results
scripts/              packaging and photo scripts
docs/                 demo video, screenshots, MCP Inspector report
```

## Getting started

You need Python 3.11+ and Node.js 20.9+.

```bash
git clone <your-repository-url>
cd <repository-folder>
```

### Option 1: Docker

```bash
docker compose up --build
```

### Option 2: Run locally

Terminal 1 (backend):

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m twiggy.seed
uvicorn twiggy.main:app --port 8000
```

Terminal 2 (web):

```bash
cd apps/web
npm ci
npm run dev
```

| Service | URL |
|---|---|
| Web app | http://localhost:3000 |
| API docs | http://localhost:8000/docs |
| Health check | http://localhost:8000/healthz |
| MCP endpoint | http://localhost:8000/mcp |

No API key is needed. Without one, chat uses the rule-based planner.

### Configuration

To change settings, copy `.env.example` to `.env`. The copied file points to PostgreSQL, so start it first with `docker compose up -d db`. Never commit `.env`.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string. SQLite is used if unset |
| `ANTHROPIC_API_KEY` | Lets Claude plan the chat |
| `GENIE_MODEL` | Model used by Genie |
| `GENIE_DAILY_LLM_TURNS` | Daily cap on paid chat turns |
| `CORS_ORIGINS` | Allowed web origins |
| `ENFORCE_OPEN_HOURS` | Reject orders outside opening hours |
| `NEXT_PUBLIC_API_URL` | API address used by the web app |

## API

| Method and path | Purpose |
|---|---|
| `POST /api/auth/signup`, `/login`, `/logout` | Accounts |
| `GET`, `PATCH /api/me` | Profile, diet and allergies |
| `GET /api/me/preferences` | Preferences |
| `GET /api/restaurants`, `/api/restaurants/{id}/menu` | Catalogue |
| `GET`, `DELETE /api/cart`, `POST /api/cart/items` | Cart |
| `POST /api/orders/preview`, `POST /api/orders` | Confirm and place an order |
| `GET /api/orders`, `/api/orders/{id}`, `/api/orders/{id}/stream` | History and tracking |
| `POST /api/orders/{id}/cancel` | Cancel |
| `POST /api/chat` | Chat with Genie |
| `POST /api/eval/token` | Public test token (rate limited) |

## MCP server

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

Get a token:

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Then run `npx @modelcontextprotocol/inspector`, choose **Streamable HTTP**, enter `http://localhost:8000/mcp` and add the header `Authorization: Bearer <token>`.

For Cursor (`~/.cursor/mcp.json`):

```json
{ "mcpServers": { "twiggy": {
  "url": "http://localhost:8000/mcp",
  "headers": { "Authorization": "Bearer tg_YOUR_TOKEN" }
} } }
```

## Safety

- An order needs a single-use confirmation ID that expires and is tied to the user and the cart.
- Genie’s model is never given `place_order`. The server calls it only after the user says yes.
- Orders above ₹2,000 need a second confirmation.
- Diet and allergen checks run in search, in the MCP tools and again in the service layer.
- Directive text in restaurant and dish data is stripped by pattern matching.

External MCP clients can call `preview_order` and `place_order` themselves, so keep your client’s tool-approval prompt on.

## Testing

### Unit and integration tests

```bash
pytest -q
```

Result on 27 December 2026 (Python 3.12, SQLite): **73 passed**.

| File | What it covers |
|---|---|
| `test_agent.py` | Model cannot place orders, waits for yes, chat allergies |
| `test_auth.py` | Signup, login, test tokens, user isolation |
| `test_guardrails.py` | Blocked dishes, rechecks at order time, injection stripping |
| `test_hardening.py` | Replay, expiry, closed restaurants, allergy phrasing |
| `test_mcp.py` | Bearer authentication, end-to-end MCP client |
| `test_orders.py` | Confirmations, concurrency, high value, order lifecycle |
| `test_production.py` | Rate limit, disabled test controls, Render settings |
| `test_restrictions_delivery.py` | Every dish against diets and allergens, delivery, opening hours |

To run the tests on PostgreSQL, set `TEST_DATABASE_URL` to an empty test database.

### End-to-end evals

```bash
python evals/run_evals.py
python evals/run_evals.py --base-url https://YOUR-API   # against a deployment
```

| Metric (rule-based planner) | Result |
|---|---|
| Cases (40 dataset intents and 6 adversarial) | 46 |
| Task success | 46/46 |
| Constraint violations | 0 |
| Average tool calls | 3.7 |
| LLM cost | $0 |

The rule planner was developed against these intents, so this is a regression check, not a measure of how well it handles new requests. The Claude chat path has not been tested with a live model.

See [evals/RESULTS.md](evals/RESULTS.md) and [evals/failure_analysis.md](evals/failure_analysis.md).

### MCP Inspector

All eight tools were listed and exercised. Missing tokens, wrong tokens, blocked dishes and made-up confirmation IDs were refused. See [docs/mcp-inspector.md](docs/mcp-inspector.md).

### Frontend

```bash
cd apps/web
npm run build
npm run typecheck
```

### Continuous integration

The [workflow](.github/workflows/ci.yml) runs tests on SQLite and PostgreSQL, the evals, the web build and type check, and a Docker build on each push and pull request.

## Deployment (Neon, Render, Vercel)

1. Push the project to GitHub.
2. Create a Neon PostgreSQL project and copy its connection string, including `?sslmode=require`.
3. In Render, choose **New > Blueprint** and select the repository. Set `DATABASE_URL`, `CORS_ORIGINS` and optionally `ANTHROPIC_API_KEY`.
4. In Vercel, import the repository with root directory `apps/web` and set `NEXT_PUBLIC_API_URL` to your Render address.
5. Set `CORS_ORIGINS` in Render to your exact Vercel address, with no trailing slash, and redeploy.
6. Check `/healthz`, place a test order, and add the live links to the Demo table.

Render’s free service sleeps when idle, so the first request can be slow. `render.yaml` enforces opening hours, so closed restaurants refuse orders.

## Known limitations

- Allergy detection in chat is pattern-based and can miss unusual phrasing. Set allergies in your profile.
- Allergen data comes from the dataset. The app cannot detect wrong labels or cross-contamination. For example, Bhel Puri has no gluten tag.
- The rule planner understands a limited range of phrasing.
- There are no database migrations yet.
- Rate limits and daily caps are held in memory, so they assume a single server.
