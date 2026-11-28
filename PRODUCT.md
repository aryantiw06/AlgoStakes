# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Existing Vite + React 18 + TypeScript + Tailwind CSS frontend (`AlgoStakes-main/frontend`). Baseline build was repaired with minimal behavior-preserving fixes before redesign.

## Users

Primary users are crypto traders and investors evaluating short-horizon market direction. They use the dashboard to inspect real market data, generate multi-agent forecasts, understand confidence/risk/disagreement, and verify forecast integrity on Algorand TestNet. Success means they can quickly trust the signal, understand why it was produced, and act or investigate with confidence.

## Product Purpose

AlgoStakes is a multi-agent financial market forecasting platform with on-chain Algorand verification. It combines quantitative ML, specialist AI agent deliberation, calibrated consensus, and cryptographic auditability. Success is a credible, clear, auditable decision-support experience where users can generate and inspect forecasts without ambiguity.

## Positioning

A verifiable market-intelligence dashboard that pairs multi-agent/ML forecast synthesis with cryptographic Algorand TestNet proof, rather than presenting opaque predictions.

## Operating Context

Users access a web dashboard, select supported assets, review market charts/indicators, trigger forecast jobs, monitor pipeline progress, inspect agent reasoning, review consensus and adversarial risk, and verify forecast hashes/transactions on-chain. Wallet and staking features use Pera Wallet on Algorand TestNet.

## Capabilities and Constraints

- Preserve existing functionality: asset selection, market data display, forecast generation/polling, consensus/adversarial/agent/history/verification views, wallet connect/sign/disconnect, staking flows, explorer links.
- Preserve real data and existing API/backend/blockchain/Gemini/ML integrations; no dummy data.
- Frontend presentation-only redesign: no backend, DB schema, API contract, or business logic changes.
- Existing claims/integrations to preserve: AlgoStakes name, multi-agent forecast pipeline, Google GenAI/Gemini agent framing as currently represented, ML/quantitative model framing as currently represented, Algorand TestNet verification, Pera Wallet, staking.
- Do not fabricate testimonials, partnerships, metrics, customers, certifications, or performance claims.
- Accessibility/responsive behavior should be improved as part of presentation polish (specific standard undecided).

## Evidence on Hand

- Existing frontend implementation in `AlgoStakes-main/frontend/src`.
- Existing README claims and product framing in `AlgoStakes-main/README.md`.
- Existing on-chain verification/staking/wallet flows in frontend code and backend-integrated APIs.

## Product Principles

- **Trust before spectacle** - Visual polish must increase credibility, clarity, and auditability.
- **Evidence is visible** - Forecasts, agent reasoning, risk, and verification proof should be easy to inspect.
- **Preserve working truth** - Real data, integrations, and behavior remain intact; presentation changes only.
- **Premium but disciplined** - Fintech-grade refinement without decorative noise that obscures decisions.
- **State clarity** - Loading, progress, empty, error, success, and connected-wallet states are first-class.

## Accessibility & Inclusion

No explicit accessibility standard was confirmed. Redesign should preserve/improve keyboard usability, focus visibility, contrast, responsive behavior, and reduced-motion handling where feasible within presentation scope.
