import {
  LayoutDashboard,
  TrendingUp,
  Sparkles,
  Calculator,
  Coins,
  ShieldCheck,
  type LucideIcon,
} from 'lucide-react'

export type SectionId = 'overview' | 'markets' | 'forecast' | 'vault' | 'staking' | 'audit'

const NAV: { id: SectionId; label: string; icon: LucideIcon }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'markets', label: 'Markets', icon: TrendingUp },
  { id: 'forecast', label: 'Forecast', icon: Sparkles },
  { id: 'vault', label: 'Vault', icon: Calculator },
  { id: 'staking', label: 'Staking', icon: Coins },
  { id: 'audit', label: 'Audit', icon: ShieldCheck },
]

interface SidebarProps {
  active: SectionId
  onNavigate: (id: SectionId) => void
}

function NavItem({
  item,
  active,
  onNavigate,
  compact = false,
}: {
  item: (typeof NAV)[number]
  active: boolean
  onNavigate: (id: SectionId) => void
  compact?: boolean
}) {
  const Icon = item.icon
  return (
    <button
      type="button"
      onClick={() => onNavigate(item.id)}
      aria-current={active ? 'page' : undefined}
      title={item.label}
      className={`group relative flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[13px] font-medium transition-colors duration-150 ${
        compact ? 'justify-center px-0' : ''
      } ${active ? 'bg-brand-raised text-brand-chalk' : 'text-brand-muted hover:bg-brand-raised/60 hover:text-brand-chalk'}`}
    >
      <Icon className={`h-[18px] w-[18px] shrink-0 ${active ? 'text-brand-annotation' : ''}`} strokeWidth={1.8} />
      {!compact && <span>{item.label}</span>}
    </button>
  )
}

export function Sidebar({ active, onNavigate }: SidebarProps) {
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[216px] flex-col border-r border-brand-line bg-[#090E17] lg:flex">
        <div className="flex h-16 items-center gap-3 border-b border-brand-line px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-accent text-brand-canvas">
            <TrendingUp className="h-[18px] w-[18px]" strokeWidth={2.2} />
          </div>
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold tracking-tight text-brand-chalk">AlgoStakes</div>
            <div className="num text-[11px] text-brand-muted">INTELLIGENCE / V2</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-5" aria-label="Primary">
          <div className="data-label mb-3 px-3">Workspace</div>
          {NAV.map((item) => (
            <NavItem key={item.id} item={item} active={active === item.id} onNavigate={onNavigate} />
          ))}
        </nav>

        <div className="border-t border-brand-line px-5 py-4">
          <div className="flex items-center gap-2 text-[11px] text-brand-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-brand-positive" aria-hidden="true" />
            <span className="num">ALGORAND TESTNET</span>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-brand-muted">
            On-chain forecast commitments.
          </p>
        </div>
      </aside>

      <nav
        className="fixed inset-x-0 bottom-0 z-40 flex items-center justify-around border-t border-brand-line bg-[#090E17]/95 px-1 py-1.5 backdrop-blur lg:hidden"
        aria-label="Primary mobile"
      >
        {NAV.map((item) => (
          <NavItem key={item.id} item={item} active={active === item.id} onNavigate={onNavigate} compact />
        ))}
      </nav>
    </>
  )
}
