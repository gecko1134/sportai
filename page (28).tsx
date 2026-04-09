'use client'

import { useState } from 'react'
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import {
  TrendingUp, Shield, DollarSign, Building2,
  FileText, Lock, ChevronRight, Info,
} from 'lucide-react'
import { formatCurrency, formatNumber, cn } from '@/lib/utils'
import { NXS_CAMPUS } from '@/types'

// ── Financial model data (from NXS financial projections) ────────────────────
const PROJECTIONS = [
  { year: 'Y1', revenue: 16968000, ebitda: 5424960,  dscr: 2.16, ev: 65099520  },
  { year: 'Y2', revenue: 24240000, ebitda: 9696000,  dscr: 3.88, ev: 116352000 },
  { year: 'Y3', revenue: 28080000, ebitda: 12635600, dscr: 5.05, ev: 151627200 },
  { year: 'Y4', revenue: 30888000, ebitda: 15135120, dscr: 6.05, ev: 181621440 },
  { year: 'Y5', revenue: 35640000, ebitda: 17284800, dscr: 6.19, ev: 207417600 },
]

const REVENUE_STREAMS_Y5 = [
  { name: 'Sponsorship',      value: 6750000  },
  { name: 'Membership',       value: 3840000  },
  { name: 'Tournament',       value: 2850000  },
  { name: 'Food & Beverage',  value: 2400000  },
  { name: 'SportAI License',  value: 1800000  },
  { name: 'Facility Rental',  value: 1680000  },
  { name: 'Elite Training',   value: 1440000  },
  { name: 'Youth Camps',      value: 1200000  },
  { name: 'Health & Wellness',value: 960000   },
  { name: 'Retail',           value: 720000   },
  { name: 'Parking',          value: 360000   },
]

const CAPITAL_STACK = [
  { tranche: 'Senior Direct Loan',  amount: '6–9M',   pct: 12, color: '#0A2240', rate: 'Market rate, first lien' },
  { tranche: 'Sub / Mezz Layer',    amount: '~9M',    pct: 12, color: '#1A3560', rate: 'Subordinated private credit' },
  { tranche: 'Core Equity',         amount: '~26M',   pct: 36, color: '#274E7A', rate: 'Private investor equity' },
  { tranche: 'AVRI Public Support', amount: '~30M',   pct: 40, color: '#C9A84C', rate: '~4.75% tax-exempt bonds, 30yr' },
]

type FinView = 'projections' | 'capital' | 'dscr' | 'valuation'

export default function FinancialsPage() {
  const [view, setView] = useState<FinView>('projections')

  const tabs = [
    { id: 'projections' as FinView, label: 'Revenue',    icon: TrendingUp },
    { id: 'capital'     as FinView, label: 'Capital',    icon: Building2  },
    { id: 'dscr'        as FinView, label: 'DSCR',       icon: Shield     },
    { id: 'valuation'   as FinView, label: 'Valuation',  icon: DollarSign },
  ]

  const y5 = PROJECTIONS[4]

  return (
    <div className="space-y-6 animate-fade-in">

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="font-display text-3xl tracking-wide text-white">Financials</h1>
          <p className="text-sm text-surface-muted mt-0.5">
            Five-year model · NXS Development LLC · ISG April 2026
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-surface-muted">
          <Lock size={12} className="text-gold" />
          <span>Investor access only</span>
        </div>
      </div>

      {/* Headline metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Y1 Revenue',     value: '$16.97M', sub: '70% capacity ramp' },
          { label: 'Y5 Revenue',     value: '$35.64M', sub: 'Fully stabilized' },
          { label: 'Y5 EBITDA',      value: '$17.28M', sub: '48.5% margin' },
          { label: 'Y5 EV @ 12×',   value: '~$129M',  sub: '12× EBITDA exit' },
        ].map(({ label, value, sub }) => (
          <div key={label} className="card p-5">
            <p className="section-label mb-3">{label}</p>
            <p className="font-display text-3xl text-gold tracking-wide">{value}</p>
            <p className="text-xs text-surface-muted mt-1">{sub}</p>
          </div>
        ))}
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

      {/* ── Revenue projections ────────────────────────────────────────────── */}
      {view === 'projections' && (
        <div className="space-y-4 animate-slide-up">
          <div className="card p-5">
            <p className="font-semibold text-white mb-4">5-Year Revenue & EBITDA</p>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={PROJECTIONS} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E3D6B" vertical={false} />
                <XAxis dataKey="year" tick={{ fill: '#8896A6', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#8896A6', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={v => `$${(v/1e6).toFixed(0)}M`} />
                <Tooltip
                  contentStyle={{ background: '#0F2D4E', border: '1px solid #1E3D6B', borderRadius: 8, fontSize: 12 }}
                  formatter={(v: number, name: string) => [formatCurrency(v, true), name === 'revenue' ? 'Revenue' : 'EBITDA']}
                />
                <Bar dataKey="revenue" fill="#1A3560" radius={[4,4,0,0]} name="revenue" />
                <Bar dataKey="ebitda"  fill="#C9A84C" radius={[4,4,0,0]} name="ebitda" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Revenue table */}
          <div className="card overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-border">
                  <th className="text-left px-4 py-3 text-surface-muted font-medium text-xs uppercase tracking-wider">Stream</th>
                  {PROJECTIONS.map(p => (
                    <th key={p.year} className="text-right px-4 py-3 text-surface-muted font-medium text-xs uppercase tracking-wider">{p.year}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {REVENUE_STREAMS_Y5.map((s, i) => {
                  const y1pct = 0.70
                  const vals = [
                    Math.round(s.value * y1pct),
                    Math.round(s.value * 0.93),
                    Math.round(s.value * 1.0),
                    Math.round(s.value * 1.05),
                    s.value,
                  ]
                  return (
                    <tr key={s.name} className={cn('border-b border-surface-border last:border-0', i%2===0 ? 'bg-surface/30' : '')}>
                      <td className="px-4 py-2.5 text-white">{s.name}</td>
                      {vals.map((v, j) => (
                        <td key={j} className="px-4 py-2.5 text-right font-mono text-white/80">{formatCurrency(v, true)}</td>
                      ))}
                    </tr>
                  )
                })}
                <tr className="border-t-2 border-gold/30 bg-surface-raised">
                  <td className="px-4 py-3 font-bold text-white">TOTAL</td>
                  {PROJECTIONS.map(p => (
                    <td key={p.year} className="px-4 py-3 text-right font-mono font-bold text-gold">{formatCurrency(p.revenue, true)}</td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ── Capital stack ──────────────────────────────────────────────────── */}
      {view === 'capital' && (
        <div className="space-y-4 animate-slide-up">
          <div className="card p-5">
            <div className="flex items-center justify-between mb-5">
              <div>
                <p className="font-semibold text-white">Capital Stack</p>
                <p className="text-xs text-surface-muted">~$75M total capitalization</p>
              </div>
              <span className="badge-gold">~$75M Total</span>
            </div>
            {CAPITAL_STACK.map((t, i) => (
              <div key={t.tranche} className={cn('p-4 flex items-center gap-4 mb-2 rounded-xl', i === CAPITAL_STACK.length - 1 ? 'border border-gold/30' : '')}
                style={{ background: t.color }}>
                <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-white/10 flex items-center justify-center">
                  <span className="font-mono font-bold text-white text-sm">{t.pct}%</span>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-semibold text-white">{t.tranche}</p>
                  <p className="text-xs text-white/60 mt-0.5">{t.rate}</p>
                </div>
                <p className="font-mono font-bold text-white flex-shrink-0">~${t.amount}</p>
              </div>
            ))}
          </div>

          <div className="card p-5">
            <p className="font-semibold text-white mb-4">Pre-Close Milestones</p>
            {[
              { label: 'Anchor Tenant LOI', detail: 'Health Center — Aspirus / Essentia Health', status: 'In Progress' },
              { label: 'Naming Rights LOI', detail: 'Title partner at $2,000,000/year',           status: 'In Progress' },
              { label: 'AVRI Commitment Letter', detail: 'Validates $30M public tranche',          status: 'Pending'     },
            ].map(m => (
              <div key={m.label} className="flex items-start gap-3 py-3 border-b border-surface-border last:border-0">
                <div className={cn('w-2 h-2 rounded-full mt-1.5 flex-shrink-0',
                  m.status === 'In Progress' ? 'bg-amber-400' : 'bg-surface-border')} />
                <div className="flex-1">
                  <p className="font-medium text-white text-sm">{m.label}</p>
                  <p className="text-xs text-surface-muted mt-0.5">{m.detail}</p>
                </div>
                <span className={cn('badge text-[10px]', m.status === 'In Progress' ? 'badge-yellow' : 'badge-muted')}>
                  {m.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── DSCR ──────────────────────────────────────────────────────────── */}
      {view === 'dscr' && (
        <div className="space-y-4 animate-slide-up">
          <div className="card p-5">
            <div className="flex items-center gap-2 mb-2">
              <p className="font-semibold text-white">Debt Service Coverage Ratio</p>
              <Info size={13} className="text-surface-muted" />
            </div>
            <p className="text-xs text-surface-muted mb-5">
              Covenant threshold: <span className="text-white font-mono">1.25×</span> stabilized.
              All years project above threshold.
            </p>
            <ResponsiveContainer width="100%" height={240}>
              <AreaChart data={PROJECTIONS} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="dscrGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#10B981" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#10B981" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E3D6B" vertical={false} />
                <XAxis dataKey="year" tick={{ fill: '#8896A6', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#8896A6', fontSize: 11 }} axisLine={false} tickLine={false}
                  tickFormatter={v => `${v}×`} domain={[0, 7]} />
                <Tooltip
                  contentStyle={{ background: '#0F2D4E', border: '1px solid #1E3D6B', borderRadius: 8, fontSize: 12 }}
                  formatter={(v: number) => [`${v}×`, 'DSCR']}
                />
                <ReferenceLine y={1.25} stroke="#EF4444" strokeDasharray="4 4" label={{ value: 'Covenant 1.25×', fill: '#EF4444', fontSize: 10 }} />
                <Area dataKey="dscr" stroke="#10B981" fill="url(#dscrGrad)" strokeWidth={2.5} dot={{ fill: '#10B981', r: 4 }} />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="grid grid-cols-5 gap-3">
            {PROJECTIONS.map(p => (
              <div key={p.year} className="card p-4 text-center">
                <p className="section-label mb-2">{p.year}</p>
                <p className="font-mono text-2xl font-bold text-emerald-400">{p.dscr}×</p>
                <p className="text-xs text-surface-muted mt-1">{formatCurrency(p.ebitda, true)} EBITDA</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── Valuation ─────────────────────────────────────────────────────── */}
      {view === 'valuation' && (
        <div className="space-y-4 animate-slide-up">
          <div className="card p-6">
            <p className="section-label mb-4">Year 5 Enterprise Value Build</p>
            <div className="space-y-3">
              {[
                { label: 'Year 5 Revenue',          value: '$35,640,000', highlight: false },
                { label: 'EBITDA Margin',            value: '48.5%',       highlight: false },
                { label: 'Year 5 EBITDA',            value: '$17,284,800', highlight: false },
                { label: 'Exit Multiple',            value: '12×',         highlight: false },
                { label: 'Enterprise Value',         value: '~$207M',      highlight: true  },
                { label: 'Conservative @ 10×',       value: '~$172M',      highlight: false },
                { label: 'Total Capitalization',     value: '~$75M',       highlight: false },
                { label: 'Implied Equity Return',    value: '2.3–2.8×',    highlight: true  },
              ].map(({ label, value, highlight }) => (
                <div key={label} className={cn(
                  'flex items-center justify-between py-2.5 px-3 rounded-lg text-sm',
                  highlight ? 'bg-gold/10 border border-gold/20' : 'border-b border-surface-border last:border-0'
                )}>
                  <span className="text-surface-muted">{label}</span>
                  <span className={cn('font-mono font-bold', highlight ? 'text-gold' : 'text-white')}>{value}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="card p-5">
            <p className="font-semibold text-white mb-3">Enterprise Value Trajectory</p>
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={PROJECTIONS} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="evGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#C9A84C" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#C9A84C" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E3D6B" vertical={false} />
                <XAxis dataKey="year" tick={{ fill: '#8896A6', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#8896A6', fontSize: 10 }} axisLine={false} tickLine={false}
                  tickFormatter={v => `$${(v/1e6).toFixed(0)}M`} />
                <Tooltip
                  contentStyle={{ background: '#0F2D4E', border: '1px solid #1E3D6B', borderRadius: 8, fontSize: 12 }}
                  formatter={(v: number) => [formatCurrency(v, true), 'Enterprise Value']}
                />
                <Area dataKey="ev" stroke="#C9A84C" fill="url(#evGrad)" strokeWidth={2} dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="card p-4 flex gap-3">
            <FileText size={14} className="text-gold flex-shrink-0 mt-0.5" />
            <div className="flex-1 text-xs">
              <p className="font-semibold text-white mb-1">Projections Basis</p>
              <p className="text-surface-muted">
                Based on ISG Engineering Project #24688001 (April 2026), AVRI community survey
                (1,437 respondents), and NXS Development LLC internal financial model.
                Year 1 at 70% capacity ramp. All projections are forward-looking estimates.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
