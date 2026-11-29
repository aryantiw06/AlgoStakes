export type DirectionType =
  | 'STRONG_BULLISH'
  | 'BULLISH'
  | 'NEUTRAL'
  | 'BEARISH'
  | 'STRONG_BEARISH'

export interface ProbabilityDistribution {
  bullish: number
  neutral: number
  bearish: number
}

export interface EvidenceItem {
  source: string
  value: string
  interpretation: string
}

export interface AgentAnalysis {
  agent_role: 'TECHNICAL_ANALYST' | 'MACRO_SENTIMENT_ANALYST' | 'QUANT_RISK_ANALYST' | 'ADVERSARIAL_CONTRARIAN'
  stance: number
  probabilities: ProbabilityDistribution
  confidence: number
  thesis: string
  key_evidence: EvidenceItem[]
  identified_risks: string[]
  contrarian_risk_factor?: number
  prompt_version: string
}

export interface BlockchainSummary {
  network: string
  status: 'PENDING' | 'CONFIRMED' | 'PENDING_CONFIG' | 'FAILED'
  tx_id?: string
  block_round?: number
  fee_algo: number
  canonical_sha256: string
  explorer_url?: string
  failure_reason?: string | null
}

export interface MLInferenceSummary {
  probabilities: ProbabilityDistribution
  calibration_method: string
  top_signals: Array<{ feature: string; value: any; impact: string }>
}

export interface Forecast {
  forecast_id: string
  asset_id: string
  symbol: string
  created_at: string
  /** Exact UTC instant the frozen baseline spot was captured for this run. */
  spot_timestamp?: string
  generated_at?: string
  target_timestamp: string
  horizon_hours: number
  baseline_price: number
  predicted_price: number
  predicted_delta_pct: number
  /** Absolute expected move (%), shown as a range when direction is NEUTRAL. */
  expected_move_pct: number
  direction: DirectionType
  probabilities: ProbabilityDistribution
  confidence_score: number
  agent_disagreement_index: number
  contrarian_risk_factor: number
  summary_thesis: string
  model_version: string
  schema_version: string
  ml_inference: MLInferenceSummary
  agent_deliberations: AgentAnalysis[]
  blockchain: BlockchainSummary
}

export interface JobStatus {
  job_id: string
  asset_id: string
  horizon_hours: number
  status: 'PENDING' | 'INGESTING' | 'COMPUTING' | 'COMPLETED' | 'FAILED'
  progress_pct: number
  current_step: string
  poll_url: string
  forecast_id?: string
  error_code?: string
  error_message?: string
  created_at: string
  completed_at?: string
}

export interface VerificationResult {
  forecast_id: string
  verified: boolean
  checks: {
    local_canonical_hash_match: boolean
    onchain_note_hash_match: boolean
    timestamp_precedes_target: boolean
  }
  canonical_sha256: string
  onchain_record?: {
    network: string
    tx_id: string
    confirmed_round: number
    note_prefix: string
    note_hash: string
    explorer_url: string
  }
  canonical_payload: string
  verification_status?: string
  error_details?: string
}
