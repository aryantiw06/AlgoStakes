import { apiClient, longRequestClient } from './client'
import { Asset, MarketDataSeries } from '../types/market'
import { Forecast, JobStatus, VerificationResult } from '../types/forecast'

export const marketApi = {
  getAssets: async (): Promise<Asset[]> => {
    const res: any = await apiClient.get('/assets')
    return res.data
  },

  getMarketBars: async (assetId: string, days: number = 14): Promise<MarketDataSeries> => {
    const res: any = await apiClient.get(`/market/${assetId}/bars?days=${days}`)
    return res.data
  },

  getSnapshot: async (assetId: string) => {
    const res: any = await apiClient.get(`/market/${assetId}/snapshot`)
    return res.data
  },
}

export const forecastApi = {
  createJob: async (assetId: string, horizonHours: number = 24): Promise<JobStatus> => {
    const res: any = await apiClient.post('/forecasts/jobs', {
      asset_id: assetId,
      horizon_hours: horizonHours,
    })
    return res.data
  },

  getJobStatus: async (jobId: string): Promise<JobStatus> => {
    const res: any = await apiClient.get(`/forecasts/jobs/${jobId}`)
    return res.data
  },

  getLatestForecast: async (assetId: string): Promise<Forecast> => {
    const res: any = await apiClient.get(`/forecasts/latest/${assetId}`)
    return res.data
  },

  getForecastHistory: async (limit: number = 10, assetId?: string): Promise<Forecast[]> => {
    const query = new URLSearchParams({ limit: String(limit) })
    if (assetId) query.set('asset_id', assetId)
    const res: any = await apiClient.get(`/forecasts/history?${query.toString()}`)
    return res.data
  },

  getForecastById: async (forecastId: string): Promise<Forecast> => {
    const res: any = await apiClient.get(`/forecasts/${forecastId}`)
    return res.data
  },

  verifyForecast: async (forecastId: string): Promise<VerificationResult> => {
    const res: any = await longRequestClient.get(`/verify/${forecastId}`)
    return res.data
  },
}
