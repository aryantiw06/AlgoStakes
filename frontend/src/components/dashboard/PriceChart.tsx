import { useState } from 'react'
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { MarketBar } from '../../types/market'

interface PriceChartProps {
  bars: MarketBar[]
  symbol: string
  currentPrice: number
  change24h: number
}

export function PriceChart({ bars, symbol, currentPrice, change24h }: PriceChartProps) {
  const [activeOverlay, setActiveOverlay] = useState<'NONE' | 'BB' | 'EMA' | 'RSI'>('BB')

  const formattedData = bars.map((bar) => ({
    ...bar,
    displayTime: new Date(bar.timestamp).toLocaleDateString([], {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
    }),
  }))

  const isPositive = change24h >= 0

  return (
    <div className="bg-[#111827] border border-gray-800 rounded-2xl p-6 shadow-xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-gray-800/80 gap-4">
        <div>
          <div className="flex items-center space-x-3">
            <span className="text-2xl font-extrabold text-white tracking-tight">{symbol}/USD</span>
            <span
              className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                isPositive
                  ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                  : 'bg-red-500/10 text-red-400 border border-red-500/20'
              }`}
            >
              {isPositive ? '+' : ''}
              {change24h.toFixed(2)}%
            </span>
          </div>
          <div className="text-3xl font-black text-white mt-1">
            ${currentPrice.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })}
          </div>
        </div>

        {/* Indicator Overlay Controls */}
        <div className="flex items-center space-x-1.5 bg-gray-900/90 p-1 rounded-xl border border-gray-800 self-start sm:self-auto">
          <button
            onClick={() => setActiveOverlay('BB')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              activeOverlay === 'BB'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            Bollinger
          </button>
          <button
            onClick={() => setActiveOverlay('EMA')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              activeOverlay === 'EMA'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            EMA (20/50)
          </button>
          <button
            onClick={() => setActiveOverlay('RSI')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              activeOverlay === 'RSI'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            RSI (14)
          </button>
          <button
            onClick={() => setActiveOverlay('NONE')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              activeOverlay === 'NONE'
                ? 'bg-gray-800 text-white'
                : 'text-gray-500 hover:text-white'
            }`}
          >
            Clean
          </button>
        </div>
      </div>

      {/* Main Chart Area */}
      <div className="h-80 w-full mt-6">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={formattedData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3B82F6" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#3B82F6" stopOpacity={0.0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" vertical={false} />
            <XAxis
              dataKey="displayTime"
              stroke="#6B7280"
              fontSize={11}
              tickLine={false}
              axisLine={false}
              minTickGap={40}
            />
            <YAxis
              domain={['auto', 'auto']}
              stroke="#6B7280"
              fontSize={11}
              tickLine={false}
              axisLine={false}
              tickFormatter={(val) => `$${val.toLocaleString()}`}
              orientation="right"
            />
            <Tooltip
              contentStyle={{
                backgroundColor: '#111827',
                borderColor: '#374151',
                borderRadius: '0.75rem',
                fontSize: '0.75rem',
                boxShadow: '0 10px 15px -3px rgba(0, 0, 0, 0.5)',
              }}
              formatter={(value: any, name: string) => [
                `$${Number(value).toFixed(2)}`,
                name.toUpperCase(),
              ]}
              labelStyle={{ color: '#9CA3AF' }}
            />

            {/* Base Price Fill */}
            <Area
              type="monotone"
              dataKey="close"
              stroke="#3B82F6"
              strokeWidth={2.5}
              fillOpacity={1}
              fill="url(#priceGradient)"
            />

            {/* Bollinger Bands Overlay */}
            {activeOverlay === 'BB' && (
              <>
                <Line
                  type="monotone"
                  dataKey="bb_upper"
                  stroke="#818CF8"
                  strokeWidth={1}
                  strokeDasharray="4 4"
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="bb_middle"
                  stroke="#9CA3AF"
                  strokeWidth={1}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="bb_lower"
                  stroke="#818CF8"
                  strokeWidth={1}
                  strokeDasharray="4 4"
                  dot={false}
                  isAnimationActive={false}
                />
              </>
            )}

            {/* EMA Overlay */}
            {activeOverlay === 'EMA' && (
              <>
                <Line
                  type="monotone"
                  dataKey="ema_20"
                  stroke="#10B981"
                  strokeWidth={1.5}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  type="monotone"
                  dataKey="ema_50"
                  stroke="#F59E0B"
                  strokeWidth={1.5}
                  dot={false}
                  isAnimationActive={false}
                />
              </>
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* Sub-chart: RSI Overlay */}
      {activeOverlay === 'RSI' && (
        <div className="h-28 w-full mt-4 pt-3 border-t border-gray-800">
          <div className="flex items-center justify-between text-xs text-gray-400 mb-1">
            <span>RSI (14) Momentum</span>
            <span className="font-mono text-blue-400">
              Latest: {bars[bars.length - 1]?.rsi_14?.toFixed(1) || 'N/A'}
            </span>
          </div>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={formattedData} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="2 2" stroke="#1F2937" vertical={false} />
              <YAxis domain={[0, 100]} ticks={[30, 50, 70]} stroke="#4B5563" fontSize={10} orientation="right" />
              <Line type="monotone" dataKey="rsi_14" stroke="#A78BFA" strokeWidth={1.5} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
