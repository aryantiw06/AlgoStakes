// Staking API types and client for AlgoStakes frontend
import { apiClient, longRequestClient } from './client'

// ─── Types ───────────────────────────────────────────────────────────────────

export interface StakingPlan {
  plan_id: number
  name: string
  description: string
  apy_bps: number
  apy_pct: number
  lock_duration_seconds: number
  lock_duration_label: string
  min_stake_algo: number
  max_stake_algo: number | null
}

export interface ContractInfo {
  app_id: number
  app_address: string
  network: string
  explorer_url: string
  plans: StakingPlan[]
}

export interface StakeRecord {
  id: string
  wallet_address: string
  plan_id: number
  plan_name: string
  staked_amount_microalgos: number
  staked_amount_algo: number
  apy_bps: number
  apy_pct: number
  lock_duration_seconds: number
  stake_start_timestamp: number
  lock_expires_at: string
  status: 'ACTIVE' | 'WITHDRAWN' | 'FAILED'
  stake_txid: string | null
  withdrawal_txid: string | null
  total_claimed_microalgos: number
  total_claimed_algo: number
  estimated_pending_reward_microalgos: number
  estimated_pending_reward_algo: number
  is_withdrawable: boolean
  created_at: string
}

export interface ClaimRecord {
  id: string
  stake_id: string
  wallet_address: string
  claimed_amount_microalgos: number
  claimed_amount_algo: number
  claim_txid: string
  claimed_at: string
  confirmed_round: number | null
  status: string
}

export interface StakingTransactionRecord {
  txid: string
  tx_type: string
  wallet_address: string
  amount_microalgos: number | null
  confirmed_round: number | null
  confirmation_status: 'CONFIRMED' | 'PENDING'
  processed_at: string
}

export interface StakingPortfolio {
  wallet_address: string
  app_id: number
  app_address: string
  total_staked_microalgos: number
  total_staked_algo: number
  total_claimed_microalgos: number
  total_claimed_algo: number
  estimated_pending_rewards_microalgos: number
  estimated_pending_rewards_algo: number
  active_stakes: StakeRecord[]
  completed_stakes: StakeRecord[]
  claim_history: ClaimRecord[]
  transaction_history: StakingTransactionRecord[]
}

export interface RewardEstimate {
  plan_id: number
  principal_microalgos: number
  principal_algo: number
  duration_seconds: number
  apy_bps: number
  apy_pct: number
  estimated_reward_microalgos: number
  estimated_reward_algo: number
  estimated_total_microalgos: number
  estimated_total_algo: number
}

export interface RecordStakePayload {
  wallet_address: string
  plan_id: number
  staked_amount_microalgos: number
  stake_txid: string
  optin_txid?: string
  stake_start_timestamp: number
}

export interface RecordClaimPayload {
  wallet_address: string
  stake_id: string
  claim_txid: string
  claimed_amount_microalgos: number
}

export interface RecordWithdrawPayload {
  wallet_address: string
  stake_id: string
  withdrawal_txid: string
}

export interface StakingAssistantReply {
  answer: string
  data_as_of: string
}

// ─── API client ───────────────────────────────────────────────────────────────

export const stakingApi = {
  getContractInfo: async (): Promise<ContractInfo> => {
    return await apiClient.get('/staking/info') as ContractInfo
  },

  getPlans: async (): Promise<StakingPlan[]> => {
    return await apiClient.get('/staking/plans') as StakingPlan[]
  },

  estimateReward: async (
    planId: number,
    principalMicroalgos: number,
    durationSeconds: number
  ): Promise<RewardEstimate> => {
    return await apiClient.get(
      `/staking/estimate?plan_id=${planId}&principal_microalgos=${principalMicroalgos}&duration_seconds=${durationSeconds}`
    ) as RewardEstimate
  },

  connectWallet: async (walletAddress: string): Promise<void> => {
    await apiClient.post('/staking/wallet/connect', { wallet_address: walletAddress })
  },

  recordStake: async (payload: RecordStakePayload): Promise<StakeRecord> => {
    return await apiClient.post('/staking/stake', payload) as StakeRecord
  },

  getPortfolio: async (walletAddress: string): Promise<StakingPortfolio> => {
    return await apiClient.get(`/staking/portfolio/${walletAddress}`) as StakingPortfolio
  },

  getStakes: async (walletAddress: string): Promise<StakeRecord[]> => {
    return await apiClient.get(`/staking/stakes/${walletAddress}`) as StakeRecord[]
  },

  recordClaim: async (payload: RecordClaimPayload): Promise<ClaimRecord> => {
    return await apiClient.post('/staking/claim', payload) as ClaimRecord
  },

  recordWithdrawal: async (payload: RecordWithdrawPayload): Promise<StakeRecord> => {
    return await apiClient.post('/staking/withdraw', payload) as StakeRecord
  },

  askAssistant: async (walletAddress: string, question: string): Promise<StakingAssistantReply> => {
    return await longRequestClient.post('/staking/assistant', { wallet_address: walletAddress, question }) as StakingAssistantReply
  },
}
