'use client'

import { useState } from 'react'
import { Building2, Thermometer, Wrench, Zap, Clock, TrendingUp, AlertCircle } from 'lucide-react'
import { formatPct, cn } from '@/lib/utils'
import { NXS_CAMPUS } from '@/types'

// Utilization grid: hours x facilities
const HOURS   = [6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21]
const FACILITIES_LIST = ['Large Dome', 'Smaller Dome', 'Soccer A', 'Soccer B', 'Hockey Rink', 'Health Center']

// Synthetic utilization data (0–1)
function utilPct(fac: string, hour: number): number {
  const base: Record<string, number> = {
    'Large Dome':    0.55, 'Smaller Dome': 0.48, 'Soccer A': 0.42,
    'Soccer B': 0.38, 'Hockey Rink': 0.51, 'Health Center': 0.35,
  }
  const peakHours: Record<string, number[]> = {
    'Large Dome':    [17,18,19,20,9,10],
    'Smaller Dome':  [17,18,19,20,10,11],
    'Soccer A':      [18,19,20,9,10,11],
    'Soccer B':      [18,19,20,9,10],
    'Hockey Rink':   [6,7,8,17,18,19],
    'Health Center': [7,8,9,10,17,18],
  }
  const b = base[fac] ?? 0.4
  const isPeak = (peakHours[fac] ?? []).includes(hour)
  const isEarly = hour < 8
  const noise = (Math.sin(hour * fac.length) * 0.15)
  return Math.min(1, Math.max(0, b + (isPeak ? 0.35 : 0) + (isEarly ? -0.15 : 0) + noise))
}

function utilizationColor(pct: number): string {
  if (pct >= 0.9) return 'bg-red-500'
  if (pct >= 0.75) return 'bg-amber-400'
  if (pct >= 0.5)  return 'bg-gold'
  if (pct >= 0.25) return 'bg-blue-500'
  return 'bg-surface-border'
}

const CAMPUS_BUILDINGS = [
  { name: 'Large Dome',       sqft: 171700, type: 'Artificial Turf', ffe: 1252, utilToday: 0.81, status: 'operational' },
  { name: 'Smaller Dome',     sqft: 36100,  type: 'Hardcourt',       ffe: 1286, utilToday: 0.68, status: 'operational' },
  { name: 'Health Center',    sqft: 15700,  type: 'Medical/Wellness', ffe: null, utilToday: 0.62, status: 'operational' },
  { name: 'Daycare/Office',   sqft: 12800,  type: 'Mixed Use',       ffe: 1280, utilToday: 0.55, status: 'operational' },
  { name: 'Dome Entry',       sqft: 3700,   type: 'Entry/Retail',    ffe: null, utilToday: 0.91, status: 'operational' },
  { name: 'Restroom/Shower',  sqft: 4600,   type: 'Support',         ffe: null, utilToday: 0.72, status: 'operational' },
  { name: 'Hotel (85 units)', sqft: null,   type: 'Hospitality',     ffe: 1240, utilToday: 0.71, status: 'operational' },
  { name: 'Apartments (40u)', sqft: null,   type: 'Residential',     ffe: 1240, utilToday: 0.85, status: 'operational' },
]

const MAINTENANCE_ALERTS = [
  { facility: 'Large Dome',    issue: 'HVAC filter replacement due',          priority: 'medium', days: 3  },
  { facility: 'Smaller Dome', issue: 'Court resurfacing — left wing',         priority: 'high',   days: 7  },
  { facility: 'Hockey Rink',  issue: 'Ice resurfacer compressor inspection',  priority: 'low',    days: 14 },
  { facility: 'Health Center',issue: 'AED battery replacement',               priority: 'high',   days: 2  },
]

type FacView = 'heatmap' | 'buildings' | 'maintenance' | 'energy'

export default function FacilitiesPage() {
  const [view, setView] = useState<FacView>('heatmap')
  const [selectedFac, setSelectedFac] = useState<string | null>(null)

  const tabs = [
    { id: 'heatmap'     as FacView, label: 'Utilization',  icon: TrendingUp   },
    { id: 'buildings'   as FacView, label: 'Buildings',    icon: Building2    },
    { id: 'maintenance' as FacView, label: 'Maintenance',  icon: Wrench       },
    { id: 'energy'      as FacView, label: 'Energy',       icon: Zap          },
  ]

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="font-display text-3xl tracking-wide text-white">Facilities</h1>
          <p className="text-sm text-surface-muted mt-0.5">
            {NXS_CAMPUS.total_indoor.toLocaleString()} sq ft indoor · 1,656 parking stalls · ISG April 2026
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span className="text-xs text-emerald-400">All systems operational</span>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-border">
        {tabs.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setView(id)}
            className={cn('flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 -mb-px transition-colors',
              view === id ? 'border-gold text-gold' : 'border-transparent text-surface-muted hover:text-white'
            )}>
            <Icon size={13} />{label}
          </button>
        ))}
      </div>

      {/* ── Heatmap ──────────────────────────────────────────────────────── */}
      {view === 'heatmap' && (
        <div className="space-y-4 animate-slide-up">
          <div className="card p-5 overflow-x-auto scrollbar-none">
            <div className="flex items-center justify-between mb-4">
              <p className="font-semibold text-white">Utilization Heatmap — Today</p>
              <div className="flex items-center gap-3 text-xs text-surface-muted">
                <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-surface-border inline-block" /> Empty</span>
                <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-blue-500 inline-block" /> Low</span>
                <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-gold inline-block" /> Moderate</span>
                <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-amber-400 inline-block" /> High</span>
                <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-red-500 inline-block" /> Peak</span>
              </div>
            </div>
            <div className="min-w-max">
              {/* Hour header */}
              <div className="flex gap-0.5 mb-1 ml-[120px]">
                {HOURS.map(h => (
                  <div key={h} className="w-10 text-center text-[10px] text-surface-muted font-mono">
                    {h < 12 ? `${h}a` : h === 12 ? '12p' : `${h-12}p`}
                  </div>
                ))}
              </div>
              {/* Rows */}
              {FACILITIES_LIST.map(fac => (
                <div key={fac} className="flex items-center gap-0.5 mb-1">
                  <div className="w-[120px] text-xs text-surface-muted truncate pr-2 text-right">{fac}</div>
                  {HOURS.map(h => {
                    const pct = utilPct(fac, h)
                    return (
                      <div key={h}
                        title={`${fac} ${h}:00 — ${Math.round(pct*100)}% utilized`}
                        className={cn('w-10 h-8 rounded-sm cursor-pointer transition-all hover:opacity-80 hover:scale-105 flex items-center justify-center', utilizationColor(pct))}
                        onClick={() => setSelectedFac(`${fac}-${h}`)}
                      >
                        <span className="text-[9px] font-mono text-white/70">{Math.round(pct*100)}</span>
                      </div>
                    )
                  })}
                </div>
              ))}
            </div>
          </div>

          {/* Daily summary */}
          <div className="grid grid-cols-3 lg:grid-cols-6 gap-3">
            {FACILITIES_LIST.map(fac => {
              const avgUtil = HOURS.reduce((s, h) => s + utilPct(fac, h), 0) / HOURS.length
              return (
                <div key={fac} className="card p-3 text-center">
                  <p className="text-[10px] text-surface-muted truncate">{fac}</p>
                  <p className={cn('text-lg font-mono font-bold mt-1',
                    avgUtil >= 0.75 ? 'text-amber-400' : avgUtil >= 0.5 ? 'text-gold' : 'text-white'
                  )}>{formatPct(avgUtil)}</p>
                  <p className="text-[10px] text-surface-muted">avg today</p>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* ── Buildings ──────────────────────────────────────────────────────── */}
      {view === 'buildings' && (
        <div className="space-y-3 animate-slide-up">
          {CAMPUS_BUILDINGS.map(b => (
            <div key={b.name} className="card p-4 flex items-center gap-4">
              <div className="w-10 h-10 rounded-xl bg-gold/10 border border-gold/20 flex items-center justify-center flex-shrink-0">
                <Building2 size={16} className="text-gold" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-white">{b.name}</p>
                <div className="flex items-center gap-3 mt-0.5 text-xs text-surface-muted">
                  {b.sqft && <span>{b.sqft.toLocaleString()} sq ft</span>}
                  <span>{b.type}</span>
                  {b.ffe && <span>FFE {b.ffe}</span>}
                </div>
              </div>
              <div className="text-right flex-shrink-0">
                <p className={cn('font-mono font-bold',
                  b.utilToday >= 0.8 ? 'text-amber-400' : b.utilToday >= 0.6 ? 'text-gold' : 'text-white'
                )}>{formatPct(b.utilToday)}</p>
                <p className="text-xs text-surface-muted">today</p>
              </div>
              <div className="w-24">
                <div className="h-2 bg-surface-border rounded-full overflow-hidden">
                  <div className={cn('h-full rounded-full transition-all duration-700',
                    b.utilToday >= 0.8 ? 'bg-amber-400' : b.utilToday >= 0.6 ? 'bg-gold' : 'bg-blue-500'
                  )} style={{ width: `${b.utilToday * 100}%` }} />
                </div>
              </div>
            </div>
          ))}
          <div className="card p-4 flex gap-3 border-gold/20">
            <TrendingUp size={13} className="text-gold flex-shrink-0 mt-0.5" />
            <div className="text-xs text-surface-muted">
              <span className="text-white font-semibold">Total Indoor: </span>
              {NXS_CAMPUS.total_indoor.toLocaleString()} sq ft across 7 buildings.
              Hotel (85 units) + Apartments (40 units) fully operational.
              1,656 parking stalls per ISG April 2026 plan.
            </div>
          </div>
        </div>
      )}

      {/* ── Maintenance ────────────────────────────────────────────────────── */}
      {view === 'maintenance' && (
        <div className="space-y-3 animate-slide-up">
          {MAINTENANCE_ALERTS.map(a => (
            <div key={a.issue} className={cn('card p-4 flex items-start gap-4 border',
              a.priority === 'high' ? 'border-red-500/30' : a.priority === 'medium' ? 'border-amber-400/30' : 'border-surface-border'
            )}>
              <AlertCircle size={16} className={cn('flex-shrink-0 mt-0.5',
                a.priority === 'high' ? 'text-red-400' : a.priority === 'medium' ? 'text-amber-400' : 'text-surface-muted'
              )} />
              <div className="flex-1 min-w-0">
                <p className="font-medium text-white text-sm">{a.issue}</p>
                <p className="text-xs text-surface-muted mt-0.5">{a.facility}</p>
              </div>
              <div className="text-right flex-shrink-0">
                <span className={cn('badge text-[10px] capitalize',
                  a.priority === 'high' ? 'badge-red' : a.priority === 'medium' ? 'badge-yellow' : 'badge-muted'
                )}>{a.priority}</span>
                <p className="text-xs text-surface-muted mt-1">Due in {a.days}d</p>
              </div>
            </div>
          ))}
          <div className="card p-4">
            <p className="font-semibold text-white mb-3 text-sm">Upcoming Scheduled Maintenance</p>
            {[
              { item: 'Turf surface inspection — Large Dome', date: '2025-05-01' },
              { item: 'HVAC full service — all buildings',    date: '2025-05-15' },
              { item: 'Parking lot line repainting',          date: '2025-05-20' },
            ].map(m => (
              <div key={m.item} className="flex justify-between py-2 border-b border-surface-border last:border-0 text-xs">
                <span className="text-white">{m.item}</span>
                <span className="font-mono text-surface-muted">{m.date}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Energy ─────────────────────────────────────────────────────────── */}
      {view === 'energy' && (
        <div className="space-y-4 animate-slide-up">
          <div className="grid grid-cols-3 gap-4">
            {[
              { label: 'Energy Cost MTD',   value: '$42,800',  sub: '↓8% vs last month' },
              { label: 'Peak Demand',       value: '1.2 MW',   sub: 'Large Dome climate control' },
              { label: 'Carbon Footprint',  value: '18.4 t',   sub: 'CO₂ this month' },
            ].map(({ label, value, sub }) => (
              <div key={label} className="card p-4 text-center">
                <Zap size={16} className="text-gold mx-auto mb-2" />
                <p className="font-mono text-xl font-bold text-white">{value}</p>
                <p className="text-xs font-medium text-white mt-0.5">{label}</p>
                <p className="text-xs text-surface-muted">{sub}</p>
              </div>
            ))}
          </div>
          <div className="card p-4">
            <p className="font-semibold text-white mb-3">Energy by Zone</p>
            {[
              { zone: 'Large Dome — Climate Control',  kw: 820, pct: 0.68 },
              { zone: 'Smaller Dome — HVAC',           kw: 180, pct: 0.15 },
              { zone: 'Health Center',                 kw: 95,  pct: 0.08 },
              { zone: 'Hotel + Apartments',            kw: 65,  pct: 0.05 },
              { zone: 'Outdoor Lighting',              kw: 42,  pct: 0.03 },
            ].map(z => (
              <div key={z.zone} className="py-2.5 border-b border-surface-border last:border-0">
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="text-white">{z.zone}</span>
                  <span className="font-mono text-surface-muted">{z.kw} kW</span>
                </div>
                <div className="h-1.5 bg-surface-border rounded-full overflow-hidden">
                  <div className="h-full bg-gold/60 rounded-full" style={{ width: `${z.pct*100}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
