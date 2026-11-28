import { useState, useEffect, useRef } from 'react'
import {
  TrendingUp,
  Cpu,
  ShieldCheck,
  AlertTriangle,
  RefreshCw,
  Layers,
  ChevronDown,
  Sparkles,
  AlertCircle
} from 'lucide-react'
import { marketApi, forecastApi } from './api/endpoints'
import { Asset, MarketDataSeries } from './types/market'
import { Forecast, JobStatus } from './types/forecast'
import { PriceChart } from './components/dashboard/PriceChart'
import { ConsensusCard } from './components/dashboard/ConsensusCard'
import { AdversarialAlert } from './components/dashboard/AdversarialAlert'
import { AgentGrid } from './components/dashboard/AgentGrid'
import { ForecastHistory } from './components/dashboard/ForecastHistory'
import { VerificationModal } from './components/verification/VerificationModal'
import { PeraWalletButton } from './components/wallet/PeraWalletButton'
import { StakingPanel } from './components/staking/StakingPanel'
import { VaultPanel } from './components/vault/VaultPanel'

export default function App() {
  const [assets, setAssets] = useState<Asset[]>([])
  const [selectedAssetId, setSelectedAssetId] = useState<string>('bitcoin')
  const [marketData, setMarketData] = useState<MarketDataSeries | null>(null)
  const [loadingMarket, setLoadingMarket] = useState<boolean>(true)
  const [marketError, setMarketError] = useState<string | null>(null)

  // Forecast state
  const [currentForecast, setCurrentForecast] = useState<Forecast | null>(null)
  const [activeJob, setActiveJob] = useState<JobStatus | null>(null)
  const [generating, setGenerating] = useState<boolean>(false)
  const [pipelineError, setPipelineError] = useState<string | null>(null)

  // Verification modal state
  const [verifyForecastId, setVerifyForecastId] = useState<string | null>(null)

  // History state
  const [history, setHistory] = useState<Forecast[]>([])

  // Guards against stale responses when the selected asset changes mid-flight.
  const requestGeneration = useRef(0)
  const selectedAssetIdRef = useRef(selectedAssetId)
  selectedAssetIdRef.current = selectedAssetId

  // 1. Fetch Assets on mount
  useEffect(() => {
    marketApi
      .getAssets()
      .then((data) => {
        setAssets(data)
        if (data.length > 0 && !data.find((a) => a.id === selectedAssetId)) {
          setSelectedAssetId(data[0].id)
        }
      })
      .catch((err) => console.error('Failed to load assets:', err))
  }, [])

  // 2. Fetch Market Bars & Latest Forecast when asset changes.
  // Every async response is tagged with a generation so a slow BTC request can
  // never overwrite the ETH view after the user switches assets.
  const loadAssetData = () => {
    const generation = ++requestGeneration.current
    const assetId = selectedAssetId

    setLoadingMarket(true)
    setMarketError(null)
    setCurrentForecast(null)
    // A job started for the previous asset is no longer displayed here; keep
    // the backend job running but release the local spinner.
    setGenerating(false)
    setActiveJob(null)
    setPipelineError(null)

    // Load bars
    marketApi
      .getMarketBars(assetId, 14)
      .then((data) => {
        if (generation !== requestGeneration.current) return
        setMarketData(data)
        setLoadingMarket(false)
      })
      .catch((err) => {
        if (generation !== requestGeneration.current) return
        setMarketError(err.message || 'Market data unavailable')
        setLoadingMarket(false)
      })

    // Load latest forecast if available
    forecastApi
      .getLatestForecast(assetId)
      .then((fc) => {
        if (generation !== requestGeneration.current) return
        setCurrentForecast(fc)
      })
      .catch(() => {
        if (generation !== requestGeneration.current) return
        setCurrentForecast(null)
      })

    // History is asset-scoped so the audit trail matches the selected asset.
    forecastApi
      .getForecastHistory(10, assetId)
      .then((h) => {
        if (generation !== requestGeneration.current) return
        setHistory(h)
      })
      .catch(() => {})
  }

  useEffect(() => {
    loadAssetData()
    return () => {
      requestGeneration.current += 1
    }
  }, [selectedAssetId])

  // 3. Trigger Asynchronous Forecast Pipeline
  const handleGenerateForecast = async () => {
    setGenerating(true)
    setPipelineError(null)
    try {
      const job = await forecastApi.createJob(selectedAssetId, 24)
      setActiveJob(job)
    } catch (err: any) {
      setPipelineError(err.message || 'Failed to submit forecast job')
      setGenerating(false)
    }
  }

  // 4. Polling effect for active ForecastJob. Results are applied only to the
  // asset that owns the job, even if the user switches assets while it runs.
  useEffect(() => {
    if (!activeJob || activeJob.status === 'COMPLETED' || activeJob.status === 'FAILED') {
      return
    }

    const generation = requestGeneration.current
    const jobAssetId = activeJob.asset_id
    let cancelled = false

    const interval = setInterval(async () => {
      try {
        const updated = await forecastApi.getJobStatus(activeJob.job_id)
        if (cancelled || generation !== requestGeneration.current) return
        setActiveJob(updated)

        if (updated.status === 'COMPLETED' && updated.forecast_id) {
          const newForecast = await forecastApi.getForecastById(updated.forecast_id)
          if (cancelled || generation !== requestGeneration.current) return
          // Ignore a completed job whose forecast belongs to another asset.
          if (newForecast.asset_id !== selectedAssetIdRef.current) return
          setCurrentForecast(newForecast)
          setGenerating(false)
          const updatedHistory = await forecastApi.getForecastHistory(10, selectedAssetIdRef.current)
          if (!cancelled && generation === requestGeneration.current) setHistory(updatedHistory)
        } else if (updated.status === 'FAILED') {
          if (jobAssetId !== selectedAssetIdRef.current) return
          setPipelineError(updated.error_message || 'Pipeline execution failed.')
          setGenerating(false)
        }
      } catch (err: any) {
        if (cancelled || generation !== requestGeneration.current) return
        setPipelineError(err.message || 'Error checking job status')
        setGenerating(false)
      }
    }, 1500)

    return () => {
      cancelled = true
      clearInterval(interval)
    }
  }, [activeJob])

  const selectedAsset = assets.find((a) => a.id === selectedAssetId)

  const contrarianAgent = currentForecast?.agent_deliberations.find(
    (a) => a.agent_role === 'ADVERSARIAL_CONTRARIAN'
  )

  return (
    <div className="min-h-screen bg-[#0B0F19] text-gray-100 flex flex-col font-sans">
      {/* Navigation Header */}
      <header className="border-b border-gray-800/80 bg-[#111827]/90 backdrop-blur sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center shadow-lg shadow-blue-500/25">
              <TrendingUp className="w-6 h-6 text-white" />
            </div>
            <div>
              <span className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
                AlgoStakes
                <span className="text-xs px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20 font-mono">
                  v2.0-Algorand
                </span>
              </span>
              <p className="text-xs text-gray-400 hidden sm:block">
                Multi-Agent Market Intelligence & Cryptographic Proof
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-3">
            {/* Asset Selector Dropdown */}
            <div className="relative">
              <select
                value={selectedAssetId}
                onChange={(e) => setSelectedAssetId(e.target.value)}
                className="appearance-none bg-gray-900 border border-gray-700 hover:border-gray-600 text-white text-xs font-semibold rounded-xl pl-3 pr-8 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer shadow-sm"
              >
                {assets.map((asset) => (
                  <option key={asset.id} value={asset.id}>
                    {asset.name} ({asset.symbol})
                  </option>
                ))}
              </select>
              <ChevronDown className="w-4 h-4 text-gray-400 absolute right-2.5 top-2.5 pointer-events-none" />
            </div>

            {/* Testnet Badge */}
            <div className="hidden sm:flex items-center space-x-2 text-xs bg-gray-900 border border-gray-800 px-3 py-1.5 rounded-xl">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              <span className="text-gray-300 font-mono">Algorand Testnet</span>
            </div>
            <PeraWalletButton />
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        {/* KPI Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between text-gray-400 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wider">Active Asset</span>
              <Layers className="w-4 h-4 text-blue-400" />
            </div>
            <div className="text-2xl font-black text-white">
              {selectedAsset?.name || 'Loading...'}
            </div>
            <div className="text-xs text-gray-500 mt-1 font-mono">
              ${selectedAsset?.current_price?.toLocaleString() || '---'}
            </div>
          </div>

          <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between text-gray-400 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wider">Quantitative Model</span>
              <Cpu className="w-4 h-4 text-indigo-400" />
            </div>
            <div className="text-2xl font-black text-white">Calibrated RF</div>
            <div className="text-xs text-gray-500 mt-1">Expanding-Window Walk-Forward</div>
          </div>

          <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between text-gray-400 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wider">Adversarial Guard</span>
              <AlertTriangle className="w-4 h-4 text-amber-400" />
            </div>
            <div className="text-2xl font-black text-white">Devil's Advocate</div>
            <div className="text-xs text-gray-500 mt-1">Bull/Bear Trap Protection</div>
          </div>

          <div className="bg-[#111827] border border-gray-800 rounded-2xl p-5 shadow-sm">
            <div className="flex items-center justify-between text-gray-400 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wider">On-Chain Audit</span>
              <ShieldCheck className="w-4 h-4 text-purple-400" />
            </div>
            <div className="text-2xl font-black text-white">SHA-256 Note</div>
            <div className="text-xs text-gray-500 mt-1">Algorand 0.001 ALGO Fee</div>
          </div>
        </div>

        <StakingPanel />

        <VaultPanel
          assetId={selectedAssetId}
          assetSymbol={selectedAsset?.symbol}
        />

        {/* Action Bar / Forecast Generator Callout */}
        <div className="bg-gradient-to-r from-blue-950/40 via-indigo-950/30 to-purple-950/40 border border-blue-900/40 rounded-2xl p-6 sm:p-8 flex flex-col sm:flex-row items-center justify-between gap-6 shadow-xl">
          <div>
            <div className="inline-flex items-center space-x-2 px-2.5 py-1 rounded-md bg-blue-500/10 text-blue-400 text-xs font-semibold mb-2">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Multi-Agent Consensus Pipeline</span>
            </div>
            <h3 className="text-xl font-bold text-white">
              Generate 24-Hour Calibrated Forecast for {selectedAsset?.name || 'Selected Asset'}
            </h3>
            <p className="text-sm text-gray-400 mt-1 max-w-xl">
              Fires the walk-forward ML classifier, queries the 4 Google GenAI specialist agents, computes the calibrated consensus with adversarial risk penalty, and commits the SHA-256 hash to Algorand Testnet.
            </p>
          </div>

          <button
            id="generate-forecast-btn"
            onClick={handleGenerateForecast}
            disabled={generating}
            className={`w-full sm:w-auto px-6 py-3.5 rounded-xl font-semibold text-sm transition shadow-lg flex items-center justify-center space-x-2 ${
              generating
                ? 'bg-blue-600/50 text-gray-300 cursor-not-allowed'
                : 'bg-blue-600 hover:bg-blue-500 text-white shadow-blue-500/25 cursor-pointer'
            }`}
          >
            {generating ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Running Pipeline...</span>
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                <span>Run Forecast Pipeline</span>
              </>
            )}
          </button>
        </div>

        {/* Active Job Progress Feedback Panel */}
        {generating && activeJob && (
          <div className="bg-gray-900/90 border border-blue-900/50 rounded-2xl p-6 shadow-xl space-y-3 animate-pulse">
            <div className="flex items-center justify-between text-xs text-gray-400">
              <span className="font-semibold text-blue-400 uppercase tracking-wider flex items-center gap-2">
                <RefreshCw className="w-4 h-4 animate-spin" /> {activeJob.current_step}
              </span>
              <span className="font-mono text-white font-bold">{activeJob.progress_pct}%</span>
            </div>
            <div className="w-full bg-gray-800 h-2.5 rounded-full overflow-hidden">
              <div
                style={{ width: `${activeJob.progress_pct}%` }}
                className="bg-gradient-to-r from-blue-500 to-indigo-500 h-full transition-all duration-300 rounded-full"
              />
            </div>
          </div>
        )}

        {/* Pipeline Error Alert */}
        {pipelineError && (
          <div className="p-4 bg-red-950/30 border border-red-900/60 rounded-xl flex items-center space-x-3 text-red-300 text-xs">
            <AlertCircle className="w-5 h-5 text-red-400 shrink-0" />
            <span>{pipelineError}</span>
          </div>
        )}

        {/* Forecast Consensus View */}
        {currentForecast && (
          <div className="space-y-6">
            <ConsensusCard
              forecast={currentForecast}
              onOpenVerification={() => setVerifyForecastId(currentForecast.forecast_id)}
            />

            {/* Adversarial Devil's Advocate Alert */}
            <AdversarialAlert
              contrarianAgent={contrarianAgent}
              riskFactor={currentForecast.contrarian_risk_factor}
            />

            {/* Specialist Agents Grid */}
            <AgentGrid analyses={currentForecast.agent_deliberations} />
          </div>
        )}

        {/* Interactive Price Chart with Technical Indicators */}
        <div>
          {loadingMarket ? (
            <div className="h-96 bg-[#111827] border border-gray-800 rounded-2xl flex flex-col items-center justify-center space-y-3">
              <RefreshCw className="w-8 h-8 text-blue-500 animate-spin" />
              <p className="text-sm text-gray-400">Loading verified market data & indicators...</p>
            </div>
          ) : marketError ? (
            <div className="p-8 bg-red-950/20 border border-red-900/50 rounded-2xl text-center space-y-4">
              <div className="w-12 h-12 bg-red-500/10 rounded-xl flex items-center justify-center mx-auto text-red-400">
                <AlertTriangle className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-bold text-white">Market Data Unavailable</h3>
              <p className="text-sm text-gray-400 max-w-md mx-auto">{marketError}</p>
              <button
                onClick={loadAssetData}
                className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-white text-xs font-medium rounded-xl transition"
              >
                Retry Query
              </button>
            </div>
          ) : marketData ? (
            <PriceChart
              bars={marketData.bars}
              symbol={marketData.symbol}
              currentPrice={marketData.current_price}
              change24h={marketData.change_24h_pct}
            />
          ) : null}
        </div>

        {/* Forecast History Table */}
        <ForecastHistory
          history={history}
          onSelectForecast={(fc) => {
            setCurrentForecast(fc)
            window.scrollTo({ top: 400, behavior: 'smooth' })
          }}
        />
      </main>

      {/* Verification Modal */}
      {verifyForecastId && (
        <VerificationModal
          forecastId={verifyForecastId}
          onClose={() => setVerifyForecastId(null)}
        />
      )}

      {/* Footer */}
      <footer className="border-t border-gray-800/80 py-6 text-center text-xs text-gray-500">
        AlgoStakes © 2026 — Multi-Agent Consensus with Cryptographic Proof on Algorand Testnet
      </footer>
    </div>
  )
}
