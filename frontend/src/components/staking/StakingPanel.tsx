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
  if (diff <= 0) return 'Unlocked ✅'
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
      onClick={() => onSelect(plan)}
      className={`w-full text-left p-4 rounded-xl border transition cursor-pointer ${
        selected
          ? 'border-blue-500 bg-blue-950/40 ring-1 ring-blue-500/40'
          : 'border-gray-800 bg-gray-900/60 hover:border-gray-600'
      }`}
    >
      <div className="flex items-center justify-between mb-1">
        <span className="font-bold text-white text-sm">{plan.name}</span>
        <span className="text-green-400 font-mono font-bold text-sm">{plan.apy_pct}% APY</span>
      </div>
      <div className="text-xs text-gray-400 mb-2">{plan.description}</div>
      <div className="flex items-center gap-3 text-xs text-gray-500">
        <span className="flex items-center gap-1">
          <Lock className="w-3 h-3" /> {plan.lock_duration_label}
        </span>
        <span>Min: {plan.min_stake_algo} ALGO</span>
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

  const statusColor =
    stake.status === 'ACTIVE'
      ? 'text-green-400'
      : stake.status === 'WITHDRAWN'
      ? 'text-gray-400'
      : 'text-red-400'

  return (
    <div className="bg-gray-900/70 border border-gray-800 rounded-xl overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between p-4 text-left cursor-pointer hover:bg-gray-800/30 transition"
      >
        <div className="flex items-center gap-3">
          <Coins className="w-4 h-4 text-amber-400" />
          <div>
            <div className="text-sm font-semibold text-white">
              {fmtAlgo(stake.staked_amount_microalgos)} ALGO
              <span className="ml-2 text-xs text-blue-400">Plan {stake.plan_id} • {stake.apy_pct}%</span>
            </div>
            <div className="text-xs text-gray-500">{lockCountdown(stake.lock_expires_at)}</div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <span className={`text-xs font-semibold ${statusColor}`}>{stake.status}</span>
          {expanded ? <ChevronUp className="w-4 h-4 text-gray-500" /> : <ChevronDown className="w-4 h-4 text-gray-500" />}
        </div>
      </button>

      {expanded && (
        <div className="border-t border-gray-800 p-4 space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-2 text-gray-400">
            <div>Staked: <span className="text-white font-mono">{fmtAlgo(stake.staked_amount_microalgos)} ALGO</span></div>
            <div>Total Claimed: <span className="text-green-400 font-mono">{fmtAlgo(stake.total_claimed_microalgos)} ALGO</span></div>
            <div>Est. Pending: <span className="text-amber-400 font-mono">{fmtAlgo(stake.estimated_pending_reward_microalgos)} ALGO</span></div>
            <div>Lock Expires: <span className="text-white">{fmtDate(stake.lock_expires_at)}</span></div>
          </div>

          {stake.stake_txid && (
            <a
              href={`https://testnet.explorer.perawallet.app/tx/${stake.stake_txid}`}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1 text-blue-400 hover:text-blue-300"
            >
              <ExternalLink className="w-3 h-3" /> View stake txn on explorer
            </a>
          )}

          {txError && (
            <div className="p-2 bg-red-950/30 border border-red-800/50 rounded-lg text-red-300">
              {txError}
            </div>
          )}

          {stake.status === 'ACTIVE' && (
            <div className="flex gap-2 pt-1">
              <button
                onClick={handleClaim}
                disabled={claiming || stake.estimated_pending_reward_microalgos <= 0}
                className="flex-1 py-1.5 rounded-lg bg-green-900/40 hover:bg-green-800/50 text-green-300 border border-green-800/50 transition text-xs font-medium disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                {claiming ? <RefreshCw className="w-3 h-3 animate-spin mx-auto" /> : 'Claim Rewards'}
              </button>
              <button
                onClick={handleWithdraw}
                disabled={withdrawing || !stake.is_withdrawable}
                title={!stake.is_withdrawable ? 'Lock period not yet expired' : ''}
                className="flex-1 py-1.5 rounded-lg bg-blue-900/40 hover:bg-blue-800/50 text-blue-300 border border-blue-800/50 transition text-xs font-medium disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                {withdrawing ? <RefreshCw className="w-3 h-3 animate-spin mx-auto" /> : 'Withdraw'}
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

      setStakingSuccess(`✅ Staked ${amountAlgo} ALGO in Plan ${selectedPlan.plan_id} — TxID: ${stakeTxId}`)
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
      <div className="bg-gray-900/60 border border-gray-800 rounded-2xl p-8 text-center space-y-3">
        <Coins className="w-10 h-10 text-amber-400 mx-auto opacity-60" />
        <h3 className="text-white font-semibold">Connect Pera Wallet to Stake</h3>
        <p className="text-sm text-gray-400">
          Connect your Pera Wallet using the button in the navigation bar to access staking plans and manage your positions.
        </p>
      </div>

    )
  }

  const activePlans = contractInfo?.plans || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Coins className="w-5 h-5 text-amber-400" /> AlgoStakes — ALGO Staking
          </h2>
          <p className="text-xs text-gray-400 mt-0.5">
            Smart contract on Algorand TestNet
            {contractInfo && (
              <a
                href={contractInfo.explorer_url}
                target="_blank"
                rel="noreferrer"
                className="ml-2 text-blue-400 hover:text-blue-300 inline-flex items-center gap-0.5"
              >
                App #{contractInfo.app_id} <ExternalLink className="w-2.5 h-2.5" />
              </a>
            )}
          </p>
        </div>
        <button
          onClick={loadPortfolio}
          disabled={loadingPortfolio}
          className="p-2 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white transition cursor-pointer"
        >
          <RefreshCw className={`w-4 h-4 ${loadingPortfolio ? 'animate-spin' : ''}`} />
        </button>
      </div>

      <p className="text-xs text-gray-500">
        Rewards are estimates based on the displayed APY and elapsed time. Claims depend on the funded TestNet reward reserve; returns are not guaranteed.
      </p>

      <section className="bg-gray-900/60 border border-gray-800 rounded-xl p-4 space-y-3">
        <div>
          <h3 className="text-sm font-semibold text-white">Ask Gemini about this portfolio</h3>
          <p className="text-xs text-gray-500 mt-1">Answers use current AlgoStakes records. Gemini cannot sign or submit transactions.</p>
        </div>
        <div className="flex gap-2">
          <input
            value={assistantQuestion}
            onChange={(event) => setAssistantQuestion(event.target.value)}
            onKeyDown={(event) => { if (event.key === 'Enter') void askAssistant() }}
            maxLength={1000}
            placeholder="Ask about a stake, reward estimate, or lock period..."
            className="min-w-0 flex-1 rounded-lg bg-gray-950 border border-gray-700 px-3 py-2 text-sm text-white placeholder:text-gray-600 focus:outline-none focus:border-blue-500"
          />
          <button
            onClick={() => void askAssistant()}
            disabled={askingAssistant || !assistantQuestion.trim()}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold"
          >{askingAssistant ? 'Thinking…' : 'Ask'}</button>
        </div>
        {assistantError && <p className="text-xs text-red-300">{assistantError}</p>}
        {assistantAnswer && <p className="text-sm text-gray-300 whitespace-pre-wrap">{assistantAnswer}</p>}
      </section>

      {/* Portfolio Summary */}
      {portfolio && (
        <div className="grid grid-cols-3 gap-3">
          <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-4 text-center">
            <div className="text-xs text-gray-500 mb-1">Total Staked</div>
            <div className="text-lg font-bold text-white font-mono">{fmtAlgo(portfolio.total_staked_microalgos, 2)} ALGO</div>
          </div>
          <div className="bg-gray-900/60 border border-green-900/40 rounded-xl p-4 text-center">
            <div className="text-xs text-gray-500 mb-1">Est. Pending Rewards</div>
            <div className="text-lg font-bold text-green-400 font-mono">{fmtAlgo(portfolio.estimated_pending_rewards_microalgos, 6)} ALGO</div>
          </div>
          <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-4 text-center">
            <div className="text-xs text-gray-500 mb-1">Total Claimed</div>
            <div className="text-lg font-bold text-amber-400 font-mono">{fmtAlgo(portfolio.total_claimed_microalgos, 4)} ALGO</div>
          </div>
        </div>
      )}

      {portfolio && portfolio.transaction_history.length > 0 && (
        <section className="bg-gray-900/60 border border-gray-800 rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold text-white">Staking transaction history</h3>
          <div className="space-y-2">
            {portfolio.transaction_history.map((transaction) => (
              <div key={transaction.txid} className="flex flex-wrap items-center justify-between gap-2 text-xs border-t border-gray-800 pt-2">
                <div className="flex items-center gap-2 text-gray-300">
                  <span className="capitalize">{transaction.tx_type}</span>
                  <span className={transaction.confirmation_status === 'CONFIRMED' ? 'text-emerald-400' : 'text-amber-400'}>
                    {transaction.confirmation_status}
                  </span>
                  {transaction.confirmed_round && <span className="text-gray-600">Round {transaction.confirmed_round}</span>}
                </div>
                <a
                  href={`https://testnet.explorer.perawallet.app/tx/${transaction.txid}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-mono text-blue-400 hover:text-blue-300"
                >{transaction.txid.slice(0, 8)}…{transaction.txid.slice(-6)} <ExternalLink className="w-3 h-3" /></a>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* New Stake Form */}
      <div className="bg-gray-900/60 border border-gray-800 rounded-2xl p-5 space-y-4">
        <h3 className="text-sm font-semibold text-gray-200 flex items-center gap-2">
          <Zap className="w-4 h-4 text-blue-400" /> Create New Stake
        </h3>

        {/* Plan selection */}
        <div className="grid grid-cols-1 gap-3">
          {activePlans.map((plan) => (
            <PlanCard
              key={plan.plan_id}
              plan={plan}
              selected={selectedPlan?.plan_id === plan.plan_id}
              onSelect={setSelectedPlan}
            />
          ))}
        </div>

        {/* Amount input */}
        {selectedPlan && (
          <div>
            <label className="block text-xs text-gray-400 mb-1.5">
              Stake Amount (ALGO) — min {selectedPlan.min_stake_algo} ALGO
            </label>
            <div className="flex gap-2">
              <input
                type="number"
                min={selectedPlan.min_stake_algo}
                step="0.5"
                value={stakeAmountAlgo}
                onChange={(e) => setStakeAmountAlgo(e.target.value)}
                placeholder={`e.g. ${selectedPlan.min_stake_algo}`}
                className="flex-1 bg-gray-800 border border-gray-700 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500 font-mono"
              />
              {algoBalance !== null && (
                <button
                  onClick={() => setStakeAmountAlgo(Math.max(selectedPlan.min_stake_algo, algoBalance - 0.5).toFixed(2))}
                  className="px-3 py-2 rounded-xl bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white text-xs transition cursor-pointer"
                >
                  Max
                </button>
              )}
            </div>
            {stakeAmountAlgo && selectedPlan && (
              <div className="mt-1 text-xs text-green-400 font-mono">
                Est. annual reward: {((parseFloat(stakeAmountAlgo) || 0) * selectedPlan.apy_pct / 100).toFixed(4)} ALGO
              </div>
            )}
          </div>
        )}

        {/* Error / Success */}
        {stakingError && (
          <div className="flex items-center gap-2 p-3 bg-red-950/30 border border-red-800/50 rounded-xl text-red-300 text-xs">
            <AlertTriangle className="w-4 h-4 shrink-0" /> {stakingError}
          </div>
        )}
        {stakingSuccess && (
          <div className="flex items-start gap-2 p-3 bg-green-950/30 border border-green-800/50 rounded-xl text-green-300 text-xs font-mono break-all">
            <CheckCircle className="w-4 h-4 shrink-0 mt-0.5" /> {stakingSuccess}
          </div>
        )}
        {staking && stakingStep && (
          <div className="flex items-center gap-2 text-blue-400 text-xs animate-pulse">
            <RefreshCw className="w-3 h-3 animate-spin" /> {stakingStep}
          </div>
        )}

        <button
          onClick={handleStake}
          disabled={staking || !selectedPlan || !stakeAmountAlgo}
          className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer flex items-center justify-center gap-2"
        >
          {staking ? (
            <><RefreshCw className="w-4 h-4 animate-spin" /> Processing...</>
          ) : (
            <><TrendingUp className="w-4 h-4" /> Stake ALGO</>
          )}
        </button>
      </div>

      {/* Active Stakes */}
      {portfolio && portfolio.active_stakes.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-gray-300">Active Stakes ({portfolio.active_stakes.length})</h3>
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
        </div>
      )}

      {/* Completed Stakes */}
      {portfolio && portfolio.completed_stakes.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-gray-500">Completed Stakes ({portfolio.completed_stakes.length})</h3>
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
        </div>
      )}

      {portfolio && portfolio.active_stakes.length === 0 && portfolio.completed_stakes.length === 0 && (
        <div className="text-center py-8 text-gray-500 text-sm">
          No staking positions yet. Select a plan above to get started.
        </div>
      )}
    </div>
  )
}
