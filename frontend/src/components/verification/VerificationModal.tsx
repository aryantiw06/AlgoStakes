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

  useEffect(() => {
    forecastApi
      .verifyForecast(forecastId)
      .then((res) => {
        setData(res)
        setLoading(false)
      })
      .catch((err) => {
        console.error('Verification query failed:', err)
        setLoading(false)
      })
  }, [forecastId])

  const copyHash = (hash: string) => {
    navigator.clipboard.writeText(hash)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="bg-[#111827] border border-gray-800 rounded-2xl max-w-2xl w-full p-6 shadow-2xl relative max-h-[90vh] overflow-y-auto">
        <button
          onClick={onClose}
          className="absolute right-4 top-4 text-gray-400 hover:text-white p-1 rounded-lg bg-gray-900 border border-gray-800"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center space-x-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-purple-500/10 border border-purple-500/20 text-purple-400 flex items-center justify-center">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-xl font-bold text-white">Algorand On-Chain Cryptographic Proof</h3>
            <p className="text-xs text-gray-400">RFC 8785 Canonical JSON & SHA-256 Note Commitment</p>
          </div>
        </div>

        {loading ? (
          <div className="py-12 text-center text-sm text-gray-400">
            Querying Algorand Testnet node & indexer...
          </div>
        ) : data ? (
          <div className="space-y-6">
            {/* Integrity Checks Status — driven by backend check results */}
            <div className="bg-gray-900/90 border border-gray-800 rounded-xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-2">
                  Automated Verification Checks
                </div>
                <span className={`text-xs font-semibold font-mono ${data.verified ? 'text-emerald-400' : 'text-red-400'}`}>
                  {data.verified ? 'VERIFIED' : 'NOT VERIFIED'}
                </span>
              </div>
              {[
                {
                  label: '1. Local RFC 8785 Canonical Hash Check:',
                  passed: data.checks?.local_canonical_hash_match === true,
                  passText: 'MATCH (SHA-256 Verified)',
                  failText: 'MISMATCH',
                },
                {
                  label: '2. Timestamp Precedes Forecast Horizon:',
                  passed: data.checks?.timestamp_precedes_target === true,
                  passText: 'VALID (No Lookahead Bias)',
                  failText: 'INVALID',
                },
                {
                  label: '3. Algorand Testnet Transaction Note:',
                  passed: data.checks?.onchain_note_hash_match === true,
                  passText: 'CONFIRMED ON-CHAIN',
                  failText: data.verification_status === 'PENDING_CONFIG'
                    ? 'NOT ANCHORED (sponsor not configured)'
                    : data.verification_status === 'FAILED'
                      ? 'ANCHOR FAILED'
                      : 'NOT CONFIRMED',
                },
              ].map((check) => (
                <div key={check.label} className="flex items-center justify-between text-xs">
                  <span className="text-gray-300">{check.label}</span>
                  <span className={`${check.passed ? 'text-emerald-400' : 'text-amber-400'} font-semibold flex items-center gap-1 font-mono`}>
                    {check.passed ? <CheckCircle className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                    {check.passed ? check.passText : check.failText}
                  </span>
                </div>
              ))}
              {data.error_details && (
                <p className="text-[11px] text-red-300 break-words">{data.error_details}</p>
              )}
            </div>

            {/* SHA-256 Hash Display */}
            <div>
              <div className="flex items-center justify-between text-xs text-gray-400 mb-1.5">
                <span>Deterministic State Commitment Hash (SHA-256)</span>
                <button
                  onClick={() => copyHash(data.canonical_sha256)}
                  className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 font-mono"
                >
                  {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </div>
              <div className="p-3 bg-black/60 border border-gray-800 rounded-xl font-mono text-xs text-purple-300 break-all select-all">
                {data.canonical_sha256}
              </div>
            </div>

            {/* On-Chain Record Info if Available */}
            {data.onchain_record && (
              <div className="bg-purple-950/20 border border-purple-900/40 rounded-xl p-4 space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-purple-400">
                  Algorand Testnet Transaction Details
                </div>
                <div className="text-xs text-gray-300 font-mono">
                  TX ID: {data.onchain_record.tx_id}
                </div>
                <div className="text-xs text-gray-300 font-mono">
                  Block Round: {data.onchain_record.confirmed_round}
                </div>
                <div className="text-xs text-gray-300 font-mono">
                  Standard Fee: 0.001 ALGO (1,000 microAlgos)
                </div>
                <a
                  href={data.onchain_record.explorer_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center space-x-1 text-xs text-blue-400 hover:text-blue-300 pt-1"
                >
                  <span>View on Pera Testnet Explorer</span>
                  <ExternalLink className="w-3.5 h-3.5" />
                </a>
              </div>
            )}

            {/* Canonical JSON Payload */}
            <div>
              <div className="text-xs text-gray-400 mb-1.5">
                Canonical JSON State Payload (Pre-Image of Hash)
              </div>
              <pre className="p-3 bg-black/80 border border-gray-800 rounded-xl font-mono text-[11px] text-gray-300 overflow-x-auto">
                {JSON.stringify(JSON.parse(data.canonical_payload), null, 2)}
              </pre>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}
