'use client'

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Cloud, Wind, Droplets, Thermometer, Brain, Zap,
  AlertTriangle, CheckCircle, XCircle, RefreshCw,
  TrendingUp, Calendar, MapPin, Shield, Eye,
  ArrowUp, ArrowDown,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'

// ── Types ─────────────────────────────────────────────────────────────────────

interface CurrentConditions {
  timestamp: string
  temp_f: number
  feels_like_f: number
  condition: string
  condition_type: string
  emoji: string
  wind_mph: number
  wind_direction: string
  precip_today_in: number
  visibility_ok: boolean
  outdoor_status: { status: string; color: string; label: string; reason: string }
  indoor_surge:   { multiplier: number; level: string; label: string }
}

interface DailyForecast {
  date: string; day_of_week: string
  temp_high_f: number; temp_low_f: number; precip_in: number
  condition: string; condition_type: string; emoji: string
  outdoor_status: { status: string; color: string; label: string }
  indoor_surge:   { multiplier: number; level: string; label: string }
  event_risk: string
}

interface EventAlert {
  event_id: string; event_name: string; event_date: string; event_type: string
  risk_level: string; forecast_summary: string; recommended_action: string
}

interface DemandDay {
  date: string; day_of_week: string
  indoor_surge_pct: number; surge_level: string
  prime_time_pressure: string; recommended_pricing_adj: number
}

interface AIBrief {
  generated_at: string; current: string
  summary: string; outdoor_advisory: string; indoor_demand: string
  event_alerts: string[]; pricing_signal: string
  tourism_note: string; seven_day_outlook: string
}

// ── API ───────────────────────────────────────────────────────────────────────

const wx = {
  current:  () => api.get<CurrentConditions>('/api/weather/current').then(r => r.data),
  forecast: () => api.get<DailyForecast[]>('/api/weather/forecast').then(r => r.data),
  alerts:   () => api.get<EventAlert[]>('/api/weather/alerts').then(r => r.data),
  demand:   () => api.get<DemandDay[]>('/api/weather/demand').then(r => r.data),
  brief:    () => api.get<AIBrief>('/api/weather/ai-brief').then(r => r.data),
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const FIELD_COLORS = {
  green:  'text-green-400 bg-green-400/10 border-green-400/20',
  yellow: 'text-yellow-400 bg-yellow-400/10 border-yellow-400/20',
  red:    'text-red-400 bg-red-400/10 border-red-400/20',
}

const RISK_CONFIG = {
  low:      { color: 'text-green-400',  bg: 'bg-green-400/10  border-green-400/20',  icon: CheckCircle  },
  medium:   { color: 'text-yellow-400', bg: 'bg-yellow-400/10 border-yellow-400/20', icon: AlertTriangle },
  high:     { color: 'text-orange-400', bg: 'bg-orange-400/10 border-orange-400/20', icon: AlertTriangle },
  critical: { color: 'text-red-400',    bg: 'bg-red-400/10    border-red-400/20',    icon: XCircle      },
}

const SURGE_BAR = {
  none:   'bg-surface-muted',
  low:    'bg-blue-400',
  medium: 'bg-gold',
  high:   'bg-orange-400',
}

function fmtDate(d: string) {
  return new Date(d + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

// ── Current Conditions Card ───────────────────────────────────────────────────

function CurrentCard({ data }: { data: CurrentConditions }) {
  const fieldCls = FIELD_COLORS[data.outdoor_status.color as keyof typeof FIELD_COLORS] || FIELD_COLORS.green
  const surgeHigh = data.indoor_surge.level === 'high' || data.indoor_surge.level === 'medium'

  return (
    <div className="card p-6">
      {/* Hero row */}
      <div className="flex items-start justify-between mb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <MapPin size={13} className="text-surface-muted" />
            <span className="text-xs text-surface-muted">NXS National Complex · Proctor, MN</span>
          </div>
          <div className="flex items-end gap-3">
            <span className="text-7xl leading-none">{data.emoji}</span>
            <div>
              <p className="text-6xl font-bold text-white tabular-nums leading-none">{Math.round(data.temp_f)}°</p>
              <p className="text-sm text-surface-muted mt-1">Feels {Math.round(data.feels_like_f)}°F</p>
            </div>
          </div>
          <p className="text-xl font-semibold text-white mt-2">{data.condition}</p>
        </div>

        {/* Right stats */}
        <div className="grid grid-cols-1 gap-3 text-right">
          <div>
            <p className="text-xs text-surface-muted">Wind</p>
            <p className="text-sm font-medium text-white">{data.wind_mph} mph {data.wind_direction}</p>
          </div>
          <div>
            <p className="text-xs text-surface-muted">Precip Today</p>
            <p className="text-sm font-medium text-white">{data.precip_today_in.toFixed(2)}"</p>
          </div>
          <div>
            <p className="text-xs text-surface-muted">Visibility</p>
            <p className={cn('text-sm font-medium', data.visibility_ok ? 'text-green-400' : 'text-yellow-400')}>
              {data.visibility_ok ? 'Clear' : 'Reduced'}
            </p>
          </div>
        </div>
      </div>

      {/* Status pills */}
      <div className="grid grid-cols-2 gap-3">
        <div className={cn('rounded-xl border p-3', fieldCls)}>
          <div className="flex items-center gap-2 mb-1">
            <Shield size={13} />
            <span className="text-xs font-semibold uppercase tracking-wide">Outdoor Fields</span>
          </div>
          <p className="font-bold text-sm">{data.outdoor_status.label}</p>
          <p className="text-xs opacity-80 mt-0.5 leading-snug">{data.outdoor_status.reason}</p>
        </div>

        <div className={cn('rounded-xl border p-3', surgeHigh ? 'text-gold bg-gold/10 border-gold/20' : 'text-surface-muted bg-navy-500 border-surface-border')}>
          <div className="flex items-center gap-2 mb-1">
            <TrendingUp size={13} />
            <span className="text-xs font-semibold uppercase tracking-wide">Indoor Demand</span>
          </div>
          <p className="font-bold text-sm">{data.indoor_surge.label}</p>
          <p className="text-xs opacity-80 mt-0.5">×{data.indoor_surge.multiplier.toFixed(2)} vs baseline</p>
        </div>
      </div>
    </div>
  )
}

// ── 7-Day Forecast Strip ──────────────────────────────────────────────────────

function ForecastStrip({ days }: { days: DailyForecast[] }) {
  const [selected, setSelected] = useState<number | null>(null)
  const sel = selected !== null ? days[selected] : null

  return (
    <div className="card overflow-hidden">
      <div className="px-5 py-3 border-b border-surface-border flex items-center gap-2">
        <Calendar size={14} className="text-gold" />
        <h3 className="text-sm font-semibold text-white">7-Day Forecast</h3>
      </div>

      {/* Day chips */}
      <div className="grid grid-cols-7 divide-x divide-surface-border">
        {days.map((day, i) => {
          const isToday = i === 0
          const riskCls = {
            low: '', medium: 'bg-yellow-400/5', high: 'bg-orange-400/5', critical: 'bg-red-400/5'
          }[day.event_risk] || ''

          return (
            <button
              key={day.date}
              onClick={() => setSelected(selected === i ? null : i)}
              className={cn(
                'p-3 flex flex-col items-center gap-1.5 transition-colors hover:bg-surface text-center',
                riskCls,
                selected === i && 'bg-surface ring-1 ring-inset ring-gold/30'
              )}
            >
              <span className={cn('text-xs font-semibold', isToday ? 'text-gold' : 'text-surface-muted')}>
                {isToday ? 'Today' : day.day_of_week.slice(0, 3)}
              </span>
              <span className="text-2xl">{day.emoji}</span>
              <div className="flex items-center gap-1">
                <span className="text-xs font-bold text-white">{Math.round(day.temp_high_f)}°</span>
                <span className="text-xs text-surface-muted">{Math.round(day.temp_low_f)}°</span>
              </div>
              {day.precip_in > 0.01 && (
                <span className="text-xs text-blue-400 flex items-center gap-0.5">
                  <Droplets size={9} />{day.precip_in.toFixed(2)}"
                </span>
              )}
              {/* Risk dot */}
              {day.event_risk !== 'low' && (
                <span className={cn('w-1.5 h-1.5 rounded-full', {
                  medium: 'bg-yellow-400', high: 'bg-orange-400', critical: 'bg-red-400'
                }[day.event_risk] || '')} />
              )}
            </button>
          )
        })}
      </div>

      {/* Expanded detail */}
      {sel && (
        <div className="px-5 py-4 border-t border-surface-border bg-navy-500/50 animate-slide-up">
          <div className="flex items-center justify-between mb-3">
            <p className="text-sm font-semibold text-white">{sel.day_of_week}, {fmtDate(sel.date)}</p>
            <span className={cn('text-xs font-medium px-2 py-0.5 rounded-full border',
              RISK_CONFIG[sel.event_risk as keyof typeof RISK_CONFIG]?.bg || '')}>
              {sel.event_risk} event risk
            </span>
          </div>
          <div className="grid grid-cols-3 gap-4 text-sm">
            <div>
              <p className="text-xs text-surface-muted mb-1">Outdoor Fields</p>
              <p className={cn('font-semibold', {
                green: 'text-green-400', yellow: 'text-yellow-400', red: 'text-red-400'
              }[sel.outdoor_status.color] || 'text-white')}>
                {sel.outdoor_status.label}
              </p>
            </div>
            <div>
              <p className="text-xs text-surface-muted mb-1">Indoor Surge</p>
              <p className={cn('font-semibold', sel.indoor_surge.level === 'none' ? 'text-surface-muted' : 'text-gold')}>
                {sel.indoor_surge.label}
              </p>
            </div>
            <div>
              <p className="text-xs text-surface-muted mb-1">Wind</p>
              <p className="font-semibold text-white">{sel.condition}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

// ── AI Brief Panel ────────────────────────────────────────────────────────────

function AIBriefPanel() {
  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: ['weather-brief'],
    queryFn: wx.brief,
    staleTime: 30 * 60 * 1000, // 30 min
    retry: false,
  })

  const sections = data ? [
    { label: 'Outdoor Advisory',   icon: Shield,     text: data.outdoor_advisory,    color: 'text-blue-400'  },
    { label: 'Indoor Demand',      icon: TrendingUp,  text: data.indoor_demand,       color: 'text-gold'      },
    { label: 'Pricing Signal',     icon: Zap,         text: data.pricing_signal,      color: 'text-green-400' },
    { label: 'Tourism Impact',     icon: MapPin,      text: data.tourism_note,        color: 'text-purple-400'},
    { label: '7-Day Outlook',      icon: Calendar,    text: data.seven_day_outlook,   color: 'text-surface-muted' },
  ] : []

  return (
    <div className="card overflow-hidden">
      <div className="px-5 py-3 border-b border-surface-border flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Brain size={15} className="text-gold" />
          <h3 className="text-sm font-semibold text-white">AI Facility Brief</h3>
          <span className="text-xs px-2 py-0.5 rounded-full bg-gold/10 text-gold font-medium">Claude</span>
        </div>
        <button onClick={() => refetch()} disabled={isFetching}
          className="btn-ghost p-1.5 text-xs gap-1">
          <RefreshCw size={12} className={isFetching ? 'animate-spin' : ''} />
          {isFetching ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      <div className="p-5">
        {isLoading && (
          <div className="flex items-center justify-center py-10 gap-3 text-surface-muted">
            <Brain size={20} className="animate-pulse text-gold" />
            <span className="text-sm">Claude analyzing weather impact...</span>
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2 text-red-400 text-sm py-4">
            <AlertTriangle size={15} />
            <span>Failed to load AI brief. Refresh to retry.</span>
          </div>
        )}

        {data && (
          <div className="space-y-5">
            {/* Summary hero */}
            <div className="p-4 rounded-xl bg-gold/5 border border-gold/15">
              <p className="text-sm text-white leading-relaxed">{data.summary}</p>
              <p className="text-xs text-surface-muted mt-2">
                Generated {new Date(data.generated_at).toLocaleTimeString()} · {data.current}
              </p>
            </div>

            {/* Inline event alerts from AI */}
            {data.event_alerts.length > 0 && (
              <div className="space-y-2">
                {data.event_alerts.map((alert, i) => (
                  <div key={i} className="flex items-start gap-2.5 p-3 rounded-lg bg-orange-400/5 border border-orange-400/20">
                    <AlertTriangle size={13} className="text-orange-400 flex-shrink-0 mt-0.5" />
                    <p className="text-xs text-white/90">{alert}</p>
                  </div>
                ))}
              </div>
            )}

            {/* Detail sections */}
            <div className="grid grid-cols-1 gap-3">
              {sections.map(({ label, icon: Icon, text, color }) => (
                <div key={label} className="flex gap-3">
                  <div className="w-7 flex-shrink-0 flex items-start justify-center pt-0.5">
                    <Icon size={14} className={color} />
                  </div>
                  <div>
                    <p className={cn('text-xs font-semibold uppercase tracking-wide mb-0.5', color)}>{label}</p>
                    <p className="text-sm text-white/85 leading-relaxed">{text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

// ── Event Alerts Panel ────────────────────────────────────────────────────────

function EventAlertsPanel({ alerts }: { alerts: EventAlert[] }) {
  if (alerts.length === 0) {
    return (
      <div className="card p-6 flex flex-col items-center justify-center gap-2 text-surface-muted">
        <CheckCircle size={28} className="text-green-400/60" />
        <p className="text-sm font-medium text-white">All Clear</p>
        <p className="text-xs">No weather concerns for upcoming events</p>
      </div>
    )
  }

  return (
    <div className="card overflow-hidden">
      <div className="px-5 py-3 border-b border-surface-border flex items-center justify-between">
        <div className="flex items-center gap-2">
          <AlertTriangle size={14} className="text-orange-400" />
          <h3 className="text-sm font-semibold text-white">Event Weather Alerts</h3>
        </div>
        <span className="text-xs px-2 py-0.5 rounded-full bg-orange-400/10 text-orange-400 font-medium">
          {alerts.filter(a => a.risk_level !== 'low').length} active
        </span>
      </div>
      <div className="divide-y divide-surface-border max-h-96 overflow-y-auto">
        {alerts.map(alert => {
          const cfg = RISK_CONFIG[alert.risk_level as keyof typeof RISK_CONFIG] || RISK_CONFIG.low
          const Icon = cfg.icon
          return (
            <div key={alert.event_id} className="p-4">
              <div className="flex items-start gap-3">
                <Icon size={15} className={cn(cfg.color, 'flex-shrink-0 mt-0.5')} />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <p className="text-sm font-semibold text-white truncate">{alert.event_name}</p>
                    <span className={cn('text-xs font-medium px-2 py-0.5 rounded-full border flex-shrink-0', cfg.bg, cfg.color)}>
                      {alert.risk_level}
                    </span>
                  </div>
                  <p className="text-xs text-surface-muted mb-1.5">
                    {alert.event_type === 'tournament' ? '🏆' : '📅'} {fmtDate(alert.event_date)} · {alert.forecast_summary}
                  </p>
                  <p className="text-xs text-white/75 leading-relaxed">{alert.recommended_action}</p>
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ── Indoor Demand Chart ───────────────────────────────────────────────────────

function DemandChart({ days }: { days: DemandDay[] }) {
  const maxSurge = Math.max(...days.map(d => d.indoor_surge_pct), 30)

  return (
    <div className="card overflow-hidden">
      <div className="px-5 py-3 border-b border-surface-border flex items-center gap-2">
        <TrendingUp size={14} className="text-gold" />
        <h3 className="text-sm font-semibold text-white">Indoor Demand Forecast</h3>
        <span className="text-xs text-surface-muted ml-auto">vs. baseline</span>
      </div>
      <div className="p-5 space-y-3">
        {days.map(day => {
          const barWidth = Math.min(100, (day.indoor_surge_pct / maxSurge) * 100)
          const barColor = SURGE_BAR[day.surge_level as keyof typeof SURGE_BAR] || SURGE_BAR.none
          const isToday  = day.date === new Date().toISOString().split('T')[0]

          return (
            <div key={day.date} className="flex items-center gap-3">
              <div className="w-20 flex-shrink-0">
                <p className={cn('text-xs font-medium', isToday ? 'text-gold' : 'text-white')}>
                  {isToday ? 'Today' : day.day_of_week.slice(0, 3)}
                </p>
                <p className="text-xs text-surface-muted">{fmtDate(day.date)}</p>
              </div>
              <div className="flex-1 h-7 bg-navy-500 rounded-lg overflow-hidden relative">
                <div
                  className={cn('h-full rounded-lg transition-all duration-700', barColor, day.surge_level === 'none' && 'opacity-30')}
                  style={{ width: `${Math.max(barWidth, 4)}%` }}
                />
                {day.indoor_surge_pct > 0 && (
                  <span className="absolute right-2 top-1/2 -translate-y-1/2 text-xs font-bold text-white">
                    +{day.indoor_surge_pct.toFixed(0)}%
                  </span>
                )}
              </div>
              <div className="w-20 flex-shrink-0 text-right">
                <p className={cn('text-xs font-medium', day.recommended_pricing_adj > 1.1 ? 'text-gold' : 'text-surface-muted')}>
                  {day.recommended_pricing_adj > 1.0 ? `×${day.recommended_pricing_adj.toFixed(2)}` : 'Std'}
                </p>
                <p className="text-xs text-surface-muted">pricing</p>
              </div>
            </div>
          )
        })}
      </div>
      <div className="px-5 pb-4 flex items-center gap-4 text-xs text-surface-muted border-t border-surface-border pt-3">
        {[['bg-surface-muted', 'Normal'], ['bg-blue-400', 'Low'], ['bg-gold', 'Moderate'], ['bg-orange-400', 'High']].map(([cls, label]) => (
          <div key={label} className="flex items-center gap-1.5">
            <div className={cn('w-2.5 h-2.5 rounded-sm', cls)} />
            {label}
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function WeatherAIPage() {
  const { data: current,  isLoading: loadingCurrent,  refetch: refetchAll } = useQuery({ queryKey: ['wx-current'],  queryFn: wx.current,  refetchInterval: 5 * 60 * 1000 })
  const { data: forecast, isLoading: loadingForecast }                       = useQuery({ queryKey: ['wx-forecast'], queryFn: wx.forecast, staleTime: 30 * 60 * 1000 })
  const { data: alerts,   isLoading: loadingAlerts  }                        = useQuery({ queryKey: ['wx-alerts'],   queryFn: wx.alerts,   staleTime: 15 * 60 * 1000 })
  const { data: demand,   isLoading: loadingDemand  }                        = useQuery({ queryKey: ['wx-demand'],   queryFn: wx.demand,   staleTime: 30 * 60 * 1000 })

  const loading = loadingCurrent || loadingForecast

  return (
    <div className="flex flex-col min-h-full">
      {/* Header */}
      <div className="px-6 pt-6 pb-4 border-b border-surface-border">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2">
              <Cloud size={22} className="text-blue-400" />
              Weather AI
            </h1>
            <p className="text-sm text-surface-muted mt-0.5">
              Live conditions · Field status · Indoor surge · AI facility intelligence
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5 text-xs text-surface-muted">
              <div className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
              Open-Meteo · Auto-refresh 5m
            </div>
            <button className="btn-secondary text-xs gap-1.5" onClick={() => refetchAll()}>
              <RefreshCw size={12} /> Refresh
            </button>
          </div>
        </div>
      </div>

      {/* Body */}
      <div className="flex-1 p-6">
        {loading ? (
          <div className="flex items-center justify-center py-24 gap-3 text-surface-muted">
            <Cloud size={24} className="animate-pulse text-blue-400" />
            <span>Loading weather data...</span>
          </div>
        ) : (
          <div className="grid grid-cols-12 gap-5">
            {/* Left col — current + forecast */}
            <div className="col-span-12 lg:col-span-5 space-y-5">
              {current && <CurrentCard data={current} />}
              {forecast && <ForecastStrip days={forecast} />}
            </div>

            {/* Right col — AI brief + alerts + demand */}
            <div className="col-span-12 lg:col-span-7 space-y-5">
              <AIBriefPanel />
              {alerts !== undefined && <EventAlertsPanel alerts={alerts} />}
              {demand && <DemandChart days={demand} />}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
