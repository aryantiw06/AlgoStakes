import { LineChart, Globe, Shield, AlertOctagon, type LucideIcon } from 'lucide-react'
import { AgentAnalysis } from '../../types/forecast'

interface AgentGridProps {
  analyses: AgentAnalysis[]
}

const AGENT_CONFIGS: Record<string, { label: string; icon: LucideIcon; desc: string }> = {
  TECHNICAL_ANALYST: {
    label: 'Technical Analyst',
    icon: LineChart,
    desc: 'EMA crosses, RSI momentum, Bollinger bands',
  },
  MACRO_SENTIMENT_ANALYST: {
    label: 'Macro Sentiment',
    icon: Globe,
    desc: 'Volume regime and crypto liquidity flow',
  },
  QUANT_RISK_ANALYST: {
    label: 'Quant Risk',
    icon: Shield,
    desc: 'ATR volatility, drawdown, stop buffer',
  },
  ADVERSARIAL_CONTRARIAN: {
    label: "Devil's Advocate",
    icon: AlertOctagon,
    desc: 'Counter-thesis and false breakout detection',
  },
}

export function AgentGrid({ analyses }: AgentGridProps) {
  if (analyses.length === 0) {
    return (
      <section className="panel p-5 text-xs text-brand-muted">
        No specialist analyses are attached to this forecast.
      </section>
    )
  }

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2 className="text-sm font-semibold text-brand-chalk">Specialist analyses</h2>
          <p className="mt-1 text-[11px] text-brand-muted">
            Four independent perspectives with structured evidence · Google GenAI
          </p>
        </div>
        <span className="chip border-brand-line bg-brand-canvas text-brand-muted">{analyses.length} AGENTS</span>
      </div>

      <div className="divide-y divide-brand-line/70 px-5 py-5">
        {analyses.map((agent) => {
          const cfg = AGENT_CONFIGS[agent.agent_role] ?? {
            label: agent.agent_role,
            icon: LineChart,
            desc: '',
          }
          const Icon = cfg.icon
          const isBull = agent.stance > 0.1
          const isBear = agent.stance < -0.1
          const stanceClass = isBull
            ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive'
            : isBear
              ? 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative'
              : 'border-brand-lineStrong bg-brand-raised text-brand-chalk'

          return (
            <article key={agent.agent_role} className="py-4 first:pt-0 last:pb-0">
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-2.5">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-brand-line bg-brand-raised text-brand-accent">
                    <Icon className="h-4 w-4" strokeWidth={1.8} />
                  </div>
                  <div className="min-w-0">
                    <h3 className="truncate text-[13px] font-semibold text-brand-chalk">{cfg.label}</h3>
                    <p className="mt-0.5 text-[11px] leading-snug text-brand-muted">{cfg.desc}</p>
                  </div>
                </div>
                <span className={`chip shrink-0 ${stanceClass}`}>
                  <span className="num">{agent.stance > 0 ? '+' : ''}{agent.stance.toFixed(2)}</span>
                </span>
              </div>

              <p className="mt-3 text-[12px] leading-relaxed text-brand-chalk/80">{agent.thesis}</p>

              {agent.key_evidence && agent.key_evidence.length > 0 && (
                <dl className="mt-3 space-y-1.5">
                  {agent.key_evidence.map((evidence, index) => (
                    <div key={index} className="flex flex-wrap items-baseline gap-x-2 rounded-md border border-brand-line/70 bg-brand-raised/40 px-2.5 py-1.5 text-[11px]">
                      <dt className="num text-brand-accent">{evidence.source}</dt>
                      <dd className="num font-semibold text-brand-chalk">{evidence.value}</dd>
                      <dd className="text-brand-muted">{evidence.interpretation}</dd>
                    </div>
                  ))}
                </dl>
              )}

              <div className="num mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-brand-line/70 pt-2.5 text-[11px] text-brand-muted">
                <span>PROMPT {agent.prompt_version}</span>
                <span>
                  {(agent.probabilities.bullish * 100).toFixed(0)}% B · {(agent.probabilities.neutral * 100).toFixed(0)}% N · {(agent.probabilities.bearish * 100).toFixed(0)}% S · {(agent.confidence * 100).toFixed(0)}% CONV
                </span>
              </div>
            </article>
          )
        })}
      </div>
    </section>
  )
}
