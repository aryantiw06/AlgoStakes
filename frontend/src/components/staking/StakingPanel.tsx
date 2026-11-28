/**
 * StakingPanel — Full staking UI for AlgoStakes.
 * Handles opt-in, stake creation, reward claiming, and withdrawal.
 * All transactions are signed by the user via Pera Wallet.
 */
import React, { useState, useEffect, useCallback } from 'react'
import {
  Coins,
  Lock,
  TrendingUp,
  RefreshCw,
  CheckCircle,
  AlertTriangle,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Zap,
} from 'lucide-react'
import { useWallet } from '../../context/WalletContext'
import {
  stakingApi,
  StakingPlan,
  StakingPortfolio,
  StakeRecord,
  ContractInfo,
} from '../../api/staking'
import {
  fetchOptInStatus,
  buildOptInTxn,
  buildStakeTxns,
  buildClaimTxn,
  buildWithdrawTxn,
  submitSignedTxns,
  waitForConfirmation,
} from '../../services/algorandStaking'

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmtAlgo(microalgos: number, decimals = 4) {
  return (microalgos / 1e6).toFixed(decimals)
}

function parseAlgoAmount(value: string): bigint | null {
  const match = /^(\d+)(?:\.(\d{1,6}))?$/.exec(value.trim())
  if (!match) return null
  return BigInt(match[1]) * 1_000_000n + BigInt((match[2] || '').padEnd(6, '0') || '0')
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleString()
}

function lockCountdown(expiresAt: string) {
  const diff = new Date(expiresAt).getTime() - Date.now()
  if (diff <= 0) return 'Unlocked'
  const s = Math.floor(diff / 1000)
  if (s < 60) return `${s}s remaining`
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s remaining`
  return `${Math.floor(s / 3600)}h remaining`
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function PlanCard({
  plan,
  selected,
  onSelect,
}: {
  plan: StakingPlan
  selected: boolean
  onSelect: (p: StakingPlan) => void
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(plan)}
      aria-pressed={selected}
      className={`w-full rounded-lg border px-4 py-3 text-left transition-colors duration-150 ${
        selected
          ? 'border-brand-accent bg-brand-accent/10'
          : 'border-brand-line bg-brand-canvas hover:border-brand-lineStrong'
      }`}
    >
      <div className="flex items-center justify-between gap-3">
        <span className="text-[13px] font-semibold text-brand-chalk">{plan.name}</span>
        <span className="num chip border-brand-positive/25 bg-brand-positive/10 text-brand-positive">{plan.apy_pct}% APY</span>
      </div>
      <p className="mt-1.5 text-xs leading-relaxed text-brand-muted">{plan.description}</p>
      <div className="num mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-brand-muted">
        <span className="inline-flex items-center gap-1"><Lock className="h-3 w-3" />{plan.lock_duration_label}</span>
        <span>Min {plan.min_stake_algo} ALGO</span>
      </div>
    </button>
  )
}

function StakeRow({
  stake,
  appId,
  walletAddress,
  signTransaction,
  onRefresh,
}: {
  stake: StakeRecord
  appId: number
  walletAddress: string
  signTransaction: (groups: any[]) => Promise<Uint8Array[]>
  onRefresh: () => void
}) {
  const [expanded, setExpanded] = useState(false)
  const [claiming, setClaiming] = useState(false)
  const [withdrawing, setWithdrawing] = useState(false)
  const [txError, setTxError] = useState<string | null>(null)

  const handleClaim = async () => {
    setTxError(null)
    setClaiming(true)
    try {
      const claimTxn = await buildClaimTxn(walletAddress, appId)
      const signedTxns = await signTransaction([[{ txn: claimTxn, signers: [walletAddress] }]])
      const txId = await submitSignedTxns(signedTxns)
      await waitForConfirmation(txId)
      await stakingApi.recordClaim({
        wallet_address: walletAddress,
        stake_id: stake.id,
        claim_txid: txId,
        claimed_amount_microalgos: stake.estimated_pending_reward_microalgos,
      })
      onRefresh()
    } catch (err: any) {
      setTxError(err.message || 'Claim failed')
    } finally {
      setClaiming(false)
    }
  }

  const handleWithdraw = async () => {
    setTxError(null)
    setWithdrawing(true)
    try {
      const withdrawTxn = await buildWithdrawTxn(walletAddress, appId)
      const signedTxns = await signTransaction([[{ txn: withdrawTxn, signers: [walletAddress] }]])
      const txId = await submitSignedTxns(signedTxns)
      await waitForConfirmation(txId)
      await stakingApi.recordWithdrawal({
        wallet_address: walletAddress,
        stake_id: stake.id,
        withdrawal_txid: txId,
      })
      onRefresh()
    } catch (err: any) {
      setTxError(err.message || 'Withdrawal failed')
    } finally {
      setWithdrawing(false)
    }
  }

  const statusTone =
    stake.status === 'ACTIVE'
      ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive'
      : stake.status === 'WITHDRAWN'
        ? 'border-brand-lineStrong bg-brand-raised text-brand-muted'
        : 'border-brand-negative/25 bg-brand-negative/10 text-brand-negative'

  return (
    <div className="overflow-hidden rounded-lg border border-brand-line bg-brand-canvas">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors duration-150 hover:bg-brand-raised/50"
      >
        <div className="flex min-w-0 items-center gap-3">
          <Coins className="h-4 w-4 shrink-0 text-brand-annotation" />
          <div className="min-w-0">
            <div className="num truncate text-[13px] font-semibold text-brand-chalk">
              {fmtAlgo(stake.staked_amount_microalgos)} ALGO
              <span className="ml-2 text-[11px] font-normal text-brand-accent">Plan {stake.plan_id} · {stake.apy_pct}%</span>
            </div>
            <div className="num mt-0.5 text-[11px] text-brand-muted">{lockCountdown(stake.lock_expires_at)}</div>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <span className={`chip ${statusTone}`}>{stake.status}</span>
          {expanded ? <ChevronUp className="h-3.5 w-3.5 text-brand-muted" /> : <ChevronDown className="h-3.5 w-3.5 text-brand-muted" />}
        </div>
      </button>

      {expanded && (
        <div className="space-y-3 border-t border-brand-line px-4 py-3 text-[11px]">
          <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-brand-muted">
            <div>Staked <span className="num block font-semibold text-brand-chalk">{fmtAlgo(stake.staked_amount_microalgos)} ALGO</span></div>
            <div>Total claimed <span className="num block font-semibold text-brand-positive">{fmtAlgo(stake.total_claimed_microalgos)} ALGO</span></div>
            <div>Est. pending <span className="num block font-semibold text-brand-annotation">{fmtAlgo(stake.estimated_pending_reward_microalgos)} ALGO</span></div>
            <div>Lock expires <span className="block text-brand-chalk">{fmtDate(stake.lock_expires_at)}</span></div>
          </div>

          {stake.stake_txid && (
            <a
              href={`https://testnet.explorer.perawallet.app/tx/${stake.stake_txid}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-brand-accent hover:text-blue-300"
            >
              <ExternalLink className="h-3 w-3" /> View stake txn on explorer
            </a>
          )}

          {txError && (
            <div className="flex items-start gap-2 rounded-lg border border-brand-negative/25 bg-brand-negative/10 px-3 py-2 text-brand-negative">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{txError}</span>
            </div>
          )}

          {stake.status === 'ACTIVE' && (
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={handleClaim}
                disabled={claiming || stake.estimated_pending_reward_microalgos <= 0}
                className="btn-quiet flex-1 !border-brand-positive/25 !bg-brand-positive/10 !text-brand-positive hover:!bg-brand-positive/15"
              >
                {claiming ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : 'Claim rewards'}
              </button>
              <button
                type="button"
                onClick={handleWithdraw}
                disabled={withdrawing || !stake.is_withdrawable}
                title={!stake.is_withdrawable ? 'Lock period not yet expired' : ''}
                className="btn-quiet flex-1"
              >
                {withdrawing ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : 'Withdraw'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ─── Main Component ───────────────────────────────────────────────────────────

export const StakingPanel: React.FC = () => {
  const { walletAddress, isConnected, algoBalance, signTransaction, refreshBalance } = useWallet()

  const [contractInfo, setContractInfo] = useState<ContractInfo | null>(null)
  const [portfolio, setPortfolio] = useState<StakingPortfolio | null>(null)
  const [loadingPortfolio, setLoadingPortfolio] = useState(false)

  const [selectedPlan, setSelectedPlan] = useState<StakingPlan | null>(null)
  const [stakeAmountAlgo, setStakeAmountAlgo] = useState('')
  const [staking, setStaking] = useState(false)
  const [stakingStep, setStakingStep] = useState('')
  const [stakingError, setStakingError] = useState<string | null>(null)
  const [stakingSuccess, setStakingSuccess] = useState<string | null>(null)
  const [assistantQuestion, setAssistantQuestion] = useState('')
  const [assistantAnswer, setAssistantAnswer] = useState<string | null>(null)
  const [assistantError, setAssistantError] = useState<string | null>(null)
  const [askingAssistant, setAskingAssistant] = useState(false)

  // Load contract info once
  useEffect(() => {
    stakingApi.getContractInfo()
      .then(setContractInfo)
      .catch(console.error)
  }, [])

  // Load portfolio when wallet connected
  const loadPortfolio = useCallback(async () => {
    if (!walletAddress) return
    setLoadingPortfolio(true)
    try {
      const p = await stakingApi.getPortfolio(walletAddress)
      setPortfolio(p)
    } catch (err) {
      console.error('Failed to load staking portfolio:', err)
    } finally {
      setLoadingPortfolio(false)
    }
  }, [walletAddress])

  useEffect(() => {
    if (isConnected && walletAddress) {
      stakingApi.connectWallet(walletAddress).catch(console.error)
      loadPortfolio()
    }
  }, [isConnected, walletAddress, loadPortfolio])

  const handleStake = async () => {
    if (!walletAddress || !selectedPlan || !contractInfo) return
    const amountMicroAlgosBig = parseAlgoAmount(stakeAmountAlgo)
    if (amountMicroAlgosBig === null || amountMicroAlgosBig < BigInt(Math.round(selectedPlan.min_stake_algo * 1e6))) {
      setStakingError(`Minimum stake is ${selectedPlan.min_stake_algo} ALGO`)
      return
    }
    if (selectedPlan.max_stake_algo !== null && selectedPlan.max_stake_algo !== undefined
        && amountMicroAlgosBig > BigInt(Math.round(selectedPlan.max_stake_algo * 1e6))) {
      setStakingError(`Maximum stake is ${selectedPlan.max_stake_algo} ALGO`)
      return
    }
    if (amountMicroAlgosBig > BigInt(Number.MAX_SAFE_INTEGER)) {
      setStakingError('Stake amount is too large')
      return
    }
    const amountAlgo = Number(amountMicroAlgosBig) / 1e6
    if (algoBalance !== null && amountAlgo > algoBalance - 0.5) {
      setStakingError('Insufficient balance (keep ≥ 0.5 ALGO for fees)')
      return
    }

    setStaking(true)
    setStakingError(null)
    setStakingSuccess(null)

    const amountMicroAlgos = Number(amountMicroAlgosBig)
    const appId = contractInfo.app_id
    const appAddress = contractInfo.app_address
    let optinTxid: string | undefined

    try {
      // 1. Opt-in if not already opted in
      setStakingStep('Checking opt-in status...')
      const optInStatus = await fetchOptInStatus(walletAddress, appId)
      if (optInStatus === null) {
        throw new Error('Could not verify opt-in status on Algorand. Please retry before staking.')
      }
      if (!optInStatus) {
        setStakingStep('Step 1/3: Approve opt-in in Pera Wallet...')
        const optinTxn = await buildOptInTxn(walletAddress, appId)
        const signedOptin = await signTransaction([[{ txn: optinTxn, signers: [walletAddress] }]])
        optinTxid = await submitSignedTxns(signedOptin)
        setStakingStep('Waiting for opt-in confirmation...')
        await waitForConfirmation(optinTxid)
      }

      // 2. Build + sign grouped stake transaction
      setStakingStep('Step 2/3: Approve stake transaction in Pera Wallet...')
      const [payTxn, appCallTxn] = await buildStakeTxns(
        walletAddress, appId, appAddress, amountMicroAlgos, selectedPlan.plan_id
      )
      const signedStake = await signTransaction([
        [
          { txn: payTxn, signers: [walletAddress] },
          { txn: appCallTxn, signers: [walletAddress] },
        ],
      ])
      // Algod returns the first txid of a group (the payment). The backend
      // verifies the "stake" app call, so explicitly pass that member's txid.
      const stakeTxId = await submitSignedTxns(signedStake, appCallTxn.txID())

      setStakingStep('Step 3/3: Waiting for Algorand confirmation...')
      await waitForConfirmation(stakeTxId)

      // 3. Record in backend
      await stakingApi.recordStake({
        wallet_address: walletAddress,
        plan_id: selectedPlan.plan_id,
        staked_amount_microalgos: amountMicroAlgos,
        stake_txid: stakeTxId,
        optin_txid: optinTxid,
        stake_start_timestamp: Math.floor(Date.now() / 1000),
      })

      setStakingSuccess(`Staked ${amountAlgo} ALGO in Plan ${selectedPlan.plan_id} — TxID: ${stakeTxId}`)
      setStakeAmountAlgo('')
      await refreshBalance()
      await loadPortfolio()
    } catch (err: any) {
      if (err?.data?.type === 'CONNECT_MODAL_CLOSED' || err.message?.includes('rejected')) {
        setStakingError('Transaction rejected in Pera Wallet.')
      } else {
        setStakingError(err.message || 'Staking failed')
      }
    } finally {
      setStaking(false)
      setStakingStep('')
    }
  }

  const askAssistant = async () => {
    if (!walletAddress || !assistantQuestion.trim()) return
    setAskingAssistant(true)
    setAssistantError(null)
    setAssistantAnswer(null)
    try {
      const reply = await stakingApi.askAssistant(walletAddress, assistantQuestion)
      setAssistantAnswer(reply.answer)
    } catch (err: any) {
      setAssistantError(err.message || 'Staking assistant is unavailable')
    } finally {
      setAskingAssistant(false)
    }
  }

  if (!isConnected) {
    return (
      <section className="panel flex justify-center px-6 py-12">
        <div className="flex max-w-xl items-start gap-3 text-left">
          <Coins className="mt-0.5 h-5 w-5 shrink-0 text-brand-annotation" />
          <div>
            <h3 className="text-sm font-semibold text-brand-chalk">Connect Pera Wallet to stake</h3>
            <p className="mt-2 text-xs leading-relaxed text-brand-muted">
              Connect your Pera Wallet using the button in the navigation bar to access staking plans and manage your positions.
            </p>
          </div>
        </div>
      </section>
    )
  }

  const activePlans = contractInfo?.plans || []

  return (
    <div className="space-y-5">
      <section className="panel">
        <div className="panel-head">
          <div>
            <h2 className="text-sm font-semibold text-brand-chalk">ALGO staking</h2>
            <p className="mt-1 text-xs text-brand-muted">
              Smart contract on Algorand TestNet
              {contractInfo && (
                <a
                  href={contractInfo.explorer_url}
                  target="_blank"
                  rel="noreferrer"
                  className="ml-2 inline-flex items-center gap-0.5 text-brand-accent hover:text-blue-300"
                >
                  App #{contractInfo.app_id} <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </p>
          </div>
          <button
            type="button"
            onClick={loadPortfolio}
            disabled={loadingPortfolio}
            className="btn-quiet !px-2.5 !py-1.5"
            title="Refresh portfolio"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingPortfolio ? 'animate-spin' : ''}`} />
          </button>
        </div>

        <div className="space-y-4 px-5 py-4">
          <p className="text-xs leading-relaxed text-brand-muted">
            Rewards are estimates based on the displayed APY and elapsed time. Claims depend on the funded TestNet reward reserve; returns are not guaranteed.
          </p>

          <div className="rounded-panel border border-brand-line bg-brand-canvas p-4">
            <h3 className="text-[13px] font-semibold text-brand-chalk">Ask Gemini about this portfolio</h3>
            <p className="mt-1 text-xs text-brand-muted">Answers use current AlgoStakes records. Gemini cannot sign or submit transactions.</p>
            <div className="mt-3 flex gap-2">
              <input
                value={assistantQuestion}
                onChange={(event) => setAssistantQuestion(event.target.value)}
                onKeyDown={(event) => { if (event.key === 'Enter') void askAssistant() }}
                maxLength={1000}
                placeholder="Ask about a stake, reward estimate, or lock period..."
                className="num min-w-0 flex-1 rounded-lg border border-brand-line bg-brand-raised px-3 py-2 text-xs text-brand-chalk placeholder:text-brand-muted focus:border-brand-accent focus:outline-none"
              />
              <button
                type="button"
                onClick={() => void askAssistant()}
                disabled={askingAssistant || !assistantQuestion.trim()}
                className="btn-primary !px-3 !py-2"
              >
                {askingAssistant ? 'Thinking…' : 'Ask'}
              </button>
            </div>
            {assistantError && <p className="mt-2 text-xs text-brand-negative">{assistantError}</p>}
            {assistantAnswer && <p className="mt-3 whitespace-pre-wrap text-xs leading-relaxed text-brand-chalk/85">{assistantAnswer}</p>}
          </div>

          {portfolio && (
            <div className="grid gap-px overflow-hidden rounded-panel border border-brand-line bg-brand-line sm:grid-cols-3">
              <div className="bg-brand-panel px-4 py-4 text-center">
                <div className="data-label">Total staked</div>
                <div className="num mt-2 text-lg font-semibold text-brand-chalk">{fmtAlgo(portfolio.total_staked_microalgos, 2)} ALGO</div>
              </div>
              <div className="bg-brand-panel px-4 py-4 text-center">
                <div className="data-label">Est. pending rewards</div>
                <div className="num mt-2 text-lg font-semibold text-brand-positive">{fmtAlgo(portfolio.estimated_pending_rewards_microalgos, 6)} ALGO</div>
              </div>
              <div className="bg-brand-panel px-4 py-4 text-center">
                <div className="data-label">Total claimed</div>
                <div className="num mt-2 text-lg font-semibold text-brand-annotation">{fmtAlgo(portfolio.total_claimed_microalgos, 4)} ALGO</div>
              </div>
            </div>
          )}
        </div>
      </section>

      {portfolio && portfolio.transaction_history.length > 0 && (
        <section className="panel">
          <div className="panel-head">
            <h3 className="text-[13px] font-semibold text-brand-chalk">Staking transaction history</h3>
            <span className="num chip border-brand-line bg-brand-canvas text-brand-muted">{portfolio.transaction_history.length} TXNS</span>
          </div>
          <div className="divide-y divide-brand-line/70 px-5">
            {portfolio.transaction_history.map((transaction) => (
              <div key={transaction.txid} className="flex flex-wrap items-center justify-between gap-2 py-3 text-[11px]">
                <div className="flex flex-wrap items-center gap-2 text-brand-chalk/80">
                  <span className="capitalize">{transaction.tx_type}</span>
                  <span className={`chip ${transaction.confirmation_status === 'CONFIRMED' ? 'border-brand-positive/25 bg-brand-positive/10 text-brand-positive' : 'border-brand-annotation/25 bg-brand-annotation/10 text-brand-annotation'}`}>
                    {transaction.confirmation_status}
                  </span>
                  {transaction.confirmed_round && <span className="num text-brand-muted">Round {transaction.confirmed_round}</span>}
                </div>
                <a
                  href={`https://testnet.explorer.perawallet.app/tx/${transaction.txid}`}
                  target="_blank"
                  rel="noreferrer"
                  className="num inline-flex items-center gap-1 text-brand-accent hover:text-blue-300"
                >
                  {transaction.txid.slice(0, 8)}…{transaction.txid.slice(-6)} <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="panel">
        <div className="panel-head">
          <div>
            <h3 className="flex items-center gap-2 text-[13px] font-semibold text-brand-chalk">
              <Zap className="h-4 w-4 text-brand-accent" /> Create new stake
            </h3>
            <p className="mt-1 text-xs text-brand-muted">Select a plan, enter an amount, then sign in Pera Wallet.</p>
          </div>
        </div>

        <div className="space-y-5 px-5 py-5">
          <div className="grid gap-3">
            {activePlans.map((plan) => (
              <PlanCard
                key={plan.plan_id}
                plan={plan}
                selected={selectedPlan?.plan_id === plan.plan_id}
                onSelect={setSelectedPlan}
              />
            ))}
          </div>

          {selectedPlan && (
            <div>
              <label className="data-label mb-1.5 block" htmlFor="stake-amount">
                Stake amount (ALGO) — min {selectedPlan.min_stake_algo} ALGO
              </label>
              <div className="flex gap-2">
                <input
                  id="stake-amount"
                  type="number"
                  min={selectedPlan.min_stake_algo}
                  step="0.5"
                  value={stakeAmountAlgo}
                  onChange={(e) => setStakeAmountAlgo(e.target.value)}
                  placeholder={`e.g. ${selectedPlan.min_stake_algo}`}
                  className="num min-w-0 flex-1 rounded-lg border border-brand-line bg-brand-canvas px-3 py-2 text-sm text-brand-chalk placeholder:text-brand-muted focus:border-brand-accent focus:outline-none"
                />
                {algoBalance !== null && (
                  <button
                    type="button"
                    onClick={() => setStakeAmountAlgo(Math.max(selectedPlan.min_stake_algo, algoBalance - 0.5).toFixed(2))}
                    className="btn-quiet"
                  >
                    Max
                  </button>
                )}
              </div>
              {stakeAmountAlgo && selectedPlan && (
                <div className="num mt-1.5 text-[11px] text-brand-positive">
                  Est. annual reward: {((parseFloat(stakeAmountAlgo) || 0) * selectedPlan.apy_pct / 100).toFixed(4)} ALGO
                </div>
              )}
            </div>
          )}

          {stakingError && (
            <div className="flex items-start gap-2 rounded-lg border border-brand-negative/25 bg-brand-negative/10 px-3 py-2.5 text-xs text-brand-negative">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{stakingError}</span>
            </div>
          )}
          {stakingSuccess && (
            <div className="flex items-start gap-2 rounded-lg border border-brand-positive/25 bg-brand-positive/10 px-3 py-2.5 text-xs text-brand-positive">
              <CheckCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span className="num break-all">{stakingSuccess}</span>
            </div>
          )}
          {staking && stakingStep && (
            <div className="flex items-center gap-2 text-xs text-brand-accent">
              <RefreshCw className="h-3.5 w-3.5 animate-spin" /> {stakingStep}
            </div>
          )}

          <button
            type="button"
            onClick={handleStake}
            disabled={staking || !selectedPlan || !stakeAmountAlgo}
            className="btn-primary w-full"
          >
            {staking ? <RefreshCw className="h-4 w-4 animate-spin" /> : <TrendingUp className="h-4 w-4" />}
            {staking ? 'Processing…' : 'Stake ALGO'}
          </button>
        </div>
      </section>

      {portfolio && portfolio.active_stakes.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <h3 className="text-[13px] font-semibold text-brand-chalk">Active stakes</h3>
            <span className="num chip border-brand-line bg-brand-canvas text-brand-muted">{portfolio.active_stakes.length}</span>
          </div>
          {portfolio.active_stakes.map((stake) => (
            <StakeRow
              key={stake.id}
              stake={stake}
              appId={contractInfo?.app_id || 0}
              walletAddress={walletAddress!}
              signTransaction={signTransaction}
              onRefresh={loadPortfolio}
            />
          ))}
        </section>
      )}

      {portfolio && portfolio.completed_stakes.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <h3 className="text-[13px] font-semibold text-brand-muted">Completed stakes</h3>
            <span className="num chip border-brand-line bg-brand-canvas text-brand-muted">{portfolio.completed_stakes.length}</span>
          </div>
          {portfolio.completed_stakes.map((stake) => (
            <StakeRow
              key={stake.id}
              stake={stake}
              appId={contractInfo?.app_id || 0}
              walletAddress={walletAddress!}
              signTransaction={signTransaction}
              onRefresh={loadPortfolio}
            />
          ))}
        </section>
      )}

      {portfolio && portfolio.active_stakes.length === 0 && portfolio.completed_stakes.length === 0 && (
        <div className="panel px-5 py-10 text-center text-xs text-brand-muted">
          No staking positions yet. Select a plan above to get started.
        </div>
      )}
    </div>
  )
}
