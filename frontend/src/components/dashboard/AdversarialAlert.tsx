import { AlertTriangle, ShieldAlert } from 'lucide-react'
import { AgentAnalysis } from '../../types/forecast'

interface AdversarialAlertProps {
  contrarianAgent?: AgentAnalysis
  riskFactor: number
}

export function AdversarialAlert({ contrarianAgent, riskFactor }: AdversarialAlertProps) {
  if (!contrarianAgent) return null

  return (
    <div className="bg-gradient-to-r from-amber-950/30 via-red-950/20 to-gray-900 border border-amber-900/50 rounded-2xl p-6 shadow-xl space-y-4">
      <div className="flex items-center justify-between pb-3 border-b border-amber-900/40">
        <div className="flex items-center space-x-3">
          <div className="w-9 h-9 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
              Adversarial Devil's Advocate
              <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20 text-xs font-mono font-normal">
                Risk Penalty: {(riskFactor * 100).toFixed(0)}%
              </span>
            </h4>
            <p className="text-xs text-gray-400">Independent red-team critique designed to expose traps</p>
          </div>
        </div>

        <div className="text-right">
          <span className="text-xs text-gray-400">Contrarian Stance</span>
          <div className="text-sm font-mono font-bold text-amber-400">
            {contrarianAgent.stance > 0 ? '+' : ''}
            {contrarianAgent.stance.toFixed(2)}
          </div>
        </div>
      </div>

      {/* Thesis */}
      <p className="text-sm text-amber-200/90 leading-relaxed font-sans">
        "{contrarianAgent.thesis}"
      </p>

      {/* Identified Risks & Counter Evidence */}
      {contrarianAgent.identified_risks && contrarianAgent.identified_risks.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
          {contrarianAgent.identified_risks.map((risk, idx) => (
            <div
              key={idx}
              className="flex items-start space-x-2 text-xs text-gray-300 bg-black/40 px-3 py-2 rounded-lg border border-amber-900/30"
            >
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400 mt-0.5 shrink-0" />
              <span>{risk}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
