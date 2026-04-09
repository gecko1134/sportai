'use client'

import { useState } from 'react'
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer,
  ReferenceLine, ComposedChart, Line,
} from 'recharts'
import {
  TrendingUp, Shield, DollarSign, Building2, Lock,
  FileText, Download, ChevronRight, Info, Star,
} from 'lucide-react'
import { formatCurrency, formatNumber, cn } from '@/lib/utils'
import { NXS_CAMPUS } from '@/types'
import { useDashboardStream } from '@/lib/useRealtime'

// ── Financial model ───────────────────────────────────────────────────────────
const PROJECTIONS = [
  { year: 'Y1', revenue: 16968000, ebitda: 5424960,  margin: 0.32, dscr: 2.16, ev: 65099520,   debt_service: 2511556 },
  { year: 'Y2', revenue: 24240000, ebitda: 9696000,  margin: 0.40, dscr: 3.88, ev: 116352000,  debt_service: 2499485 },
  { year: 'Y3', revenue: 28080000, ebitda: 12635600, margin: 0.45, dscr: 5.05, ev: 151627200,  debt_service: 2502099 },
  { year: 'Y4', revenue: 30888000, ebitda: 15135120, margin: 0.49, dscr: 6.05, ev: 181621440,  debt_service: 2501672 },
  { year: 'Y5', revenue: 35640000, ebitda: 17284800, margin: 0.485,dscr: 6.19, ev: 207417600,  debt_service: 2791567 },
]

const MONTHLY_ACTUALS = [
  { month: 'Jul 24', revenue: 1241000, ebitda: 396800  },
  { month: 'Aug',    revenue: 1380000, ebitda: 441600  },
  { month: 'Sep',    revenue: 1289000, ebitda: 412480  },
  { month: 'Oct',    revenue: 1518000, ebitda: 485760  },
  { month: 'Nov',    revenue: 1482000, ebitda: 473440  },
  { month: 'Dec',    revenue: 1612000, ebitda: 515840  },
  { month: 'Jan 25', revenue: 1391000, ebitda: 444800  },
  { month: 'Feb',    revenue: 1556000, ebitda: 497920  },
  { month: 'Mar',    revenue: 1719000, ebitda: 549840  },
  { month: 'Apr',    revenue: null,    ebitda: null     },
]

const CAPITAL_STACK = [
  { tranche: 'Senior Loan',    amount: 7500000,  rate: '6.50%', maturity: '2031', status: 'Active',  lender: 'U.S. Bank' },
  { tranche: 'Mezz Layer',     amount: 9000000,  rate: '9.00%', maturity: '2031', status: 'Active',  lender: 'Private Credit' },
  { tranche: 'Core Equity',    amount: 28500000, rate: 'Equity', maturity: '—',   status: 'Funded',  lender: 'Investor Group' },
  { tranche: 'AVRI Bonds',     amount: 30000000, rate: '4.75%', maturity: '2055', status: 'Pending', lender: 'Conduit Issuer' },
]

const MILESTONES = [
  { label: 'Anchor Tenant LOI',   detail: 'Aspirus / Essentia Health',  status: 'in_progress', date: 'Q2 2025' },
  { label: 'Naming Rights LOI',   detail: '$2,000,000/year title partner', status: 'in_progress', date: 'Q2 2025' },
  { label: 'AVRI Commitment',     detail: '$30M public funding tranche', status: 'pending',     date: 'Q2 2025' },
  { label: 'ISG Construction Docs', detail: 'GMP and bid package',      status: 'completed',   date: 'Apr 2026' },
  { label: 'City of Proctor P3',  detail: 'Land/bond resolution',        status: 'in_progress', date: 'Q3 2025' },
  { label: 'Financial Close',     detail: 'All tranches funded',         status: 'pending',     date: 'Q4 2025' },
  { label: 'Groundbreaking',      detail: 'Construction start',          status: 'pending',     date: 'Q1 2026' },
  { label: 'Phase 1 Opening',     detail: 'Large Dome operational',      status: 'pending',     date: 'Q4 2026' },
]

type InvestorView = 'overview' | 'model' | 'capital' | 'milestones' | 'documents'

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-surface border border-surface-border rounded-lg p-3 shadow-card text-xs">
      <p className="font-semibold text-white mb-2">{label}</p>
      {payload.map((p: any) => p.value != null && (
        <div key={p.dataKey} className="flex items-center gap-2 mb-0.5">
          <div className="w-2 h-2 rounded-full" style={{ background: p.color }} />
          <span className="text-surface-muted capitalize">{p.name}:</span>
          <span className="text-white font-mono">
            {p.name === 'dscr' ? `${p.value}×` :
             p.name === 'margin' ? `${(p.value * 100).toFixed(0)}%` :
             formatCurrency(p.value, true)}
          </span>
        </div>
      ))}
    </div>
  )
}

export default function InvestorPage() {
  const [view, setView] = useState<InvestorView>('overview')
  const { data: liveStats } = useDashboardStream({ enabled: view === 'overview' })

  const tabs = [
    { id: 'overview'   as InvestorView, label: 'Overview',    icon: TrendingUp },
    { id: 'model'      as InvestorView, label: 'Financial Model', icon: DollarSign },
    { id: 'capital'    as InvestorView, label: 'Capital Stack',   icon: Building2  },
    { id: 'milestones' as InvestorView, label: 'Milestones',  icon: Star       },
    { id: 'documents'  as InvestorView, label: 'Documents',   icon: FileText   },
  ]

  return (
    <div className="space-y-6 animate-fade-in">

      {/* Header */}
      <div className="flex items-start justify-between flex-wrap gap-3">
        <div>
          <h1 className="font-display text-3xl tracking-wide text-white">Investor Portal</h1>
          <p className="text-sm text-surface-muted mt-0.5">
            NXS Development LLC · 704 Kirkus Street, Proctor, MN · ISG #24688001
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Lock size={12} className="text-gold" />
          <span className="text-xs text-surface-muted">Investor-restricted access</span>
          {liveStats && (
            <div className="flex items-center gap-1.5 ml-3">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              <span className="text-xs text-emerald-400 font-mono">Live</span>
            </div>
          )}
        </div>
      </div>

      {/* Live stats bar */}
      {liveStats && (
        <div className="card p-3 flex flex-wrap gap-6 text-xs animate-slide-up">
          <span className="section-label">Live</span>
          {[
            ['Revenue MTD',      formatCurrency(liveStats.revenue_mtd, true)],
            ['Bookings Today',   liveStats.bookings_today.toString()],
            ['Active Members',   formatNumber(liveStats.active_members)],
            ['Avg Utilization',  `${(liveStats.utilization_avg * 100).toFixed(0)}%`],
          ].map(([l, v]) => (
            <div key={l} className="flex items-center gap-1.5">
              <span className="text-surface-muted">{l}:</span>
              <span className="font-mono font-semibold text-gold">{v}</span>
            </div>
          ))}
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-surface-border overflow-x-auto scrollbar-none">
        {tabs.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setView(id)}
            className={cn('flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 -mb-px transition-colors whitespace-nowrap',
              view === id ? 'border-gold text-gold' : 'border-transparent text-surface-muted hover:text-white'
            )}>
            <Icon size={13} />{label}
          </button>
        ))}
      </div>

      {/* ── Overview ──────────────────────────────────────────────────────── */}
      {view === 'overview' && (
        <div className="space-y-4 animate-slide-up">
          {/* Headline KPIs */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: 'Total Capitalization', value: '~$75M',   sub: '~$45M private + up to $30M AVRI' },
              { label: 'Year 5 Revenue',       value: '$35.64M', sub: 'Fully stabilized campus' },
              { label: 'Year 5 EBITDA',        value: '$17.28M', sub: '48.5% margin' },
              { label: 'Enterprise Value',     value: '~$207M',  sub: '12× EBITDA Year 5' },
            ].map(({ label, value, sub }) => (
              <div key={label} className="card p-5">
                <p className="section-label mb-2">{label}</p>
                <p className="font-display text-3xl text-gold tracking-wide">{value}</p>
                <p className="text-xs text-surface-muted mt-1">{sub}</p>
              </div>
            ))}
          </div>

          {/* Revenue + DSCR dual-axis chart */}
          <div className="card p-5">
            <p className="font-semibold text-white mb-1">Revenue · EBITDA · DSCR — 5-Year Trajectory</p>
            <p className="text-xs text-surface-muted mb-4">Covenant threshold: 1.25× · All years exceed by material margin</p>
            <ResponsiveContainer width="100%" height={260}>
              <ComposedChart data={PROJECTIONS} margin={{ top: 4, right: 40, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E3D6B" vertical={false} />
                <XAxis dataKey="year" tick={{ fill: '#8896A6', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis yAxisId="money" tick={{ fill: '#8896A6', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={v => `$${(v/1e6).toFixed(0)}M`} />
                <YAxis yAxisId="dscr" orientation="right" tick={{ fill: '#8896A6', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={v => `${v}×`} domain={[0, 8]} />
                <Tooltip content={<CustomTooltip />} />
                <ReferenceLine yAxisId="dscr" y={1.25} stroke="#EF4444" strokeDasharray="4 4" />
                <Bar  yAxisId="money" dataKey="revenue" fill="#1A3560" radius={[3,3,0,0]} name="revenue" />
                <Bar  yAxisId="money" dataKey="ebitda"  fill="#C9A84C" radius={[3,3,0,0]} name="ebitda"  />
                <Line yAxisId="dscr"  dataKey="dscr"    stroke="#10B981" strokeWidth={2.5} dot={{ fill: '#10B981', r: 4 }} name="dscr" />
              </ComposedChart>
            </ResponsiveContainer>
            <div className="flex gap-4 mt-3 text-xs text-surface-muted">
              {[['#1A3560','Revenue'],['#C9A84C','EBITDA'],['#10B981','DSCR']].map(([c,l]) => (
                <span key={l} className="flex items-center gap-1.5">
                  <span className="w-3 h-2 rounded-sm inline-block" style={{ background: c }} />{l}
                </span>
              ))}
              <span className="flex items-center gap-1.5 ml-2">
                <span className="w-3 h-0.5 inline-block bg-red-500 border-dashed" /> Covenant
              </span>
            </div>
          </div>

          {/* Campus summary */}
          <div className="card p-5">
            <p className="font-semibold text-white mb-3">Campus — ISG April 2026</p>
            <div className="grid grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
              {[
                ['Large Dome',   `${NXS_CAMPUS.large_dome.dimensions} · ${NXS_CAMPUS.large_dome.sqft.toLocaleString()} sq ft`],
                ['Smaller Dome', `${NXS_CAMPUS.smaller_dome.sqft.toLocaleString()} sq ft hardcourt`],
                ['Hotel',        `${NXS_CAMPUS.hotel.units}-unit · ${NXS_CAMPUS.hotel.stories}-story`],
                ['Apartments',   `${NXS_CAMPUS.apartments.units}-unit · ${NXS_CAMPUS.apartments.stories}-story`],
                ['Soccer Fields',`(${NXS_CAMPUS.soccer_fields.count}) ${NXS_CAMPUS.soccer_fields.dimensions}`],
                ['Parking',      `${NXS_CAMPUS.parking_total.toLocaleString()} total stalls`],
              ].map(([l, v]) => (
                <div key={l} className="bg-surface-raised rounded-lg p-3">
                  <p className="text-surface-muted mb-0.5">{l}</p>
                  <p className="font-mono text-white font-medium">{v}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ── Financial Model ────────────────────────────────────────────────── */}
      {view === 'model' && (
        <div className="space-y-4 animate-slide-up">
          {/* Monthly actuals */}
          <div className="card p-5">
            <p className="font-semibold text-white mb-4">Monthly Revenue & EBITDA — Actuals</p>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={MONTHLY_ACTUALS} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E3D6B" vertical={false} />
                <XAxis dataKey="month" tick={{ fill: '#8896A6', fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#8896A6', fontSize: 10 }} axisLine={false} tickLine={false}
                  tickFormatter={v => `$${(v/1e6).toFixed(1)}M`} />
                <Tooltip content={<CustomTooltip />} />
                <Bar dataKey="revenue" fill="#1A3560" radius={[3,3,0,0]} name="revenue" />
                <Bar dataKey="ebitda"  fill="#C9A84C" radius={[3,3,0,0]} name="ebitda"  />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Full projection table */}
          <div className="card overflow-hidden">
            <div className="px-5 py-3 border-b border-surface-border">
              <p className="font-semibold text-white text-sm">Five-Year Projection Summary</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-surface-border">
                    <th className="text-left px-4 py-2.5 text-surface-muted font-medium">Metric</th>
                    {PROJECTIONS.map(p => <th key={p.year} className="text-right px-4 py-2.5 text-surface-muted font-medium">{p.year}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {[
                    { label: 'Revenue',         key: 'revenue',      fmt: (v:number) => formatCurrency(v, true) },
                    { label: 'EBITDA',          key: 'ebitda',       fmt: (v:number) => formatCurrency(v, true) },
                    { label: 'EBITDA Margin',   key: 'margin',       fmt: (v:number) => `${(v*100).toFixed(0)}%` },
                    { label: 'Debt Service',    key: 'debt_service', fmt: (v:number) => formatCurrency(v, true) },
                    { label: 'DSCR',            key: 'dscr',         fmt: (v:number) => `${v}×` },
                    { label: 'Enterprise Value',key: 'ev',           fmt: (v:number) => formatCurrency(v, true) },
                  ].map(({ label, key, fmt }, i) => (
                    <tr key={label} className={cn('border-b border-surface-border', i%2===0 ? 'bg-surface/30' : '')}>
                      <td className="px-4 py-2 text-white font-medium">{label}</td>
                      {PROJECTIONS.map(p => (
                        <td key={p.year} className={cn('px-4 py-2 text-right font-mono',
                          key === 'dscr' ? (p[key as keyof typeof p] as number) >= 1.25 ? 'text-emerald-400' : 'text-red-400' :
                          key === 'ev' || key === 'revenue' ? 'text-gold' : 'text-white'
                        )}>
                          {fmt(p[key as keyof typeof p] as number)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ── Capital Stack ──────────────────────────────────────────────────── */}
      {view === 'capital' && (
        <div className="space-y-3 animate-slide-up">
          {CAPITAL_STACK.map((t, i) => (
            <div key={t.tranche} className="card p-5">
              <div className="flex items-center justify-between gap-4 flex-wrap">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-surface-raised flex items-center justify-center flex-shrink-0">
                    <span className="text-xs font-bold text-gold">{i+1}</span>
                  </div>
                  <div>
                    <p className="font-semibold text-white">{t.tranche}</p>
                    <p className="text-xs text-surface-muted mt-0.5">{t.lender} · {t.rate} · Maturity: {t.maturity}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 flex-shrink-0">
                  <p className="font-mono font-bold text-white">{formatCurrency(t.amount, true)}</p>
                  <span className={cn('badge text-[10px]',
                    t.status === 'Active'  ? 'badge-green' :
                    t.status === 'Funded'  ? 'badge-green' :
                    t.status === 'Pending' ? 'badge-yellow' : 'badge-muted'
                  )}>{t.status}</span>
                </div>
              </div>
            </div>
          ))}
          <div className="card p-4 flex justify-between items-center">
            <span className="font-bold text-white">Total Capitalization</span>
            <span className="font-mono font-bold text-gold text-lg">~$75M</span>
          </div>
        </div>
      )}

      {/* ── Milestones ─────────────────────────────────────────────────────── */}
      {view === 'milestones' && (
        <div className="space-y-3 animate-slide-up">
          {MILESTONES.map((m, i) => (
            <div key={m.label} className={cn('card p-4 flex items-start gap-4',
              m.status === 'completed' && 'border-emerald-500/20'
            )}>
              <div className={cn('w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold',
                m.status === 'completed'   ? 'bg-emerald-500/20 text-emerald-400' :
                m.status === 'in_progress' ? 'bg-amber-400/20 text-amber-400' :
                'bg-surface-raised text-surface-muted'
              )}>
                {m.status === 'completed' ? '✓' : i + 1}
              </div>
              <div className="flex-1">
                <p className="font-medium text-white text-sm">{m.label}</p>
                <p className="text-xs text-surface-muted mt-0.5">{m.detail}</p>
              </div>
              <div className="text-right flex-shrink-0">
                <p className="text-xs font-mono text-surface-muted">{m.date}</p>
                <span className={cn('badge text-[9px] mt-1',
                  m.status === 'completed'   ? 'badge-green' :
                  m.status === 'in_progress' ? 'badge-yellow' : 'badge-muted'
                )}>{m.status.replace('_', ' ')}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── Documents ──────────────────────────────────────────────────────── */}
      {view === 'documents' && (
        <div className="space-y-3 animate-slide-up">
          {[
            { name: 'NXS National Complex — Executive Presentation',  type: 'DOCX', size: '15 KB', date: 'Apr 2026' },
            { name: 'Revenue Analysis & Projections',                  type: 'DOCX', size: '15 KB', date: 'Apr 2026' },
            { name: 'Five-Year Financial Model',                       type: 'XLSX', size: '13 KB', date: 'Apr 2026' },
            { name: 'NXS Investor Pitch Deck',                        type: 'PPTX', size: '308 KB',date: 'Apr 2026' },
            { name: 'ISG Engineering Concept Plan',                    type: 'PDF',  size: '—',     date: 'Apr 2026' },
            { name: 'AVRI Community Survey Report',                    type: 'PDF',  size: '—',     date: '2024' },
            { name: 'Economic Impact Analysis — Proctor, MN',          type: 'MD',   size: '11 KB', date: 'Apr 2026' },
          ].map(doc => (
            <div key={doc.name} className="card p-4 flex items-center gap-4 hover:border-gold/30 transition-all">
              <div className="w-10 h-10 rounded-xl bg-surface-raised flex items-center justify-center flex-shrink-0">
                <FileText size={15} className="text-gold" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-white text-sm truncate">{doc.name}</p>
                <p className="text-xs text-surface-muted mt-0.5">{doc.type} · {doc.size} · {doc.date}</p>
              </div>
              <button className="btn-ghost text-xs flex-shrink-0">
                <Download size={13} /> Download
              </button>
            </div>
          ))}
          <div className="card p-4 flex gap-3 border-gold/20">
            <Lock size={13} className="text-gold flex-shrink-0 mt-0.5" />
            <p className="text-xs text-surface-muted">
              All documents are confidential and provided for investor diligence purposes only.
              NXS Development LLC · Proctor, MN · ISG Project #24688001
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
