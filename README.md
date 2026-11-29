
# AlgoStakes ⚡

> **Multi-agent financial market forecasting with on-chain Algorand verification**

AlgoStakes is an auditable market intelligence platform for crypto traders and investors. It combines quantitative ML with four specialist AI agents, builds a calibrated consensus with adversarial risk dampening, and commits each forecast hash to the Algorand TestNet before the forecast horizon elapses.

> ⚠️ **TestNet only.** The staking contract is unaudited and not ready for real funds. Nothing here is financial advice.

---

## Features

### Quantitative ML pipeline
- Regularized Random Forest classifier with an L2 baseline
- Walk-forward, expanding-window cross-validation to avoid lookahead leakage
- Calibrated probabilities for three classes: Bullish, Neutral, Bearish

### Agent swarm (`google-genai`)

| Agent | Focus |
|---|---|
| Technical Analyst | Moving average crosses, RSI-14 divergence, Bollinger bandwidth |
| Macro & Volume Analyst | 24h volume, liquidity regime, market dominance |
| Quantitative Risk Analyst | ATR-14 volatility regime, stop-loss invalidation levels |
| Adversarial Contrarian | Challenges the preliminary consensus, flags traps, outputs risk factor α ∈ [0, 1] |

### Consensus engine
- Combines ML and agent probability distributions
- Computes an **Agent Disagreement Index (D)**
- Applies an adversarial risk penalty that dampens conviction and widens the neutral band in trap regimes

### On-chain verification
1. Serialize the forecast as RFC 8785 canonical JSON
2. Compute its SHA-256 hash
3. Send a TestNet payment transaction with `ALGOSTAKES:v2:` + hash in the note field (0.001 ALGO fee)
4. Verify independently through public AlgoNode indexers

### Wallet and staking
- Connect, sign and disconnect with **Pera Wallet**
- Stake TestNet ALGO, claim rewards and withdraw
- Explorer links for transactions

### Data integrity
- Real CoinGecko market data stored as immutable point-in-time snapshots
- 5-minute caching to avoid rate limits
- Typed error responses for external service failures, with no silent fallbacks

---

## How It Works

```text
CoinGecko snapshot
      │
      ├──► ML pipeline ───────┐
      │                       ├──► Consensus + adversarial penalty
      └──► Specialist agents ─┘                 │
                                                ▼
                                  Canonical JSON → SHA-256
                                                │
                                                ▼
                                     Algorand TestNet note
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Database | SQLite (WAL mode) |
| AI / ML | Google Gemini (`google-genai`), Random Forest |
| Blockchain | Algorand TestNet, TEAL v8, Pera Wallet |
| Testing | Pytest |

---

## Project Structure

```text
AlgoStakes/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app and lifespan
│   │   ├── core/            # Settings, database, RFC 8785 security
│   │   ├── models/          # ORM models
│   │   ├── schemas/         # DTOs and structured output schemas
│   │   ├── services/        # Market data, consensus, blockchain, verification
│   │   ├── ml/              # Features, walk-forward validation, calibration
│   │   ├── agents/          # Gemini client and specialist agents
│   │   └── api/v1/endpoints/
│   └── tests/
├── frontend/
│   └── src/
│       ├── components/dashboard/
│       ├── components/verification/
│       ├── api/
│       └── App.tsx
├── .env.example
└── pytest.ini
```

The staking contract consists of `approval.teal` and `clear.teal`.

---

## Getting Started

### Prerequisites
- Python 3.10 or later
- Node.js 18 or later, with npm
- Gemini API key
- Funded Algorand TestNet account

### 1. Configure environment
From the project root:

```bash
cp .env.example .env
```

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Access to Gemini agents |
| `COINGECKO_API_KEY` | Optional, blank by default |
| `ALGORAND_SPONSOR_MNEMONIC` | TestNet account that pays commitment fees |
| `ALGORAND_ALGOD_ADDRESS` | Algod node URL |
| `ALGORAND_INDEXER_ADDRESS` | Indexer URL |
| `DATABASE_URL` | Async SQLite connection |
| `SYNC_DATABASE_URL` | Sync SQLite connection |

See `.env.example` for the full list. **Never commit `.env` or your mnemonic.**

### 2. Run the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

### 3. Run the frontend
In a new terminal, from the project root:

```bash
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:3000

### 4. Run tests
From the project root, with the virtual environment active:

```bash
PYTHONPATH=backend pytest
```

Tests cover indicators, ML leakage, canonical hashing, consensus math and end-to-end forecasting.

---

## Staking Contract

| Plan | Lock period | APY (simple interest) |
|---|---|---|
| 1 | 5 minutes | 8% |
| 2 | 10 minutes | 14% |
| 3 | 30 minutes | 22% |

Short lock periods suit TestNet demos.

| Call | Behaviour |
|---|---|
| Opt-in | Initializes the user's local state |
| `stake` | Grouped with a payment of at least 1 ALGO; one active stake per user |
| `fund_pool` | Grouped payment that adds funds to the reward pool |
| `claim` | Pays accrued rewards |
| `withdraw` | Returns stake plus rewards after the lock period |
| Close-out | Allowed only when the user has no active stake |

Reward = `stake × APY × seconds elapsed / 31,536,000`

---

## Design System: "Night Ephemeris"

- Dark navy observation-console interface
- IBM Plex Sans for text, IBM Plex Mono for numbers
- Indigo for actions, green and red for market movement, amber for annotations
- Desktop left rail, mobile bottom navigation

See `DESIGN.md` and `PRODUCT.md` for details.
