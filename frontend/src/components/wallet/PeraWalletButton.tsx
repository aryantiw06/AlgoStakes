import React, { useState } from 'react'
import { Wallet, LogOut, ExternalLink, ChevronDown, RefreshCw } from 'lucide-react'
import { useWallet } from '../../context/WalletContext'

export const PeraWalletButton: React.FC = () => {
  const { walletAddress, isConnected, isConnecting, algoBalance, connectWallet, disconnectWallet, refreshBalance } = useWallet()
  const [dropdownOpen, setDropdownOpen] = useState(false)

  const truncateAddress = (addr: string) => {
    return `${addr.slice(0, 6)}...${addr.slice(-4)}`
  }

  if (!isConnected) {
    return (
      <button
        onClick={() => connectWallet()}
        disabled={isConnecting}
        className="inline-flex items-center space-x-2 px-3.5 py-2 rounded-xl bg-gradient-to-r from-yellow-500/20 to-amber-500/20 hover:from-yellow-500/30 hover:to-amber-500/30 text-amber-300 border border-amber-500/40 text-xs font-semibold transition cursor-pointer shadow-sm active:scale-95"
      >
        <Wallet className="w-4 h-4 text-amber-400" />
        <span>{isConnecting ? 'Connecting Pera...' : 'Connect Pera Wallet'}</span>
      </button>
    )
  }

  return (
    <div className="relative">
      <button
        onClick={() => setDropdownOpen(!dropdownOpen)}
        className="inline-flex items-center space-x-2.5 px-3 py-1.5 rounded-xl bg-gray-900 border border-gray-700 hover:border-gray-600 text-xs font-mono text-gray-200 transition cursor-pointer shadow-sm"
      >
        <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
        <span className="font-semibold text-white">
          {algoBalance !== null ? `${algoBalance.toFixed(2)} ALGO` : '...'}
        </span>
        <span className="text-gray-400 border-l border-gray-700 pl-2">
          {truncateAddress(walletAddress!)}
        </span>
        <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
      </button>

      {dropdownOpen && (
        <div className="absolute right-0 mt-2 w-64 bg-[#111827] border border-gray-800 rounded-xl shadow-2xl p-3 z-50 space-y-2 text-xs">
          <div className="p-2 bg-gray-900/90 rounded-lg border border-gray-800">
            <div className="text-[10px] uppercase tracking-wider text-gray-500 font-semibold">Connected Wallet</div>
            <div className="font-mono text-gray-300 text-[11px] break-all select-all mt-0.5">
              {walletAddress}
            </div>
            <div className="flex items-center justify-between mt-2 pt-2 border-t border-gray-800 text-gray-400">
              <span>TestNet Balance:</span>
              <span className="font-bold text-amber-400 font-mono">
                {algoBalance !== null ? `${algoBalance.toFixed(4)} ALGO` : 'Fetching...'}
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between px-1 pt-1">
            <button
              onClick={() => refreshBalance()}
              className="flex items-center space-x-1 text-gray-400 hover:text-white transition cursor-pointer"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Refresh</span>
            </button>
            <a
              href={`https://testnet.explorer.perawallet.app/address/${walletAddress}`}
              target="_blank"
              rel="noreferrer"
              className="flex items-center space-x-1 text-blue-400 hover:text-blue-300 transition"
            >
              <span>Pera Explorer</span>
              <ExternalLink className="w-3 h-3 ml-0.5" />
            </a>
          </div>

          <button
            onClick={() => {
              setDropdownOpen(false)
              disconnectWallet()
            }}
            className="w-full flex items-center justify-center space-x-1.5 py-1.5 rounded-lg bg-red-950/40 hover:bg-red-900/50 text-red-300 border border-red-900/50 transition cursor-pointer font-medium mt-1"
          >
            <LogOut className="w-3.5 h-3.5 text-red-400" />
            <span>Disconnect Wallet</span>
          </button>
        </div>
      )}
    </div>
  )
}
