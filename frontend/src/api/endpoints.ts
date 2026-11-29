import { ApiError, apiClient, longRequestClient } from './client'
import { Asset, MarketDataSeries } from '../types/market'
import { Forecast, JobStatus, VerificationResult } from '../types/forecast'

/** Accept both the standard ResponseEnvelope and an unwrapped payload. */
function unwrap<T>(res: any, source: string): T {
  const payload = res && typeof res === 'object' && res.data != null ? res.data : res
  if (payload == null) {
    throw new ApiError(`${source} response was empty.`, 'BAD_RESPONSE')
  }
  return payload as T
}

function unwrapForecast(res: any, source: string): Forecast {
  const forecast = unwrap<Forecast>(res, source)
  if (!forecast.forecast_id) {
    throw new ApiError(`${source} response was missing a forecast_id.`, 'BAD_RESPONSE')
  }
  return forecast
}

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
    const res: any = await longRequestClient.post('/forecasts/jobs', {
      asset_id: assetId,
      horizon_hours: horizonHours,
    })
    return unwrap<JobStatus>(res, 'Job creation')
  },

  getJobStatus: async (jobId: string): Promise<JobStatus> => {
    const res: any = await longRequestClient.get(`/forecasts/jobs/${jobId}`)
    return unwrap<JobStatus>(res, 'Job status')
  },

  getLatestForecast: async (assetId: string): Promise<Forecast> => {
    const res: any = await longRequestClient.get(`/forecasts/latest/${assetId}`)
    return unwrapForecast(res, 'Latest forecast')
  },

  getForecastHistory: async (limit: number = 10, assetId?: string): Promise<Forecast[]> => {
    const query = new URLSearchParams({ limit: String(limit) })
    if (assetId) query.set('asset_id', assetId)
    const res: any = await apiClient.get(`/forecasts/history?${query.toString()}`)
    return unwrap<Forecast[]>(res, 'Forecast history')
  },

  getForecastById: async (forecastId: string): Promise<Forecast> => {
    const res: any = await longRequestClient.get(`/forecasts/${forecastId}`)
    return unwrapForecast(res, `Forecast ${forecastId}`)
  },

  verifyForecast: async (forecastId: string): Promise<VerificationResult> => {
    const res: any = await longRequestClient.get(`/verify/${forecastId}`)
    return res.data
  },
}
