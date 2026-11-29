<p align="center"><img src="docs/diagrams/banner.svg" alt="AlgoStakes: forecasts you can audit, not just trust" width="100%"></p>

<p align="center">
<img src="https://img.shields.io/badge/Algorand-TestNet-111827?logo=algorand" alt="Algorand TestNet">
<img src="https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/React-18-20232A?logo=react" alt="React 18">
<img src="https://img.shields.io/badge/Google-Gemini-4285F4?logo=google&logoColor=white" alt="Gemini">
<img src="https://img.shields.io/badge/TEAL-v8-7C83FF" alt="TEAL v8">
</p>

<p align="center">
<a href="#-the-problem-and-our-answer">Why</a> ·
<a href="#-product-tour">Tour</a> ·
<a href="#%EF%B8%8F-system-architecture">Architecture</a> ·
<a href="#-how-a-forecast-is-made">Pipeline</a> ·
<a href="#-proof-on-chain">Proof</a> ·
<a href="#-quick-start">Quick start</a> ·
<a href="#-staking-contract">Staking</a>
</p>

**AlgoStakes** is an auditable market intelligence platform for crypto traders and investors. It combines quantitative ML with four AI agents, builds a calibrated consensus with adversarial risk dampening, and commits each forecast hash to **Algorand TestNet** before the forecast horizon elapses.

> [!WARNING]
> **TestNet only.** The staking contract is unaudited and not ready for real funds. Nothing here is financial advice.

---

## 🎯 The Problem and Our Answer

| The problem | The AlgoStakes answer |
|---|---|
| Predictions can be quietly edited after the fact | Each forecast's SHA-256 hash is committed on-chain |
| A single model is a single point of view | A Random Forest plus three specialist agents |
| Agreement can turn into overconfidence | An Adversarial Contrarian challenges the consensus |
| Backtests can leak future data | Expanding-window walk-forward validation |
| Failed data sources can be hidden | Typed errors, no silent fallbacks |

> On-chain verification shows that a forecast **has not changed since it was committed**. It does not show that the forecast is correct.

---

## 📸 Product Tour

| Dashboard | Agent Breakdown |
|:---:|:---:|
| <img src="docs/screenshots/dashboard.png" alt="Dashboard"> | <img src="docs/screenshots/agents.png" alt="Agent breakdown"> |
| **On-Chain Verification** | **Wallet & Staking** |
| <img src="docs/screenshots/verification.png" alt="Verification"> | <img src="docs/screenshots/staking.png" alt="Wallet and staking"> |

<!-- To add your screenshots, upload files to docs/screenshots/ using the same four names. See docs/screenshots/README.md -->

---

## 🏗️ System Architecture

<img src="docs/diagrams/architecture.svg" alt="System architecture" width="100%">

| Layer | Path | Responsibility |
|---|---|---|
| API | `app/api/v1/endpoints/` | HTTP routing, request validation, typed error responses |
| Services | `app/services/` | Market data, consensus, blockchain commits, verification |
| ML | `app/ml/` | Feature engineering, walk-forward validation, probability calibration |
| Agents | `app/agents/` | Gemini client and the four agents |
| Core | `app/core/` | Settings, database session, RFC 8785 canonicalization and hashing |
| Models and schemas | `app/models/`, `app/schemas/` | ORM tables, DTOs, structured agent output schemas |

<details>
<summary><b>🔁 Request lifecycle</b></summary>
<br>
<img src="docs/diagrams/request-lifecycle.svg" alt="Request lifecycle" width="100%">
</details>

<details>
<summary><b>🗃️ Data model</b></summary>
<br>
<img src="docs/diagrams/data-model.svg" alt="Conceptual data model" width="100%">
</details>

---

## 🔬 How a Forecast Is Made

<img src="docs/diagrams/pipeline.svg" alt="Forecast pipeline" width="100%">

### 🤖 The agent swarm (`google-genai`)

| Agent | Focus |
|---|---|
| 📈 Technical Analyst | Moving average crosses, RSI-14 divergence, Bollinger bandwidth |
| 🌍 Macro & Volume Analyst | 24h volume, liquidity regime, market dominance |
| 🛡️ Quantitative Risk Analyst | ATR-14 volatility regime, stop-loss invalidation levels |
| ⚔️ Adversarial Contrarian | Challenges the preliminary consensus, flags traps, outputs risk factor α from 0 to 1 |

### ⚖️ Consensus engine

<img src="docs/diagrams/consensus.svg" alt="Consensus engine" width="100%">

- Combines ML and agent probability distributions
- Computes an **Agent Disagreement Index (D)**
- In trap regimes, an adversarial penalty dampens conviction and widens the neutral band

### 🧠 Quantitative ML

- Regularized Random Forest classifier with an L2 baseline
- Calibrated probabilities for **Bullish, Neutral, Bearish**
- Walk-forward, expanding-window cross-validation to avoid lookahead leakage

<img src="docs/diagrams/walk-forward.svg" alt="Walk-forward validation" width="100%">

### 🧾 Data integrity

Real CoinGecko data is stored as immutable point-in-time snapshots, with 5-minute caching to avoid rate limits. External failures return typed error responses.

---

## 🔐 Proof On-Chain

<img src="docs/diagrams/verification.svg" alt="On-chain verification sequence" width="100%">

1. Serialize the forecast as **RFC 8785** canonical JSON
2. Compute its **SHA-256** hash
3. Send a TestNet payment transaction with `ALGOSTAKES:v2:` + hash in the note field (0.001 ALGO fee)
4. Verify independently through public AlgoNode indexers

---

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Database | SQLite (WAL mode) |
| AI / ML | Google Gemini (`google-genai`), Random Forest |
| Blockchain | Algorand TestNet, TEAL v8, Pera Wallet |
| Testing | Pytest |

<details>
<summary><b>📁 Project structure</b></summary>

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
├── docs/
│   ├── diagrams/
│   └── screenshots/
├── .env.example
└── pytest.ini
```

The staking contract consists of `approval.teal` and `clear.teal`.
</details>

---

## 🚀 Quick Start

**Prerequisites:** Python 3.10+, Node.js 18+ with npm, a Gemini API key, and a funded Algorand TestNet account.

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

API docs: http://localhost:8000/docs · Health: http://localhost:8000/api/v1/health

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

## 💰 Staking Contract

Connect, sign and disconnect with **Pera Wallet**. Stake TestNet ALGO, claim rewards, withdraw, and follow transactions through explorer links.

| Plan | Lock period | APY (simple interest) |
|:---:|:---:|:---:|
| 1 | 5 minutes | 8% |
| 2 | 10 minutes | 14% |
| 3 | 30 minutes | 22% |

Short lock periods suit TestNet demos.

<img src="docs/diagrams/staking.svg" alt="Staking lifecycle" width="100%">

| Call | Behaviour |
|---|---|
| Opt-in | Initializes the user's local state |
| `stake` | Grouped with a payment of at least 1 ALGO; one active stake per user |
| `fund_pool` | Grouped payment that adds funds to the reward pool |
| `claim` | Pays accrued rewards |
| `withdraw` | Returns stake plus rewards after the lock period |
| Close-out | Allowed only when the user has no active stake |

---

## 🌌 Design System: "Night Ephemeris"

- Dark navy observation-console interface
- IBM Plex Sans for text, IBM Plex Mono for numbers
- Indigo for actions, green and red for market movement, amber for annotations
- Desktop left rail, mobile bottom navigation

See `DESIGN.md` and `PRODUCT.md` for details.

---

<p align="center"><b>AlgoStakes ⚡</b><br><i>Forecasts you can audit, not just trust.</i></p>
