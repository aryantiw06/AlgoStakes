---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: []
---

# AlgoStakes dashboard surface

Scope: web dashboard (`frontend/src/App.tsx`), Operate mode. Audience: active traders and investors checking a verified market signal before acting. Job: read the live price series, run and inspect a 24h multi-agent forecast, understand confidence/disagreement/adversarial risk, review vault risk and staking position, verify the on-chain record. Proof: real CoinGecko-backed bars, ML/agent consensus, and Algorand TestNet transaction records already returned by the frozen backend. Constraints: frontend-only; no invented balances, prices, returns, routes, or API calls.

## Direction contract

THESIS: A market-intelligence console drawn as a night observation atlas — a forecast is plotted and inspected, not merely announced. It refuses the generic admin grid of equal icon cards and the usual gradient hero.

OWN-WORLD: Deep navy ground #070B12, panel #0E1622, hairline #1E2B3A, chalk #E9EFF5. Amber #F2B65A marks selection and annotation only; emerald #2FD39B and red #FF6B72 mean positive and negative movement and nothing else; indigo #6E8CFF is the action colour. Tabular numerals, 1px coordinate rules, dot-size hierarchy, and plotted gridlines make the identity recognizable with content removed.

STORY: The trader lands on the live asset and its verified 14-day series, reads the consensus direction with confidence and disagreement, opens the four specialist analyses and the adversarial warning, checks the vault's real risk sleeves, and verifies the forecast hash. Wallet-connected staking totals and transactions are shown only when the wallet supplies them.

FIRST VIEWPORT: A compact left rail and a top utility bar holding asset selector, TestNet status, and wallet. Main area leads with a large price-and-series plate (about two thirds width) with the Run Forecast Pipeline action in its header; the right column holds the latest consensus readout, risk gauges, and honest empty states. Below the fold: agent analyses, vault math, forecast history, staking.

FORM: Night ephemeris, candidate 5 of the grounded list; seed:9da6044f176c585f. Code-led Operate build in existing Vite/React/Tailwind.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
