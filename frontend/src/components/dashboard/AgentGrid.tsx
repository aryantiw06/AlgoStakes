import { LineChart, Globe, Shield, AlertOctagon } from 'lucide-react'
import { AgentAnalysis } from '../../types/forecast'

interface AgentGridProps {
  analyses: AgentAnalysis[]
}

const AGENT_CONFIGS: Record<
  string,
  { label: string; icon: any; color: string; desc: string }
> = {
  TECHNICAL_ANALYST: {
    label: 'Technical Analyst',
    icon: LineChart,
    color: 'text-blue-400',
    desc: 'EMA crosses, RSI momentum, and Bollinger bands',
  },
  MACRO_SENTIMENT_ANALYST: {
    label: 'Macro Sentiment',
    icon: Globe,
    color: 'text-indigo-400',
    desc: 'Volume regime and crypto liquidity flow',
  },
  QUANT_RISK_ANALYST: {
    label: 'Quant Risk',
    icon: Shield,
    color: 'text-emerald-400',
    desc: 'ATR volatility, drawdown, and stop buffer',
  },
  ADVERSARIAL_CONTRARIAN: {
    label: "Devil's Advocate",
    icon: AlertOctagon,
    color: 'text-amber-400',
    desc: 'Counter-thesis and false breakout detection',
  },
}

export function AgentGrid({ analyses }: AgentGridProps) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-bold text-white tracking-tight">Specialist AI Agents</h3>
          <p className="text-xs text-gray-400">
            Four independent perspectives powered by Google GenAI with structured evidence schemas
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {analyses.map((agent) => {
          const cfg = AGENT_CONFIGS[agent.agent_role] || {
            label: agent.agent_role,
            icon: LineChart,
            color: 'text-gray-400',
            desc: '',
          }
          const Icon = cfg.icon
          const isBull = agent.stance > 0.1
          const isBear = agent.stance < -0.1

          return (
            <div
              key={agent.agent_role}
              className="bg-[#111827] border border-gray-800 rounded-2xl p-5 shadow-lg flex flex-col justify-between space-y-4"
            >
              <div>
                {/* Header */}
                <div className="flex items-center justify-between pb-3 border-b border-gray-800">
                  <div className="flex items-center space-x-3">
                    <div className="w-8 h-8 rounded-lg bg-gray-900 border border-gray-800 flex items-center justify-center">
                      <Icon className={`w-4 h-4 ${cfg.color}`} />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-white">{cfg.label}</h4>
                      <p className="text-[11px] text-gray-400">{cfg.desc}</p>
                    </div>
                  </div>

                  {/* Stance Indicator */}
                  <div className="text-right">
                    <span
                      className={`text-xs font-mono font-bold px-2 py-0.5 rounded-md ${
                        isBull
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                          : isBear
                          ? 'bg-red-500/10 text-red-400 border border-red-500/20'
                          : 'bg-gray-800 text-gray-400 border border-gray-700'
                      }`}
                    >
                      {agent.stance > 0 ? '+' : ''}
                      {agent.stance.toFixed(2)} STANCE
                    </span>
                    <div className="text-[10px] text-gray-500 mt-1">
                      {(agent.confidence * 100).toFixed(0)}% Conviction
                    </div>
                  </div>
                </div>

                {/* Thesis */}
                <p className="text-xs text-gray-300 mt-3 leading-relaxed font-sans">
                  {agent.thesis}
                </p>

                {/* Structured Evidence Items */}
                {agent.key_evidence && agent.key_evidence.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    {agent.key_evidence.map((ev, idx) => (
                      <div
                        key={idx}
                        className="text-[11px] bg-gray-900/90 border border-gray-800/80 px-2.5 py-1.5 rounded-lg flex items-center justify-between"
                      >
                        <span className="font-mono text-gray-400">{ev.source}:</span>
                        <span className="font-semibold text-white ml-1">{ev.value}</span>
                        <span className="text-gray-400 ml-2 text-right truncate">
                          ({ev.interpretation})
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Version & Prompt Metadata Footer */}
              <div className="pt-2 border-t border-gray-800/60 flex items-center justify-between text-[10px] text-gray-500 font-mono">
                <span>Prompt: {agent.prompt_version}</span>
                <span>
                  P: {(agent.probabilities.bullish * 100).toFixed(0)}% B /{' '}
                  {(agent.probabilities.neutral * 100).toFixed(0)}% N /{' '}
                  {(agent.probabilities.bearish * 100).toFixed(0)}% B
                </span>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
