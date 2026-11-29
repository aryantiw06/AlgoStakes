import { useCallback, useEffect, useRef, useState } from 'react'
import { marketApi } from '../api/endpoints'

const STREAM_URL =
  'wss://stream.binance.com:9443/stream?streams=btcusdt@miniTicker/ethusdt@miniTicker/algousdt@miniTicker/solusdt@miniTicker'

const STREAM_ASSETS: Record<string, string> = {
  'btcusdt@miniTicker': 'bitcoin',
  'ethusdt@miniTicker': 'ethereum',
  'algousdt@miniTicker': 'algorand',
  'solusdt@miniTicker': 'solana',
}

const UI_THROTTLE_MS = 1_000
const FALLBACK_POLL_MS = 15_000
const MAX_BACKOFF_MS = 30_000

export type LiveDirection = 'up' | 'down' | 'flat'
export type LiveStreamStatus = 'connecting' | 'live' | 'polling'
export type LivePriceSource = 'binance' | 'backend'

export interface LiveQuote {
  assetId: string
  price: number
  open: number
  high: number
  low: number
  close: number
  change24hPct: number | null
  direction: LiveDirection
  sequence: number
  timestamp: number
  source: LivePriceSource
}

export interface LiveMarketStreamState {
  quotes: Record<string, LiveQuote>
  status: LiveStreamStatus
}

interface LiveTick {
  assetId: string
  open: number
  high: number
  low: number
  close: number
  change24hPct: number | null
  timestamp: number
  source: LivePriceSource
}

function toFiniteNumber(value: unknown): number | null {
  const parsed = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function directionFrom(previous: number | undefined, next: number): LiveDirection {
  if (previous === undefined || next === previous) return 'flat'
  return next > previous ? 'up' : 'down'
}

/**
 * Keyless Binance mini-ticker stream with a cached-backend fallback.
 * No Gemini or AI endpoint is involved, so live prices consume zero tokens.
 */
export function useLiveMarketStream(activeAssetId: string): LiveMarketStreamState {
  const [quotes, setQuotes] = useState<Record<string, LiveQuote>>({})
  const [status, setStatus] = useState<LiveStreamStatus>('connecting')

  const quotesRef = useRef<Record<string, LiveQuote>>({})
  const pendingRef = useRef<Record<string, LiveTick>>({})
  const lastPriceRef = useRef<Record<string, number>>({})
  const sequenceRef = useRef<Record<string, number>>({})

  const enqueueTick = useCallback((tick: LiveTick) => {
    pendingRef.current[tick.assetId] = tick
  }, [])

  // One React commit per second regardless of how many ticks arrive.
  useEffect(() => {
    const timer = setInterval(() => {
      const pending = pendingRef.current
      if (Object.keys(pending).length === 0) return
      pendingRef.current = {}

      const next = { ...quotesRef.current }
      Object.entries(pending).forEach(([assetId, tick]) => {
        const direction = directionFrom(lastPriceRef.current[assetId], tick.close)
        lastPriceRef.current[assetId] = tick.close
        const sequence = (sequenceRef.current[assetId] ?? 0) + 1
        sequenceRef.current[assetId] = sequence
        next[assetId] = { ...tick, price: tick.close, direction, sequence }
      })

      quotesRef.current = next
      setQuotes(next)
    }, UI_THROTTLE_MS)

    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    let disposed = false
    let socket: WebSocket | null = null
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined
    let attempt = 0

    const scheduleReconnect = () => {
      if (disposed || reconnectTimer !== undefined) return
      const backoff = Math.min(MAX_BACKOFF_MS, 1_000 * 2 ** attempt)
      attempt += 1
      const jitter = Math.round(Math.random() * 250)
      reconnectTimer = setTimeout(() => {
        reconnectTimer = undefined
        connect()
      }, backoff + jitter)
    }

    const connect = () => {
      if (disposed) return
      setStatus('connecting')

      let nextSocket: WebSocket
      try {
        nextSocket = new WebSocket(STREAM_URL)
      } catch {
        setStatus('polling')
        scheduleReconnect()
        return
      }

      socket = nextSocket

      nextSocket.onopen = () => {
        attempt = 0
        setStatus('live')
      }

      nextSocket.onmessage = (event) => {
        if (typeof event.data !== 'string') return

        let message: any
        try {
          message = JSON.parse(event.data)
        } catch {
          return
        }

        const assetId = STREAM_ASSETS[String(message?.stream)]
        if (!assetId) return

        const data = message?.data
        const close = toFiniteNumber(data?.c)
        const open = toFiniteNumber(data?.o)
        const high = toFiniteNumber(data?.h)
        const low = toFiniteNumber(data?.l)
        if (close === null || open === null || high === null || low === null) return

        const change = open > 0 ? ((close - open) / open) * 100 : null
        const timestamp = toFiniteNumber(data?.E) ?? Date.now()

        enqueueTick({
          assetId,
          open,
          high,
          low,
          close,
          change24hPct: change,
          timestamp,
          source: 'binance',
        })
      }

      nextSocket.onerror = () => {
        if (disposed) return
        setStatus('polling')
        scheduleReconnect()
      }

      nextSocket.onclose = () => {
        if (disposed) return
        setStatus('polling')
        scheduleReconnect()
      }
    }

    connect()

    return () => {
      disposed = true
      if (reconnectTimer !== undefined) clearTimeout(reconnectTimer)
      socket?.close()
    }
  }, [enqueueTick])

  // Backend polling is only active while the socket is unavailable. The
  // backend's existing 60-second market cache prevents CoinGecko overuse.
  useEffect(() => {
    if (status !== 'polling') return
    let cancelled = false

    const poll = async () => {
      try {
        const [assets, activeSeries] = await Promise.all([
          marketApi.getAssets(),
          marketApi.getMarketBars(activeAssetId, 1),
        ])
        if (cancelled) return

        assets.forEach((asset) => {
          const price = toFiniteNumber(asset.current_price)
          if (price === null) return
          const change = toFiniteNumber(asset.change_24h_pct)
          const open = change !== null && change > -100 ? price / (1 + change / 100) : price
          enqueueTick({
            assetId: asset.id,
            open,
            high: Math.max(open, price),
            low: Math.min(open, price),
            close: price,
            change24hPct: change,
            timestamp: Date.now(),
            source: 'backend',
          })
        })

        const latestBar = activeSeries.bars[activeSeries.bars.length - 1]
        if (latestBar) {
          const close = toFiniteNumber(latestBar.close)
          const open = toFiniteNumber(latestBar.open)
          const high = toFiniteNumber(latestBar.high)
          const low = toFiniteNumber(latestBar.low)
          if (close !== null && open !== null && high !== null && low !== null) {
            enqueueTick({
              assetId: activeAssetId,
              open,
              high,
              low,
              close,
              change24hPct: activeSeries.change_24h_pct,
              timestamp: new Date(latestBar.timestamp).getTime(),
              source: 'backend',
            })
          }
        }
      } catch {
        // Polling is best-effort; the next interval retries automatically.
      }
    }

    poll()
    const timer = setInterval(poll, FALLBACK_POLL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [activeAssetId, enqueueTick, status])

  return { quotes, status }
}

export function liveFlashClass(direction?: LiveDirection): string {
  if (direction === 'up') return 'live-flash-up'
  if (direction === 'down') return 'live-flash-down'
  return ''
}
