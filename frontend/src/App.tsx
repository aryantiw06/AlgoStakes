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
import { useLiveMarketStream } from './hooks/useLiveMarketStream'

const FORECAST_POLL_INTERVAL_MS = 1_500
const FORECAST_POLL_TIMEOUT_MS = 120_000

const SELECTED_ASSET_STORAGE_KEY = 'algostakes.selectedAsset'
const ACTIVE_SECTION_STORAGE_KEY = 'algostakes.activeSection'
const SUPPORTED_ASSET_IDS = ['bitcoin', 'ethereum', 'algorand', 'solana'] as const
const SECTION_IDS: SectionId[] = ['overview', 'markets', 'forecast', 'vault', 'staking', 'audit']

type SupportedAssetId = (typeof SUPPORTED_ASSET_IDS)[number]

function normalizeAssetId(value: string | null | undefined): SupportedAssetId | null {
  const normalized = value?.trim().toLowerCase()
  return normalized && SUPPORTED_ASSET_IDS.includes(normalized as SupportedAssetId)
    ? (normalized as SupportedAssetId)
    : null
}

function readInitialAssetId(): string {
  if (typeof window === 'undefined') return 'bitcoin'

  const fromUrl = normalizeAssetId(new URLSearchParams(window.location.search).get('asset'))
  if (fromUrl) return fromUrl

  try {
    const stored = normalizeAssetId(window.localStorage.getItem(SELECTED_ASSET_STORAGE_KEY))
    if (stored) return stored
  } catch {
    // Storage may be unavailable (private mode); the default is still safe.
  }

  return 'bitcoin'
}

function writeAssetSelection(assetId: string): void {
  if (typeof window === 'undefined') return

  try {
    window.localStorage.setItem(SELECTED_ASSET_STORAGE_KEY, assetId)
  } catch {
    // Keep the in-memory selection even when persistence is blocked.
  }

  const url = new URL(window.location.href)
  if (url.searchParams.get('asset') !== assetId) {
    url.searchParams.set('asset', assetId)
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
  }
}

function readInitialSection(): SectionId {
  if (typeof window === 'undefined') return 'overview'

  try {
    const stored = window.localStorage.getItem(ACTIVE_SECTION_STORAGE_KEY) as SectionId | null
    if (stored && SECTION_IDS.includes(stored)) return stored
  } catch {
    // Fall through to the default section.
  }

  return 'overview'
}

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
  const [selectedAssetId, setSelectedAssetId] = useState<string>(readInitialAssetId)
  const [marketData, setMarketData] = useState<MarketDataSeries | null>(null)
  const [loadingMarket, setLoadingMarket] = useState<boolean>(true)
  const [marketError, setMarketError] = useState<string | null>(null)

  // Forecast state
  const [currentForecast, setCurrentForecast] = useState<Forecast | null>(null)
  const [loadingForecast, setLoadingForecast] = useState<boolean>(true)
  const [activeJob, setActiveJob] = useState<JobStatus | null>(null)
  const [generating, setGenerating] = useState<boolean>(false)
  const [pipelineError, setPipelineError] = useState<string | null>(null)
  const [pipelineNotice, setPipelineNotice] = useState<string | null>(null)

  // Verification modal state
  const [verifyForecastId, setVerifyForecastId] = useState<string | null>(null)

  // History state
  const [history, setHistory] = useState<Forecast[]>([])

  // Presentation-only navigation state. No routes are changed or added.
  const [activeSection, setActiveSection] = useState<SectionId>(readInitialSection)

  // Keyless Binance ticks; AI inference stays manual and consumes no tokens.
  const liveStream = useLiveMarketStream(selectedAssetId)
  const activeLiveQuote = liveStream.quotes[selectedAssetId]

  // Guards against stale responses when the selected asset changes mid-flight.
  const requestGeneration = useRef(0)
  const selectedAssetIdRef = useRef(selectedAssetId)
  // Timers are keyed by job id so a status update can restart the interval
  // without restarting (or leaking) the 120-second polling watchdog.
  const pollIntervalRef = useRef<Record<string, ReturnType<typeof setInterval> | undefined>>({})
  const pollTimeoutRef = useRef<Record<string, ReturnType<typeof setTimeout> | undefined>>({})
  const sectionRestoredRef = useRef(false)
  selectedAssetIdRef.current = selectedAssetId

  // Keep the selected asset in both the URL and storage so a reload or a
  // shared link restores the same market without issuing a navigation.
  useEffect(() => {
    writeAssetSelection(selectedAssetId)
  }, [selectedAssetId])

  useEffect(() => {
    try {
      window.localStorage.setItem(ACTIVE_SECTION_STORAGE_KEY, activeSection)
    } catch {
      // Navigation still works for this session when storage is blocked.
    }
  }, [activeSection])

  // Take control of reload scrolling so the browser does not override the
  // saved workspace section with its own restored offset.
  useEffect(() => {
    const previous = window.history.scrollRestoration
    window.history.scrollRestoration = 'manual'
    return () => {
      window.history.scrollRestoration = previous
    }
  }, [])

  // Restore the saved workspace section once the chart and forecast panels
  // have their final heights; scrolling earlier leaves the view offset.
  useEffect(() => {
    if (sectionRestoredRef.current || loadingMarket || loadingForecast) return

    const frame = requestAnimationFrame(() => {
      sectionRestoredRef.current = true
      if (activeSection !== 'overview') {
        document.getElementById(activeSection)?.scrollIntoView({ block: 'start' })
      }
    })

    return () => cancelAnimationFrame(frame)
  }, [activeSection, loadingMarket, loadingForecast])

  const clearJobTimeout = (jobId: string) => {
    const timer = pollTimeoutRef.current[jobId]
    if (timer !== undefined) {
      clearTimeout(timer)
      delete pollTimeoutRef.current[jobId]
    }
  }

  const clearJobPolling = (jobId: string) => {
    const interval = pollIntervalRef.current[jobId]
    if (interval !== undefined) {
      clearInterval(interval)
      delete pollIntervalRef.current[jobId]
    }
    clearJobTimeout(jobId)
  }

  // 1. Fetch Assets on mount
  useEffect(() => {
    marketApi
      .getAssets()
      .then((data) => {
        setAssets(data)
        if (data.length > 0 && !data.find((a) => a.id === selectedAssetId)) {
          const fallback = data.find((a) => a.id === 'bitcoin')?.id ?? data[0].id
          setSelectedAssetId(fallback)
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
    setLoadingForecast(true)
    // A job started for the previous asset is no longer displayed here; keep
    // the backend job running but release the local spinner.
    setGenerating(false)
    setActiveJob(null)
    setPipelineError(null)
    setPipelineNotice(null)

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
        setLoadingForecast(false)
      })
      .catch(() => {
        if (generation !== requestGeneration.current) return
        setCurrentForecast(null)
        setLoadingForecast(false)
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
    setPipelineNotice(null)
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
    const initialStatus = String(activeJob?.status ?? '').toUpperCase()
    if (!activeJob || initialStatus === 'COMPLETED' || initialStatus === 'FAILED') {
      return
    }

    const generation = requestGeneration.current
    const jobAssetId = activeJob.asset_id
    const jobId = activeJob.job_id
    let cancelled = false

    const interval = setInterval(async () => {
      if (cancelled || generation !== requestGeneration.current) return

      let updated: JobStatus
      try {
        updated = await forecastApi.getJobStatus(jobId)
      } catch (err: any) {
        if (cancelled || generation !== requestGeneration.current) return
        if (err?.code === 'TIMEOUT') {
          setPipelineNotice(
            `Forecast job ${jobId} is still running on the backend; the status check timed out. It will continue in the background.`
          )
        } else {
          setPipelineError(err.message || 'Error checking job status')
        }
        setGenerating(false)
        clearJobPolling(jobId)
        return
      }

      if (cancelled || generation !== requestGeneration.current) return

      // The backend uses uppercase enums, but normalize defensively so a
      // lowercase `completed` response is still treated as terminal.
      const status = String(updated.status).toUpperCase()
      if (status !== 'COMPLETED' && status !== 'FAILED') {
        setActiveJob(updated)
        return
      }

      // Terminal state: stop polling before any further await. Setting
      // activeJob below re-runs this effect, so cleanup must not be the only
      // thing that clears the interval and watchdog.
      clearJobPolling(jobId)

      if (status === 'FAILED') {
        if (jobAssetId !== selectedAssetIdRef.current) return
        setPipelineError(updated.error_message || 'Pipeline execution failed.')
        setGenerating(false)
        setActiveJob(updated)
        return
      }

      try {
        // Prefer the returned forecast id; fall back to the latest forecast if
        // an older backend response omits it.
        const newForecast = updated.forecast_id
          ? await forecastApi.getForecastById(updated.forecast_id)
          : await forecastApi.getLatestForecast(jobAssetId)
        if (generation !== requestGeneration.current) return
        if (newForecast.asset_id !== selectedAssetIdRef.current) return

        setCurrentForecast(newForecast)
        setPipelineNotice(null)
        setGenerating(false)

        // History is useful but non-critical; a slow audit fetch must not
        // turn a completed forecast into an error.
        try {
          const updatedHistory = await forecastApi.getForecastHistory(10, selectedAssetIdRef.current)
          if (generation === requestGeneration.current) setHistory(updatedHistory)
        } catch {
          // Keep the displayed forecast; history can be loaded later.
        }
        setActiveJob(updated)
      } catch (err: any) {
        if (generation !== requestGeneration.current) return
        const reason = err?.code === 'TIMEOUT' ? 'loading its details timed out' : 'its details could not be loaded'
        setPipelineNotice(
          `Forecast ${updated.forecast_id ?? jobId} completed, but ${reason}. Check the history below or run the forecast again.`
        )
        setGenerating(false)
        setActiveJob(updated)
      }
    }, FORECAST_POLL_INTERVAL_MS)

    pollIntervalRef.current[jobId] = interval

    // One watchdog per job. Status updates re-create the interval but keep
    // this timer, so the 120-second window cannot be extended accidentally.
    if (pollTimeoutRef.current[jobId] === undefined) {
      pollTimeoutRef.current[jobId] = setTimeout(() => {
        if (generation !== requestGeneration.current) return
        setPipelineNotice(
          `Forecast job ${jobId} is still running on the backend. It will keep running; check back shortly.`
        )
        setGenerating(false)
        clearJobPolling(jobId)
      }, FORECAST_POLL_TIMEOUT_MS)
    }

    return () => {
      cancelled = true
      const activeInterval = pollIntervalRef.current[jobId]
      if (activeInterval !== undefined) clearInterval(activeInterval)
      // A status update keeps the watchdog; an asset switch or unmount does not.
      if (generation !== requestGeneration.current) clearJobTimeout(jobId)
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

        <main className="mx-auto w-full max-w-[1600px] flex-1 space-y-6 px-4 pb-28 pt-6 sm:px-6 lg:px-8 lg:pb-12">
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
                    liveQuote={activeLiveQuote}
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

                {pipelineNotice && (
                  <div className="flex items-start gap-3 rounded-panel border border-brand-line bg-brand-raised/60 px-4 py-3 text-xs leading-relaxed text-brand-chalk">
                    <Activity className="mt-0.5 h-4 w-4 shrink-0 text-brand-accent" />
                    <span>{pipelineNotice}</span>
                  </div>
                )}

                <div id="markets" className="scroll-mt-24">
                  <MarketWatchlist
                    assets={assets}
                    selectedAssetId={selectedAssetId}
                    onSelect={setSelectedAssetId}
                    compact
                    liveQuotes={liveStream.quotes}
                    streamStatus={liveStream.status}
                  />
                </div>
              </div>

              <div className="min-w-0 space-y-5">
                {currentForecast ? (
                  <ConsensusCard
                    key={currentForecast.forecast_id}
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

          <div id="audit" className="scroll-mt-24">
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
