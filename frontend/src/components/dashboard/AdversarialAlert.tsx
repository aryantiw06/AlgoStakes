import { AlertTriangle, ShieldAlert } from 'lucide-react'
import { AgentAnalysis } from '../../types/forecast'

interface AdversarialAlertProps {
  contrarianAgent?: AgentAnalysis
  riskFactor: number
}

export function AdversarialAlert({ contrarianAgent, riskFactor }: AdversarialAlertProps) {
  if (!contrarianAgent) return null

  return (
    <section className="panel border-brand-annotation/25">
      <div className="panel-head border-brand-annotation/15">
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-brand-annotation/25 bg-brand-annotation/10 text-brand-annotation">
            <ShieldAlert className="h-[18px] w-[18px]" strokeWidth={1.8} />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-brand-chalk">Adversarial review</h2>
            <p className="mt-1 text-xs text-brand-muted">Independent red-team critique of the consensus</p>
          </div>
        </div>
        <div className="text-right">
          <div className="data-label">Risk penalty</div>
          <div className="num mt-1 text-xl font-semibold text-brand-annotation">{(riskFactor * 100).toFixed(0)}%</div>
        </div>
      </div>

      <div className="space-y-4 p-5">
        <div className="flex items-center justify-between gap-4 text-[11px]">
          <span className="text-brand-muted">Contrarian stance</span>
          <span className="num font-semibold text-brand-annotation">
            {contrarianAgent.stance > 0 ? '+' : ''}{contrarianAgent.stance.toFixed(2)}
          </span>
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-brand-canvas">
          <div className="h-full rounded-full bg-brand-annotation" style={{ width: `${Math.min(1, riskFactor) * 100}%` }} />
        </div>

        <blockquote className="rounded-lg border border-brand-line bg-brand-canvas p-4 text-[13px] leading-relaxed text-brand-chalk/85">
          {contrarianAgent.thesis}
        </blockquote>

        {contrarianAgent.identified_risks && contrarianAgent.identified_risks.length > 0 && (
          <div className="grid gap-2 sm:grid-cols-2">
            {contrarianAgent.identified_risks.map((risk, index) => (
              <div key={index} className="flex items-start gap-2 rounded-lg border border-brand-line bg-brand-raised/50 px-3 py-2.5 text-xs text-brand-chalk/80">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-annotation" />
                <span>{risk}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
