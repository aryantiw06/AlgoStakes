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
  ShieldCheck,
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
  accent = 'text-blue-400',
}: {
  symbol: string
  label: string
  value: string
  equation: string
  accent?: string
}) {
  return (
    <div className="rounded-xl border border-gray-800 bg-gray-950/60 p-3.5">
      <div className="flex items-center justify-between">
        <span className={`font-mono text-sm font-bold ${accent}`}>{symbol}</span>
        <span className="text-[10px] uppercase tracking-wider text-gray-500">{label}</span>
      </div>
      <div className="text-xl font-black text-white font-mono mt-2">{value}</div>
      <div className="text-[10px] text-gray-500 font-mono mt-1 break-words">{equation}</div>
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
      <span className="block text-[10px] uppercase tracking-wider text-gray-500 mb-1">{label}</span>
      <input
        type="number"
        step="any"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded-lg bg-gray-950 border border-gray-700 px-3 py-1.5 text-xs text-white font-mono placeholder:text-gray-600 focus:outline-none focus:border-blue-500"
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
    <section className="bg-[#111827] border border-indigo-900/40 rounded-2xl p-5 sm:p-6 space-y-6 shadow-lg">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-indigo-400" /> Delta-Neutral Adaptive Vault
          </h2>
          <p className="text-xs text-gray-400 mt-1">
            Live risk engine for {assetSymbol || assetId.toUpperCase()} · staking yield fully hedged · no transaction is signed here
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`text-[11px] px-2 py-1 rounded-full font-mono border ${
            deployment?.deployed
              ? 'text-emerald-400 border-emerald-800/60 bg-emerald-950/30'
              : 'text-amber-400 border-amber-800/60 bg-amber-950/30'
          }`}>
            {deployment?.status || 'LOADING'}
          </span>
          <button
            onClick={() => void load()}
            disabled={loading}
            className="p-2 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white transition cursor-pointer disabled:opacity-50"
            title="Refresh preview"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 rounded-xl bg-red-950/30 border border-red-900/60 text-xs text-red-300">
          <AlertCircle className="w-4 h-4 shrink-0" /> {error}
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 rounded-xl bg-gray-900/70 border border-gray-800 p-4">
        <NumberInput label="NAV (ALGO)" value={navInput} onChange={setNavInput} placeholder={String(preview?.inputs.nav_algo ?? 100000)} />
        <NumberInput label="Raw max prob → q" value={maxProbInput} onChange={setMaxProbInput} placeholder={preview?.inputs.max_prob.toFixed(4) || '0.5600'} />
        <NumberInput label="Calibrated conf. C" value={confidenceInput} onChange={setConfidenceInput} placeholder={preview?.inputs.confidence.toFixed(2) || '0.39'} />
        <NumberInput label="Disagreement D" value={disagreementInput} onChange={setDisagreementInput} placeholder={preview?.inputs.disagreement.toFixed(3) || '0.09'} />
        <NumberInput label="Risk penalty α" value={alphaInput} onChange={setAlphaInput} placeholder={preview?.inputs.contrarian_risk_factor.toFixed(2) || '0.85'} />
        <button
          onClick={applyExample}
          className="sm:col-span-2 lg:col-span-5 text-left text-[11px] text-blue-400 hover:text-blue-300 cursor-pointer"
        >
          Load worked example (C = 0.39, D = 0.09, α = 0.85 → ρ = 0.7225)
        </button>
      </div>

      {risk && (
        <>
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Calculator className="w-4 h-4 text-purple-400" />
              <h3 className="text-sm font-semibold text-white">Protocol Math &amp; Risk Engine</h3>
              <span className="text-[10px] text-gray-500 font-mono">
                {risk.risk_schema_version} · {info?.canonical_schema_version || 'forecast-canonical-v2.1'}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <MathCell symbol="ρ" label="Risk shrink" value={risk.rho.toFixed(4)} equation={`1 − 0.25·D − 0.30·α`} />
              <MathCell symbol="q" label="Conviction" value={risk.q.toFixed(6)} equation={`max_prob × ρ (single haircut)`} accent="text-cyan-400" />
              <MathCell symbol="δ_max" label="Delta tolerance" value={`${risk.delta_max_bps} bps`} equation={`0.05 × ρ · NAV`} accent="text-amber-400" />
              <MathCell symbol="g" label="Directional sleeve" value={pct(risk.gross_sleeve)} equation={risk.directional_halted ? 'halted: α ≥ 0.90 → g = 0' : `min(1, σ_t/σ_r) × q`} accent="text-pink-400" />
              <MathCell symbol="w_s" label="Staking sleeve" value={pct(risk.staking_sleeve)} equation={`0.60 × ρ`} accent="text-green-400" />
              <MathCell symbol="H" label="Short hedge" value={algo(risk.hedge_notional_algo)} equation={`β × w_s × NAV`} accent="text-orange-400" />
              <MathCell symbol="h" label="Hedge ratio" value={risk.hedge_ratio.toFixed(4)} equation={`H / (β·w_s·NAV)`} />
              <MathCell symbol="δ_net" label="Net delta" value={`${risk.delta_net_bps} bps`} equation={risk.net_delta_within_tolerance ? 'within tolerance ✓' : 'outside tolerance ✕'} accent={risk.net_delta_within_tolerance ? 'text-emerald-400' : 'text-red-400'} />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-gray-800 bg-gray-900/70 p-4 space-y-3">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-blue-400" />
                <h3 className="text-sm font-semibold text-white">Allocation</h3>
              </div>
              {[
                { label: 'Staking sleeve', value: risk.staking_sleeve, color: 'bg-green-500' },
                { label: 'Directional (paired L/S)', value: risk.gross_sleeve, color: 'bg-pink-500' },
                { label: 'Hedge notional / NAV', value: risk.hedge_notional_algo / (preview?.inputs.nav_algo || 1), color: 'bg-orange-500' },
              ].map((row) => (
                <div key={row.label}>
                  <div className="flex justify-between text-[11px] text-gray-400">
                    <span>{row.label}</span>
                    <span className="font-mono text-white">{pct(row.value)}</span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-gray-800 mt-1 overflow-hidden">
                    <div className={`h-full ${row.color}`} style={{ width: `${Math.min(100, row.value * 100)}%` }} />
                  </div>
                </div>
              ))}
              <div className="text-[11px] text-gray-500 font-mono pt-1">
                Daily staking accrual ≈ {risk.daily_staking_accrual_algo.toFixed(6)} ALGO · σ_realized {(risk.sigma_realized_daily * 100).toFixed(2)}%/day
              </div>
            </div>

            <div className="rounded-xl border border-gray-800 bg-gray-900/70 p-4 space-y-2">
              <div className="flex items-center gap-2">
                <Activity className="w-4 h-4 text-orange-400" />
                <h3 className="text-sm font-semibold text-white">Simulated Perps / Basis Hedge</h3>
              </div>
              {hedge && (
                <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-[11px]">
                  <span className="text-gray-500">Venue</span><span className="text-white font-mono">{hedge.venue}</span>
                  <span className="text-gray-500">Spot / perp mark</span><span className="text-white font-mono">${hedge.spot_price_usd} / ${hedge.perp_mark_usd}</span>
                  <span className="text-gray-500">Basis</span><span className="text-white font-mono">{hedge.basis_bps} bps</span>
                  <span className="text-gray-500">Funding (8h)</span><span className="text-white font-mono">{(hedge.funding_rate_8h * 100).toFixed(4)}%</span>
                  <span className="text-gray-500">Daily funding</span><span className="text-white font-mono">{hedge.daily_funding_algo.toFixed(6)} ALGO</span>
                  <span className="text-gray-500">Price source</span><span className="text-white font-mono">{hedge.price_source}</span>
                </div>
              )}
              <p className="text-[10px] text-gray-500">{hedge?.note}</p>
            </div>
          </div>

          <div className="rounded-xl border border-gray-800 bg-gray-950/60 p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs">
              <TrendingUp className="w-4 h-4 text-emerald-400" />
              <span className="text-gray-400">Rebalance:</span>
              <span className={preview?.rebalance.required ? 'text-amber-400 font-semibold' : 'text-emerald-400 font-semibold'}>
                {preview?.rebalance.required ? 'REQUIRED' : 'NOT REQUIRED'}
              </span>
              <span className="text-gray-500 font-mono">{preview?.rebalance.reasons.join(', ') || 'none'}</span>
              {preview?.rebalance.risk_reducing_only && (
                <span className="text-[10px] text-amber-300 border border-amber-800/50 rounded px-1.5 py-0.5">
                  risk-reducing only (halt active)
                </span>
              )}
            </div>
            <div className="text-[10px] text-gray-500 font-mono truncate max-w-full sm:max-w-md" title={preview?.canonical_sha256}>
              Canonical v2.1 SHA-256: {preview?.canonical_sha256}
            </div>
          </div>

          {state && (
            <div className="text-[11px] text-gray-500 font-mono">
              NAV/share: {state.nav_per_share.toFixed(6)} · total shares: {state.total_shares.toFixed(2)} · {state.note}
              {deployment?.explorer_url && (
                <a href={deployment.explorer_url} target="_blank" rel="noreferrer" className="ml-2 text-blue-400 inline-flex items-center gap-0.5">
                  App #{deployment.app_id} <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </div>
          )}

          {snapshots.length > 0 && (
            <div className="border-t border-gray-800 pt-3">
              <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-2">Committed risk snapshots</div>
              <div className="space-y-1">
                {snapshots.map((snapshot) => (
                  <div key={snapshot.forecast_id} className="flex flex-wrap gap-3 text-[10px] font-mono text-gray-500">
                    <span className="text-blue-400">{new Date(snapshot.submitted_at).toLocaleString()}</span>
                    <span>ρ={snapshot.risk.rho}</span>
                    <span>q={snapshot.risk.q}</span>
                    <span>δ_max={snapshot.risk.delta_max_bps}bps</span>
                    <span className="truncate">{snapshot.canonical_sha256.slice(0, 16)}…</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  )
}
