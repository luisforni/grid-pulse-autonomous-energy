# GridPulse — Autonomous Energy Grid

Decentralized smart grid management platform where autonomous AI agents buy, sell, and store energy in real-time across urban power networks.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      Smart Grid                         │
│                                                         │
│  [Prosumer Agents]  ←→  [Auction Engine]  ←→  [Storage]│
│  (Solar + Sell)          (FastAPI/DB)         (Batteries)│
│                              ↕                          │
│  [Consumer Agents]  ←→  [Stabilizer Agents]             │
│  (Smart Loads)          (Freq/Voltage Guard)            │
└─────────────────────────────────────────────────────────┘
        ↕ MQTT v5 (IoT edge)         ↕ REST / WebSocket
   Edge Devices                  Dashboard / Operators
```

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI + Uvicorn |
| AI Agents | LangGraph + LangChain + OpenAI |
| Database | TimescaleDB (PostgreSQL) |
| Migrations | Alembic |
| Message Broker | MQTT v5 (Mosquitto) |
| Cache / PubSub | Redis |
| Containerization | Docker Compose |
| Testing | pytest-asyncio |
| Observability | Prometheus + FastAPI Instrumentator |

## Agent Types

- **Prosumer** — Household with solar panels. Sells surplus energy at optimal price.
- **Consumer** — Smart appliance / industrial load. Buys when price is below threshold.
- **Storage** — Battery (residential/commercial). Buy cheap → store → inject when expensive.
- **Stabilizer** — Substation monitor. Emits financial incentives to prevent brownouts.

## Getting Started

```bash
# 1. Clone and setup
bash scripts/dev_setup.sh
source .venv/bin/activate

# 2. Start infrastructure
docker compose up -d db redis mosquitto

# 3. Run migrations
cd backend
alembic upgrade head

# 4. Start API
uvicorn app.main:app --reload

# 5. Open docs
open http://localhost:8000/docs
```

## Running Tests

```bash
cd backend
pytest -v
```

## API Overview

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/agents/` | List grid agents |
| POST | `/api/v1/agents/` | Register new agent |
| POST | `/api/v1/auctions/` | Open auction round |
| POST | `/api/v1/auctions/{id}/bids` | Submit energy bid |
| POST | `/api/v1/auctions/{id}/clear` | Clear auction (match bids) |
| GET | `/api/v1/metrics/{substation_id}` | Real-time grid metrics |
| POST | `/api/v1/decisions/{agent_id}` | Trigger agent AI decision |

## Environment Variables

Copy `.env.example` to `.env` and configure:

```
OPENAI_API_KEY=sk-...
DATABASE_URL=postgresql+asyncpg://gridpulse:secret@localhost:5432/gridpulse
MQTT_HOST=localhost
```

## Branch Strategy

| Branch | Purpose |
|---|---|
| `develop` | Active development |
| `release` | Release candidates |
| `pro` | Production |
