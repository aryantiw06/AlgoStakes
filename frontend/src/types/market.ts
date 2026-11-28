export interface Asset {
  id: string
  symbol: string
  name: string
  is_active: boolean
  current_price?: number
  change_24h_pct?: number
  market_cap?: number
  volume_24h?: number
}

export interface MarketBar {
  timestamp: string
  open: number
  high: number
  low: number
  close: number
  volume: number
  rsi_14?: number
  macd_line?: number
  macd_signal?: number
  macd_hist?: number
  bb_upper?: number
  bb_middle?: number
  bb_lower?: number
  ema_20?: number
  ema_50?: number
  atr_14?: number
}

export interface MarketDataSeries {
  asset_id: string
  symbol: string
  current_price: number
  change_24h_pct: number
  bars_count: number
  bars: MarketBar[]
}
