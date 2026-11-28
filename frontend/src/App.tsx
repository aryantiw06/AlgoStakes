import { useState, useEffect, useRef } from 'react'
import {
  ChevronDown,
  RefreshCw,
  Sparkles,
  AlertCircle,
  Calculator,
  Coins,
  Activity,
  type LucideIcon,
} from 'lucide-react'
import { marketApi, forecastApi } from './api/endpoints'
import { Asset, MarketDataSeries } from './types/market'
import { Forecast, JobStatus } from './types/forecast'
import { PriceChart } from './components/dashboard/PriceChart'
import { ConsensusCard } from './components/dashboard/ConsensusCard'
import { AdversarialAlert } from './components/dashboard/AdversarialAlert'
import { AgentGrid } from './components/dashboard/AgentGrid'
import { ForecastHistory } from './components/dashboard/ForecastHistory'
import { MarketWatchlist } from './components/dashboard/MarketWatchlist'
import { Sidebar, type SectionId } from './components/layout/Sidebar'
import { VerificationModal } from './components/verification/VerificationModal'
import { PeraWalletButton } from './components/wallet/PeraWalletButton'
import { StakingPanel } from './components/staking/StakingPanel'
import { VaultPanel } from './components/vault/VaultPanel'

function SectionTitle({ icon: Icon, title, subtitle }: { icon: LucideIcon; title: string; subtitle: string }) {
  return (
    <div className="mb-4 flex items-start gap-3">
      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-brand-line bg-brand-raised text-brand-accent">
        <Icon className="h-4 w-4" strokeWidth={1.8} />
      </div>
      <div>
        <h2 className="text-sm font-semibold text-brand-chalk">{title}</h2>
        <p className="mt-1 text-xs text-brand-muted">{subtitle}</p>
      </div>
    </div>
  )
}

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

  // Presentation-only navigation state. No routes are changed or added.
  const [activeSection, setActiveSection] = useState<SectionId>('overview')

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

  const handleNavigate = (id: SectionId) => {
    setActiveSection(id)
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className="min-h-screen bg-brand-canvas text-brand-chalk">
      <Sidebar active={activeSection} onNavigate={handleNavigate} />

      <div className="flex min-w-0 flex-col lg:pl-[216px]">
        <header className="sticky top-0 z-30 border-b border-brand-line bg-[#090E17]/90 backdrop-blur">
          <div className="mx-auto flex h-16 w-full max-w-[1600px] items-center gap-3 px-4 sm:px-6 lg:px-8">
            <div className="num min-w-0 truncate text-[13px] font-semibold text-brand-chalk">
              {selectedAsset?.symbol ?? 'SELECTING ASSET'}
              <span className="ml-2 font-normal text-brand-muted">/ 24H outlook</span>
            </div>

            <div className="ml-auto flex items-center gap-2">
              <div className="relative">
                <select
                  aria-label="Select asset"
                  value={selectedAssetId}
                  onChange={(e) => setSelectedAssetId(e.target.value)}
                  className="num max-w-[150px] appearance-none rounded-lg border border-brand-line bg-brand-raised py-2 pl-3 pr-8 text-xs font-semibold text-brand-chalk transition-colors duration-150 hover:border-brand-lineStrong focus:border-brand-accent focus:outline-none sm:max-w-none"
                >
                  {assets.length === 0 && <option value={selectedAssetId}>Loading assets…</option>}
                  {assets.map((asset) => (
                    <option key={asset.id} value={asset.id}>
                      {asset.symbol} · {asset.name}
                    </option>
                  ))}
                </select>
                <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-3.5 w-3.5 text-brand-muted" />
              </div>

              <div className="hidden items-center gap-2 rounded-lg border border-brand-line bg-brand-raised px-2.5 py-2 text-[11px] sm:flex">
                <span className="h-1.5 w-1.5 rounded-full bg-brand-positive" aria-hidden="true" />
                <span className="num text-brand-muted">TESTNET</span>
              </div>
              <PeraWalletButton />
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1600px] flex-1 space-y-9 px-4 pb-28 pt-6 sm:px-6 lg:px-8 lg:pb-12">
          <section id="overview" className="scroll-mt-24">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h1 className="text-[22px] font-semibold tracking-tight text-brand-chalk">Market intelligence</h1>
                <p className="mt-1 text-xs text-brand-muted">Verified market structure, calibrated consensus, and on-chain proof.</p>
              </div>
              <div className="num flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-brand-muted">
                <Activity className="h-3.5 w-3.5 text-brand-accent" />
                {selectedAsset?.symbol ?? '—'} · {marketData?.bars_count ?? 0} verified bars
              </div>
            </div>

            <div className="mt-5 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
              <div className="min-w-0 space-y-5">
                {loadingMarket ? (
                  <div className="panel flex h-[420px] flex-col items-center justify-center gap-3">
                    <RefreshCw className="h-6 w-6 animate-spin text-brand-accent" />
                    <p className="text-xs text-brand-muted">Loading verified market data &amp; indicators…</p>
                  </div>
                ) : marketError ? (
                  <div className="panel flex flex-col items-center gap-5 px-6 py-16 text-center">
                    <div className="flex max-w-lg items-start gap-3 text-left">
                      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-brand-negative" />
                      <div>
                        <h2 className="text-sm font-semibold text-brand-chalk">Market data unavailable</h2>
                        <p className="mt-1 text-xs leading-relaxed text-brand-muted">{marketError}</p>
                      </div>
                    </div>
                    <button type="button" onClick={loadAssetData} className="btn-quiet">
                      <RefreshCw className="h-3.5 w-3.5" />
                      Retry query
                    </button>
                  </div>
                ) : marketData ? (
                  <PriceChart
                    bars={marketData.bars}
                    symbol={marketData.symbol}
                    currentPrice={marketData.current_price}
                    change24h={marketData.change_24h_pct}
                    onRunForecast={handleGenerateForecast}
                    generating={generating}
                  />
                ) : null}

                {generating && activeJob && (
                  <div className="panel px-5 py-4">
                    <div className="flex items-center justify-between gap-3 text-[11px]">
                      <span className="flex items-center gap-2 font-semibold text-brand-accent">
                        <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                        {activeJob.current_step}
                      </span>
                      <span className="num font-semibold text-brand-chalk">{activeJob.progress_pct}%</span>
                    </div>
                    <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-brand-canvas">
                      <div
                        className="h-full rounded-full bg-brand-accent transition-all duration-300"
                        style={{ width: `${activeJob.progress_pct}%` }}
                      />
                    </div>
                  </div>
                )}

                {pipelineError && (
                  <div className="flex items-center gap-3 rounded-panel border border-brand-negative/25 bg-brand-negative/[0.06] px-4 py-3 text-xs text-brand-negative">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    <span>{pipelineError}</span>
                  </div>
                )}
              </div>

              <div className="min-w-0 space-y-5">
                {currentForecast ? (
                  <ConsensusCard
                    forecast={currentForecast}
                    onOpenVerification={() => setVerifyForecastId(currentForecast.forecast_id)}
                  />
                ) : (
                  <section className="panel p-5">
                    <h2 className="text-sm font-semibold text-brand-chalk">Latest consensus</h2>
                    <div className="mt-4 flex flex-col items-center gap-2 text-center">
                      <Sparkles className="h-5 w-5 text-brand-muted" strokeWidth={1.6} />
                      <p className="text-xs text-brand-chalk">No forecast recorded for this asset.</p>
                      <p className="max-w-[260px] text-xs leading-relaxed text-brand-muted">
                        Run the pipeline to generate a calibrated 24-hour consensus with an on-chain commitment.
                      </p>
                    </div>
                  </section>
                )}
                <MarketWatchlist assets={assets} selectedAssetId={selectedAssetId} onSelect={setSelectedAssetId} />
              </div>
            </div>
          </section>

          <section id="forecast" className="scroll-mt-24">
            <SectionTitle
              icon={Sparkles}
              title="Forecast reasoning"
              subtitle="Adversarial critique and the four specialist perspectives behind the consensus"
            />
            {currentForecast ? (
              <div className="space-y-5">
                <AdversarialAlert contrarianAgent={contrarianAgent} riskFactor={currentForecast.contrarian_risk_factor} />
                <AgentGrid analyses={currentForecast.agent_deliberations} />
              </div>
            ) : (
              <div className="panel flex flex-col items-center gap-2 px-5 py-12 text-center">
                <Sparkles className="h-5 w-5 text-brand-muted" strokeWidth={1.6} />
                <p className="text-xs text-brand-chalk">No specialist analyses to display yet.</p>
                <p className="max-w-sm text-xs text-brand-muted">Agent reasoning appears here after a completed forecast job.</p>
              </div>
            )}
          </section>

          <section id="vault" className="scroll-mt-24">
            <SectionTitle
              icon={Calculator}
              title="Delta-neutral vault"
              subtitle="Protocol math and risk allocation from the live vault preview"
            />
            <VaultPanel assetId={selectedAssetId} assetSymbol={selectedAsset?.symbol} />
          </section>

          <section id="staking" className="scroll-mt-24">
            <SectionTitle
              icon={Coins}
              title="Portfolio & staking"
              subtitle="Wallet-connected positions, rewards, and transaction history"
            />
            <StakingPanel />
          </section>

          <div className="scroll-mt-24">
            <ForecastHistory
              history={history}
              onSelectForecast={(forecast) => {
                setCurrentForecast(forecast)
                document.getElementById('forecast')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
              }}
            />
          </div>
        </main>

        <footer className="border-t border-brand-line py-6 text-center text-[11px] text-brand-muted">
          AlgoStakes © 2026 · Multi-agent consensus with cryptographic proof on Algorand Testnet
        </footer>
      </div>

      {verifyForecastId && (
        <VerificationModal forecastId={verifyForecastId} onClose={() => setVerifyForecastId(null)} />
      )}
    </div>
  )
}
