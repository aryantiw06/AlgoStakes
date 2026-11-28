import React, { useState } from 'react'
import { Wallet, LogOut, ExternalLink, ChevronDown, RefreshCw, AlertCircle } from 'lucide-react'
import { useWallet } from '../../context/WalletContext'

export const PeraWalletButton: React.FC = () => {
  const { walletAddress, isConnected, isConnecting, algoBalance, connectWallet, disconnectWallet, refreshBalance, error } = useWallet()
  const [dropdownOpen, setDropdownOpen] = useState(false)

  const truncateAddress = (addr: string) => `${addr.slice(0, 6)}...${addr.slice(-4)}`

  if (!isConnected) {
    return (
      <div className="flex flex-col items-end gap-1">
        <button
          type="button"
          onClick={() => connectWallet()}
          disabled={isConnecting}
          className="btn-quiet !border-brand-annotation/30 !bg-brand-annotation/10 !text-brand-annotation hover:!bg-brand-annotation/15"
        >
          <Wallet className="h-3.5 w-3.5" />
          {isConnecting ? 'Connecting…' : 'Connect Pera Wallet'}
        </button>
        {error && <span className="max-w-[220px] text-right text-[11px] text-brand-negative">{error}</span>}
      </div>
    )
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setDropdownOpen((open) => !open)}
        aria-expanded={dropdownOpen}
        className="inline-flex items-center gap-2.5 rounded-lg border border-brand-line bg-brand-raised px-3 py-1.5 text-[11px] transition-colors duration-150 hover:border-brand-lineStrong"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-brand-positive" aria-hidden="true" />
        <span className="num font-semibold text-brand-chalk">
          {algoBalance !== null ? `${algoBalance.toFixed(2)} ALGO` : '…'}
        </span>
        <span className="num border-l border-brand-line pl-2 text-brand-muted">{truncateAddress(walletAddress!)}</span>
        <ChevronDown className="h-3.5 w-3.5 text-brand-muted" />
      </button>

      {dropdownOpen && (
        <div className="absolute right-0 top-full z-50 mt-2 w-64 space-y-2 rounded-panel border border-brand-line bg-[#0B121D] p-3 text-xs shadow-lift">
          <div className="rounded-lg border border-brand-line bg-brand-raised p-2">
            <div className="data-label">Connected wallet</div>
            <div className="num mt-1 break-all text-[11px] text-brand-chalk/80 select-all">{walletAddress}</div>
            <div className="mt-2 flex items-center justify-between border-t border-brand-line pt-2 text-brand-muted">
              <span>TestNet balance</span>
              <span className="num font-bold text-brand-annotation">
                {algoBalance !== null ? `${algoBalance.toFixed(4)} ALGO` : 'Fetching…'}
              </span>
            </div>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-brand-negative/25 bg-brand-negative/10 p-2 text-[11px] text-brand-negative">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex items-center justify-between px-1 pt-1">
            <button type="button" onClick={() => refreshBalance()} className="flex items-center gap-1 text-brand-muted transition-colors hover:text-brand-chalk">
              <RefreshCw className="h-3 w-3" />
              Refresh
            </button>
            <a href={`https://testnet.explorer.perawallet.app/address/${walletAddress}`} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-brand-accent hover:text-blue-300">
              Pera Explorer
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>

          <button
            type="button"
            onClick={() => {
              setDropdownOpen(false)
              disconnectWallet()
            }}
            className="mt-1 flex w-full items-center justify-center gap-1.5 rounded-lg border border-brand-negative/25 bg-brand-negative/10 py-1.5 font-medium text-brand-negative transition-colors hover:bg-brand-negative/15"
          >
            <LogOut className="h-3.5 w-3.5" />
            Disconnect wallet
          </button>
        </div>
      )}
    </div>
  )
}
