# AlgoStakes ⚡

> **Multi-Agent Financial Market Forecasting Platform with On-Chain Algorand Verification**

AlgoStakes is an independently developed, auditable financial market intelligence platform. It synthesizes quantitative machine learning with a 4-persona multi-agent reasoning swarm, computes an evidence-based calibrated consensus with adversarial risk dampening, and commits every forecast cryptographically to the Algorand Testnet before the forecast horizon elapses.

---

## Key Features & Demonstrated Innovation

1. **Deterministic Separation of Quantitative ML & Agent Swarm:**
   - **Quantitative Pipeline:** Walk-forward expanding-window cross-validation with regularized Random Forest classifier and L2 baseline, producing calibrated three-class directional probabilities ($P_{\text{Bullish}}, P_{\text{Neutral}}, P_{\text{Bearish}}$) without lookahead data leakage.
   - **Reasoning Swarm (`google-genai`):** Four differentiated specialist agents:
     - **Technical Analyst:** Moving average crosses, RSI-14 momentum divergence, Bollinger bandwidth.
     - **Macro & Volume Analyst:** 24h trading volume participation, liquidity regime, market dominance.
     - **Quantitative Risk Analyst:** ATR-14 volatility regime, dynamic stop-loss invalidation thresholds.
     - **Adversarial Contrarian (Devil's Advocate):** Evaluates preliminary consensus, identifies liquidity sweeps and bull/bear traps, and outputs an Adversarial Risk Factor $\alpha \in [0.0, 1.0]$.

2. **Calibrated Three-Class Consensus Engine:**
   - Combines $P_{\text{ML}}$ and qualitative specialist distributions.
   - Computes an **Agent Disagreement Index ($D$)** measuring stance dispersion.
   - Automatically applies an **Adversarial Risk Penalty** that dampens directional conviction and expands the neutral/uncertainty band during trap regimes.

3. **Cryptographic Algorand Testnet Anchoring:**
   - Formats forecast into an RFC 8785 deterministic canonical JSON string.
   - Computes SHA-256 state commitment hash.
   - Submits a standard payment transaction to the Algorand Testnet committing `b"ALGOSTAKES:v2:" + canonical_sha256` into the 1,000-byte `note` field (standard 0.001 ALGO fee).
   - Verifiable independently off-chain and on-chain via public AlgoNode testnet indexers.

4. **Production Hygiene & Zero Silent Fallbacks:**
   - Real CoinGecko market data ingestion with immutable `MarketDataSnapshot` points-in-time and 5-minute caching to strictly prevent rate limiting.
   - Typed domain error envelopes for external service failures.

---

## Project Structure

```text
AlgoStakes/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI Application & Lifespan
│   │   ├── core/                    # Settings, SQLite WAL Engine, RFC 8785 Security
│   │   ├── models/                  # SQLAlchemy 2.0 ORM (Asset, Snapshot, Forecast, etc.)
│   │   ├── schemas/                 # Pydantic v2 DTOs & Structured Output Schemas
│   │   ├── services/                # MarketData, ConsensusEngine, Blockchain, Verification
│   │   ├── ml/                      # Feature Engineering, WalkForward, Calibrated Pipeline
│   │   ├── agents/                  # Google GenAI Client, Base Agent, 4 Specialist Personas
│   │   └── api/v1/endpoints/        # Assets, Market, Jobs, Forecasts, Verification
│   └── tests/                       # 13 Automated Pytest Integration & Unit Tests
├── frontend/
│   ├── src/
│   │   ├── components/dashboard/    # PriceChart, ConsensusCard, AdversarialAlert, AgentGrid
│   │   ├── components/verification/ # VerificationModal & On-Chain Audit Inspector
│   │   ├── api/                     # Axios Client & Typed Endpoints
│   │   └── App.tsx                  # Root Financial Intelligence Dashboard
└── pytest.ini
```

---

## Quickstart Guide

### Prerequisites
- Python 3.14 (or Python >=3.10)
- Node.js >= 18 and npm

### 1. Backend Setup & Run

```bash
cd backend
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env   # Add GEMINI_API_KEY and ALGORAND_SPONSOR_MNEMONIC
PYTHONPATH=. uvicorn app.main:app --reload --port 8000
```
- Interactive API Documentation: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`

### 2. Frontend Setup & Run

```bash
cd frontend
npm install
npm run dev
```
- Access the financial intelligence dashboard at: `http://localhost:3000`

### 3. Run Automated Tests

```bash
PYTHONPATH=. backend/.venv/bin/pytest
```
- All 13 unit and integration tests (indicators, ML leakage, canonical hashing, consensus mathematics, and end-to-end forecast execution) execute with 100% pass rate.
