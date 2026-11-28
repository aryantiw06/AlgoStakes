// Delta-Neutral Adaptive Vault API client. All math comes from the backend
// risk engine; this module only renders and submits preview parameters.
import { apiClient } from './client'

export interface VaultDeployment {
  app_id: number
  app_address: string
  network: string
  deployed: boolean
  status: string
  explorer_url: string | null
}

export interface VaultConstants {
  kappa_disagreement: number
  kappa_alpha: number
  delta_max_base: number
  gross_max: number
  sigma_target_daily: number
  w_stake_max: number
  beta_algo: number
  alpha_halt: number
  rebalance_weight_tolerance: number
}

export interface VaultInfo {
  deployment: VaultDeployment
  constants: VaultConstants
  hedge_venue: string
  risk_schema_version: string
  canonical_schema_version: string
  canonical_note_prefix: string
  status: string
}

export interface VaultRisk {
  asset_id: string
  risk_schema_version: string
  max_prob: number
  calibrated_confidence: number
  disagreement: number
  contrarian_risk_factor: number
  sigma_realized_daily: number
  sigma_target_daily: number
  rho: number
  q: number
  delta_max: number
  delta_max_bps: number
  vol_scale: number
  gross_sleeve: number
  gross_bps: number
  directional_halted: boolean
  staking_sleeve: number
  staking_bps: number
  staking_notional_algo: number
  hedge_notional_algo: number
  hedge_ratio: number
  delta_net: number
  delta_net_bps: number
  net_delta_within_tolerance: boolean
  beta_algo: number
  staking_apy_bps: number
  daily_staking_accrual_algo: number
  rebalance_required: boolean
  rebalance_reasons: string[]
}

export interface HedgeQuote {
  venue: string
  status: string
  asset_id: string
  direction: string
  spot_price_usd: number
  perp_mark_usd: number
  basis_bps: number
  funding_rate_8h: number
  daily_funding_algo: number
  hedge_notional_algo: number
  price_source: string
  note: string
}

export interface RebalanceDecision {
  required: boolean
  reasons: string[]
  risk_reducing_only: boolean
  from_delta_net: number
  to_delta_net: number
}

export interface VaultPreview {
  inputs: {
    asset_id: string
    nav_algo: number
    max_prob: number
    confidence: number
    disagreement: number
    contrarian_risk_factor: number
    sigma_realized_daily: number
    sigma_target_daily: number
    forecast_id: string | null
    price_source: string
  }
  risk: VaultRisk
  hedge: HedgeQuote
  rebalance: RebalanceDecision
  vault: VaultDeployment
  canonical_payload: Record<string, string>
  canonical_sha256: string
}

export interface VaultState {
  deployment: VaultDeployment
  asset_id: string
  nav_algo: number
  nav_per_share: number
  total_shares: number
  staking_notional_algo: number
  hedge_notional_algo: number
  delta_net: number
  delta_max: number
  onchain_state: Record<string, unknown> | null
  note: string
}

export interface VaultSnapshot {
  forecast_id: string
  asset_id: string
  submitted_at: string
  canonical_sha256: string
  risk: Record<string, string>
}

export interface PreviewParams {
  assetId: string
  navAlgo?: number
  confidence?: number
  maxProb?: number
  disagreement?: number
  contrarianRiskFactor?: number
}

export const vaultApi = {
  getInfo: async (): Promise<VaultInfo> => {
    const envelope: any = await apiClient.get('/vault/info')
    return envelope.data as VaultInfo
  },

  getPreview: async (params: PreviewParams): Promise<VaultPreview> => {
    const query = new URLSearchParams({ asset_id: params.assetId })
    if (params.navAlgo !== undefined) query.set('nav_algo', String(params.navAlgo))
    if (params.confidence !== undefined) query.set('confidence', String(params.confidence))
    if (params.maxProb !== undefined) query.set('max_prob', String(params.maxProb))
    if (params.disagreement !== undefined) query.set('disagreement', String(params.disagreement))
    if (params.contrarianRiskFactor !== undefined) {
      query.set('contrarian_risk_factor', String(params.contrarianRiskFactor))
    }
    const envelope: any = await apiClient.get(`/vault/preview?${query.toString()}`)
    return envelope.data as VaultPreview
  },

  getState: async (assetId: string, navAlgo?: number): Promise<VaultState> => {
    const query = new URLSearchParams({ asset_id: assetId })
    if (navAlgo !== undefined) query.set('nav_algo', String(navAlgo))
    const envelope: any = await apiClient.get(`/vault/state?${query.toString()}`)
    return envelope.data as VaultState
  },

  getSnapshots: async (assetId: string, limit = 10): Promise<VaultSnapshot[]> => {
    const query = new URLSearchParams({ asset_id: assetId, limit: String(limit) })
    const envelope: any = await apiClient.get(`/vault/snapshots?${query.toString()}`)
    return (envelope.data as { snapshots: VaultSnapshot[] }).snapshots
  },
}
