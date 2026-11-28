/**
 * VaultPanel — live Delta-Neutral Adaptive Vault protocol math.
 * All values are evaluated by the shared backend risk engine and committed in
 * Canonical Payload v2.1. This component never signs or submits transactions.
 */
import React, { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  Calculator,
  ExternalLink,
  Layers,
  RefreshCw,
  TrendingUp,
} from 'lucide-react'
import { vaultApi, VaultInfo, VaultPreview, VaultSnapshot, VaultState } from '../../api/vault'

interface VaultPanelProps {
  assetId: string
  assetSymbol?: string
}

function pct(value: number, digits = 2) {
  return `${(value * 100).toFixed(digits)}%`
}

function algo(value: number, digits = 2) {
  return `${value.toLocaleString(undefined, { maximumFractionDigits: digits })} ALGO`
}

function MathCell({
  symbol,
  label,
  value,
  equation,
  accent = 'text-brand-accent',
}: {
  symbol: string
  label: string
  value: string
  equation: string
  accent?: string
}) {
  return (
    <div className="border-t border-brand-line bg-transparent px-1 py-3">
      <div className="flex items-center justify-between gap-2">
        <span className={`num text-sm font-semibold ${accent}`}>{symbol}</span>
        <span className="data-label">{label}</span>
      </div>
      <div className="num mt-2 text-xl font-semibold text-brand-chalk">{value}</div>
      <div className="num mt-1 break-words text-[11px] text-brand-muted">{equation}</div>
    </div>
  )
}

function NumberInput({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string
  value: string
  onChange: (next: string) => void
  placeholder: string
}) {
  return (
    <label className="block">
      <span className="data-label mb-1.5 block">{label}</span>
      <input
        type="number"
        step="any"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="num w-full rounded-lg border border-brand-line bg-brand-canvas px-3 py-2 text-xs text-brand-chalk placeholder:text-brand-muted focus:border-brand-accent focus:outline-none"
      />
    </label>
  )
}

export const VaultPanel: React.FC<VaultPanelProps> = ({ assetId, assetSymbol }) => {
  const [info, setInfo] = useState<VaultInfo | null>(null)
  const [preview, setPreview] = useState<VaultPreview | null>(null)
  const [state, setState] = useState<VaultState | null>(null)
  const [snapshots, setSnapshots] = useState<VaultSnapshot[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Blank means "use the live forecast". Explicit values create a scenario.
  const [navInput, setNavInput] = useState('')
  // Typing in NAV is debounced so each keystroke does not trigger a preview
  // (and therefore a market-price) request.
  const [debouncedNavInput, setDebouncedNavInput] = useState('')
  const [maxProbInput, setMaxProbInput] = useState('')
  const [confidenceInput, setConfidenceInput] = useState('')
  const [disagreementInput, setDisagreementInput] = useState('')
  const [alphaInput, setAlphaInput] = useState('')

  const numeric = (raw: string): number | undefined => {
    const parsed = Number(raw)
    return raw.trim() !== '' && Number.isFinite(parsed) ? parsed : undefined
  }

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedNavInput(navInput), 400)
    return () => window.clearTimeout(timer)
  }, [navInput])

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params = {
        assetId,
        navAlgo: numeric(debouncedNavInput),
        maxProb: numeric(maxProbInput),
        confidence: numeric(confidenceInput),
        disagreement: numeric(disagreementInput),
        contrarianRiskFactor: numeric(alphaInput),
      }
      const [infoResult, previewResult, stateResult, snapshotResult] = await Promise.all([
        vaultApi.getInfo(),
        vaultApi.getPreview(params),
        vaultApi.getState(assetId, params.navAlgo),
        vaultApi.getSnapshots(assetId, 5),
      ])
      setInfo(infoResult)
      setPreview(previewResult)
      setState(stateResult)
      setSnapshots(snapshotResult)
    } catch (err: any) {
      setError(err?.message || 'Vault preview unavailable')
    } finally {
      setLoading(false)
    }
  }, [assetId, debouncedNavInput, maxProbInput, confidenceInput, disagreementInput, alphaInput])

  useEffect(() => {
    void load()
  }, [load])

  const applyExample = () => {
    setMaxProbInput('0.39')
    setConfidenceInput('0.39')
    setDisagreementInput('0.09')
    setAlphaInput('0.85')
  }

  const risk = preview?.risk
  const hedge = preview?.hedge
  const deployment = preview?.vault

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2 className="text-sm font-semibold text-brand-chalk">Delta-neutral adaptive vault</h2>
          <p className="mt-1 text-xs text-brand-muted">
            Live risk engine for {assetSymbol || assetId.toUpperCase()} · staking yield fully hedged · no transaction is signed here
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`chip ${deployment?.deployed ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive' : 'border-brand-annotation/25 bg-brand-annotation/10 text-brand-annotation'}`}>
            {deployment?.status || 'LOADING'}
          </span>
          <button
            type="button"
            onClick={() => void load()}
            disabled={loading}
            className="btn-quiet !px-2.5 !py-1.5"
            title="Refresh preview"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="mx-5 mt-5 flex items-start gap-2 rounded-lg border border-brand-negative/25 bg-brand-negative/10 px-3 py-2.5 text-xs text-brand-negative">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="p-5">
        <div className="grid grid-cols-2 gap-3 px-1 py-4 sm:grid-cols-3 lg:grid-cols-5">
          <NumberInput label="NAV (ALGO)" value={navInput} onChange={setNavInput} placeholder={String(preview?.inputs.nav_algo ?? 100000)} />
          <NumberInput label="Raw max prob → q" value={maxProbInput} onChange={setMaxProbInput} placeholder={preview?.inputs.max_prob.toFixed(4) || '0.5600'} />
          <NumberInput label="Calibrated conf. C" value={confidenceInput} onChange={setConfidenceInput} placeholder={preview?.inputs.confidence.toFixed(2) || '0.39'} />
          <NumberInput label="Disagreement D" value={disagreementInput} onChange={setDisagreementInput} placeholder={preview?.inputs.disagreement.toFixed(3) || '0.09'} />
          <NumberInput label="Risk penalty α" value={alphaInput} onChange={setAlphaInput} placeholder={preview?.inputs.contrarian_risk_factor.toFixed(2) || '0.85'} />
          <button
            type="button"
            onClick={applyExample}
            className="text-left text-[11px] text-brand-accent transition-colors hover:text-blue-300 sm:col-span-2 lg:col-span-5"
          >
            Load worked example (C = 0.39, D = 0.09, α = 0.85 → ρ = 0.7225)
          </button>
        </div>
      </div>

      {risk ? (
        <div className="space-y-6 border-t border-brand-line px-5 py-5">
          <div>
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <Calculator className="h-4 w-4 text-brand-accent" />
              <h3 className="text-[13px] font-semibold text-brand-chalk">Protocol math &amp; risk engine</h3>
              <span className="num text-[11px] text-brand-muted">
                {risk.risk_schema_version} · {info?.canonical_schema_version || 'forecast-canonical-v2.1'}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <MathCell symbol="ρ" label="Risk shrink" value={risk.rho.toFixed(4)} equation={`1 − 0.25·D − 0.30·α`} />
              <MathCell symbol="q" label="Conviction" value={risk.q.toFixed(6)} equation={`max_prob × ρ (single haircut)`} accent="text-blue-300" />
              <MathCell symbol="δ_max" label="Delta tolerance" value={`${risk.delta_max_bps} bps`} equation={`0.05 × ρ · NAV`} accent="text-brand-annotation" />
              <MathCell symbol="g" label="Directional sleeve" value={pct(risk.gross_sleeve)} equation={risk.directional_halted ? 'halted: α ≥ 0.90 → g = 0' : `min(1, σ_t/σ_r) × q`} accent="text-purple-300" />
              <MathCell symbol="w_s" label="Staking sleeve" value={pct(risk.staking_sleeve)} equation={`0.60 × ρ`} accent="text-brand-positive" />
              <MathCell symbol="H" label="Short hedge" value={algo(risk.hedge_notional_algo)} equation={`β × w_s × NAV`} accent="text-brand-annotation" />
              <MathCell symbol="h" label="Hedge ratio" value={risk.hedge_ratio.toFixed(4)} equation={`H / (β·w_s·NAV)`} />
              <MathCell symbol="δ_net" label="Net delta" value={`${risk.delta_net_bps} bps`} equation={risk.net_delta_within_tolerance ? 'within tolerance ✓' : 'outside tolerance ✕'} accent={risk.net_delta_within_tolerance ? 'text-brand-positive' : 'text-brand-negative'} />
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="space-y-3 rounded-panel border border-brand-line bg-brand-raised/40 p-4">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-brand-accent" />
                <h3 className="text-[13px] font-semibold text-brand-chalk">Allocation</h3>
              </div>
              {[
                { label: 'Staking sleeve', value: risk.staking_sleeve, color: 'bg-brand-positive' },
                { label: 'Directional (paired L/S)', value: risk.gross_sleeve, color: 'bg-purple-400' },
                { label: 'Hedge notional / NAV', value: risk.hedge_notional_algo / (preview?.inputs.nav_algo || 1), color: 'bg-brand-annotation' },
              ].map((row) => (
                <div key={row.label}>
                  <div className="flex justify-between text-[11px] text-brand-muted">
                    <span>{row.label}</span>
                    <span className="num font-semibold text-brand-chalk">{pct(row.value)}</span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-brand-canvas">
                    <div className={`h-full ${row.color}`} style={{ width: `${Math.min(100, row.value * 100)}%` }} />
                  </div>
                </div>
              ))}
              <div className="num border-t border-brand-line pt-2 text-[11px] text-brand-muted">
                Daily staking accrual ≈ {risk.daily_staking_accrual_algo.toFixed(6)} ALGO · σ_realized {(risk.sigma_realized_daily * 100).toFixed(2)}%/day
              </div>
            </div>

            <div className="space-y-2 rounded-panel border border-brand-line bg-brand-raised/40 p-4">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-brand-annotation" />
                <h3 className="text-[13px] font-semibold text-brand-chalk">Simulated perps / basis hedge</h3>
              </div>
              {hedge && (
                <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-[11px]">
                  <span className="text-brand-muted">Venue</span><span className="num text-brand-chalk">{hedge.venue}</span>
                  <span className="text-brand-muted">Spot / perp mark</span><span className="num text-brand-chalk">${hedge.spot_price_usd} / ${hedge.perp_mark_usd}</span>
                  <span className="text-brand-muted">Basis</span><span className="num text-brand-chalk">{hedge.basis_bps} bps</span>
                  <span className="text-brand-muted">Funding (8h)</span><span className="num text-brand-chalk">{(hedge.funding_rate_8h * 100).toFixed(4)}%</span>
                  <span className="text-brand-muted">Daily funding</span><span className="num text-brand-chalk">{hedge.daily_funding_algo.toFixed(6)} ALGO</span>
                  <span className="text-brand-muted">Price source</span><span className="num text-brand-chalk">{hedge.price_source}</span>
                </div>
              )}
              <p className="text-xs text-brand-muted">{hedge?.note}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-brand-line bg-brand-canvas p-4">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <TrendingUp className="h-4 w-4 text-brand-positive" />
              <span className="text-brand-muted">Rebalance:</span>
              <span className={`font-semibold ${preview?.rebalance.required ? 'text-brand-annotation' : 'text-brand-positive'}`}>
                {preview?.rebalance.required ? 'REQUIRED' : 'NOT REQUIRED'}
              </span>
              <span className="num text-brand-muted">{preview?.rebalance.reasons.join(', ') || 'none'}</span>
              {preview?.rebalance.risk_reducing_only && (
                <span className="chip border-brand-annotation/25 bg-brand-annotation/10 text-brand-annotation">
                  risk-reducing only (halt active)
                </span>
              )}
            </div>
            <div className="num max-w-full truncate text-[11px] text-brand-muted sm:max-w-md" title={preview?.canonical_sha256}>
              Canonical v2.1 SHA-256: {preview?.canonical_sha256}
            </div>
          </div>

          {state && (
            <div className="num text-[11px] text-brand-muted">
              NAV/share: {state.nav_per_share.toFixed(6)} · total shares: {state.total_shares.toFixed(2)} · {state.note}
              {deployment?.explorer_url && (
                <a href={deployment.explorer_url} target="_blank" rel="noreferrer" className="ml-2 inline-flex items-center gap-0.5 text-brand-accent hover:text-blue-300">
                  App #{deployment.app_id} <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          )}

          {snapshots.length > 0 && (
            <div className="border-t border-brand-line pt-3">
              <div className="data-label mb-2">Committed risk snapshots</div>
              <div className="space-y-1">
                {snapshots.map((snapshot) => (
                  <div key={snapshot.forecast_id} className="num flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-brand-muted">
                    <span className="text-brand-accent">{new Date(snapshot.submitted_at).toLocaleString()}</span>
                    <span>ρ={snapshot.risk.rho}</span>
                    <span>q={snapshot.risk.q}</span>
                    <span>δ_max={snapshot.risk.delta_max_bps}bps</span>
                    <span className="truncate">{snapshot.canonical_sha256.slice(0, 16)}…</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="border-t border-brand-line px-5 py-10 text-center text-xs text-brand-muted">
          {error ? 'Vault preview could not be loaded.' : loading ? 'Evaluating vault risk from backend…' : 'No vault preview returned by the backend.'}
        </div>
      )}
    </section>
  )
}
