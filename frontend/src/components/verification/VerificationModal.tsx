import { useState, useEffect } from 'react'
import { ShieldCheck, X, CheckCircle, AlertCircle, ExternalLink, Copy, Check } from 'lucide-react'
import { forecastApi } from '../../api/endpoints'
import { VerificationResult } from '../../types/forecast'

interface VerificationModalProps {
  forecastId: string
  onClose: () => void
}

export function VerificationModal({ forecastId, onClose }: VerificationModalProps) {
  const [data, setData] = useState<VerificationResult | null>(null)
  const [loading, setLoading] = useState(true)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    forecastApi
      .verifyForecast(forecastId)
      .then((res) => {
        setData(res)
        setLoading(false)
      })
      .catch((err) => {
        console.error('Verification query failed:', err)
        setError(err?.message || 'Verification query failed')
        setLoading(false)
      })
  }, [forecastId])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  const copyHash = (hash: string) => {
    navigator.clipboard.writeText(hash)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="verification-title"
        className="relative max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-panel border border-brand-line bg-brand-panel shadow-lift"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close verification"
          className="absolute right-4 top-4 rounded-lg border border-brand-line bg-brand-canvas p-1.5 text-brand-muted transition-colors hover:text-brand-chalk"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="panel-head pr-14">
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-brand-accent/25 bg-brand-accent/10 text-brand-accent">
              <ShieldCheck className="h-[18px] w-[18px]" />
            </div>
            <div>
              <h2 id="verification-title" className="text-sm font-semibold text-brand-chalk">Algorand on-chain cryptographic proof</h2>
              <p className="mt-1 text-[11px] text-brand-muted">RFC 8785 canonical JSON · SHA-256 note commitment</p>
            </div>
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center gap-2 px-5 py-14 text-center">
            <ShieldCheck className="h-5 w-5 animate-pulse text-brand-accent" />
            <p className="text-xs text-brand-muted">Querying Algorand Testnet node &amp; indexer…</p>
          </div>
        ) : error || !data ? (
          <div className="m-5 flex items-start gap-2 rounded-lg border border-brand-negative/25 bg-brand-negative/10 px-3 py-2.5 text-xs text-brand-negative">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error || 'Verification result unavailable.'}</span>
          </div>
        ) : (
          <div className="space-y-5 px-5 py-5">
            <div className="space-y-3 rounded-panel border border-brand-line bg-brand-canvas p-4">
              <div className="flex items-center justify-between gap-3">
                <h3 className="text-[13px] font-semibold text-brand-chalk">Automated verification checks</h3>
                <span className={`num chip ${data.verified ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive' : 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative'}`}>
                  {data.verified ? 'VERIFIED' : 'NOT VERIFIED'}
                </span>
              </div>
              {[
                {
                  label: '1. Local RFC 8785 canonical hash check:',
                  passed: data.checks?.local_canonical_hash_match === true,
                  passText: 'MATCH (SHA-256 Verified)',
                  failText: 'MISMATCH',
                },
                {
                  label: '2. Timestamp precedes forecast horizon:',
                  passed: data.checks?.timestamp_precedes_target === true,
                  passText: 'VALID (No Lookahead Bias)',
                  failText: 'INVALID',
                },
                {
                  label: '3. Algorand Testnet transaction note:',
                  passed: data.checks?.onchain_note_hash_match === true,
                  passText: 'CONFIRMED ON-CHAIN',
                  failText: data.verification_status === 'PENDING_CONFIG'
                    ? 'NOT ANCHORED (sponsor not configured)'
                    : data.verification_status === 'FAILED'
                      ? 'ANCHOR FAILED'
                      : 'NOT CONFIRMED',
                },
              ].map((check) => (
                <div key={check.label} className="flex flex-wrap items-center justify-between gap-2 border-t border-brand-line/70 pt-2.5 text-[11px]">
                  <span className="text-brand-chalk/80">{check.label}</span>
                  <span className={`num flex items-center gap-1.5 font-semibold ${check.passed ? 'text-brand-positive' : 'text-brand-annotation'}`}>
                    {check.passed ? <CheckCircle className="h-3.5 w-3.5" /> : <AlertCircle className="h-3.5 w-3.5" />}
                    {check.passed ? check.passText : check.failText}
                  </span>
                </div>
              ))}
              {data.error_details && (
                <p className="text-[11px] leading-relaxed text-brand-negative">{data.error_details}</p>
              )}
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between gap-3">
                <span className="data-label">Deterministic state commitment hash (SHA-256)</span>
                <button
                  type="button"
                  onClick={() => copyHash(data.canonical_sha256)}
                  className="inline-flex items-center gap-1 text-[11px] text-brand-accent hover:text-blue-300"
                >
                  {copied ? <Check className="h-3 w-3 text-brand-positive" /> : <Copy className="h-3 w-3" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </div>
              <div className="num break-all rounded-lg border border-brand-line bg-brand-canvas p-3 text-[11px] text-blue-300 select-all">
                {data.canonical_sha256}
              </div>
            </div>

            {data.onchain_record && (
              <div className="space-y-2 rounded-panel border border-brand-accent/20 bg-brand-accent/[0.06] p-4">
                <div className="data-label">Algorand Testnet transaction details</div>
                <div className="num text-[11px] text-brand-chalk/85">TX ID: {data.onchain_record.tx_id}</div>
                <div className="num text-[11px] text-brand-chalk/85">Block round: {data.onchain_record.confirmed_round}</div>
                <div className="num text-[11px] text-brand-chalk/85">Standard fee: 0.001 ALGO (1,000 microAlgos)</div>
                <a
                  href={data.onchain_record.explorer_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 pt-1 text-[11px] text-brand-accent hover:text-blue-300"
                >
                  View on Pera Testnet Explorer
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            )}

            <div>
              <div className="data-label mb-1.5">Canonical JSON state payload (pre-image of hash)</div>
              <pre className="num overflow-x-auto rounded-lg border border-brand-line bg-brand-canvas p-3 text-[11px] leading-relaxed text-brand-chalk/80">
                {JSON.stringify(JSON.parse(data.canonical_payload), null, 2)}
              </pre>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
