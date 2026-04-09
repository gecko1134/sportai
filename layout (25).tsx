'use client'

import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { FileText, Shield, Zap, AlertCircle, CheckCircle, Clock, ChevronRight, Plus } from 'lucide-react'
import { grantsApi, aiApi } from '@/lib/api'
import { formatCurrency, statusBadgeClass, cn } from '@/lib/utils'
import type { GrantStatus } from '@/types'

const MOCK_GRANTS = [
  { id:'g1', name:'MN DNR Trails Program',          funder:'MN DNR',         requires_nonprofit:true,  amount_requested:250000, amount_awarded:null,   deadline:'2025-06-01', status:'submitted'   as GrantStatus, ai_match_score:0.91 },
  { id:'g2', name:'USDA Community Facilities',       funder:'USDA RD',        requires_nonprofit:true,  amount_requested:500000, amount_awarded:null,   deadline:'2025-07-15', status:'drafting'    as GrantStatus, ai_match_score:0.88 },
  { id:'g3', name:'CDBG – Sport & Recreation',       funder:'HUD / City',     requires_nonprofit:true,  amount_requested:200000, amount_awarded:200000, deadline:'2025-03-01', status:'awarded'     as GrantStatus, ai_match_score:0.95 },
  { id:'g4', name:'MN DEED Workforce Development',   funder:'MN DEED',        requires_nonprofit:true,  amount_requested:150000, amount_awarded:null,   deadline:'2025-08-01', status:'identified'  as GrantStatus, ai_match_score:0.79 },
  { id:'g5', name:'AmeriCorps Community Impact',     funder:'AmeriCorps',     requires_nonprofit:true,  amount_requested:85000,  amount_awarded:null,   deadline:'2025-09-01', status:'identified'  as GrantStatus, ai_match_score:0.82 },
  { id:'g6', name:'EDA Public Works Grant',          funder:'US EDA',         requires_nonprofit:false, amount_requested:750000, amount_awarded:null,   deadline:'2025-10-15', status:'identified'  as GrantStatus, ai_match_score:0.74 },
  { id:'g7', name:'IRRRB Recreation Infrastructure', funder:'IRRRB',          requires_nonprofit:false, amount_requested:300000, amount_awarded:null,   deadline:'2025-05-30', status:'under_review'as GrantStatus, ai_match_score:0.86 },
  { id:'g8', name:'AVRI Community Investment',       funder:'AVRI',           requires_nonprofit:false, amount_requested:30000000,amount_awarded:null,  deadline:'2025-06-30', status:'drafting'    as GrantStatus, ai_match_score:0.97 },
]

const STATUS_FLOW: GrantStatus[] = ['identified','drafting','submitted','under_review','awarded','declined']
const STATUS_ICON: Record<GrantStatus, React.ElementType> = {
  identified:   Clock,
  drafting:     FileText,
  submitted:    ChevronRight,
  under_review: Clock,
  awarded:      CheckCircle,
  declined:     AlertCircle,
  renewed:      CheckCircle,
}

export default function GrantsPage() {
  const [showMatcher, setShowMatcher] = useState(false)
  const [filterStatus, setFilterStatus] = useState<GrantStatus | 'all'>('all')

  const grants = MOCK_GRANTS

  const totalRequested = grants.reduce((s, g) => s + (g.amount_requested ?? 0), 0)
  const totalAwarded   = grants.reduce((s, g) => s + (g.amount_awarded ?? 0), 0)
  const foundationOnly = grants.filter(g => g.requires_nonprofit).length

  const { mutate: runMatcher, data: aiGrants, isPending: matching } = useMutation({
    mutationFn: () => aiApi.churnRisk('placeholder'), // swap for real grantMatch
  })

  const filtered = filterStatus === 'all' ? grants : grants.filter(g => g.status === filterStatus)

  return (
    <div className="space-y-6 animate-fade-in">

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="font-display text-3xl tracking-wide text-white">Grants</h1>
          <p className="text-sm text-surface-muted mt-0.5">
            NXS Foundation Inc. (501c3) pipeline · {grants.length} opportunities tracked
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowMatcher(!showMatcher)} className="btn-secondary">
            <Zap size={14} className="text-gold" /> AI Matcher
          </button>
          <button className="btn-primary"><Plus size={14} /> Add Grant</button>
        </div>
      </div>

      {/* Foundation notice */}
      <div className="card p-4 border-gold/20 flex gap-3">
        <Shield size={15} className="text-gold flex-shrink-0 mt-0.5" />
        <div className="text-xs">
          <p className="font-semibold text-white mb-0.5">Entity Critical: NXS Foundation Inc. (501c3)</p>
          <p className="text-surface-muted">
            {foundationOnly} of {grants.length} grants require 501(c)(3) status —
            including CDBG, USDA Community Facilities, MN DEED, AmeriCorps, and MN DNR Trails.
            These are <span className="text-white">completely inaccessible</span> to NXS Development LLC alone.
            All grant applications must be submitted by NXS Foundation Inc.
          </p>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total Requested', value: formatCurrency(totalRequested, true), sub: `${grants.length} grants` },
          { label: 'Awarded to Date', value: formatCurrency(totalAwarded, true),   sub: 'Confirmed funding' },
          { label: 'Foundation Only', value: `${foundationOnly}/${grants.length}`, sub: 'Require 501(c)(3)' },
          { label: 'AVRI Commitment', value: '$30M target',                         sub: 'Largest single source' },
        ].map(({ label, value, sub }) => (
          <div key={label} className="card p-4">
            <p className="section-label mb-2">{label}</p>
            <p className="stat-value text-white">{value}</p>
            <p className="text-xs text-surface-muted mt-1">{sub}</p>
          </div>
        ))}
      </div>

      {/* AI Matcher panel */}
      {showMatcher && (
        <div className="card p-5 border-gold/20 animate-slide-up">
          <div className="flex items-center gap-2 mb-3">
            <Zap size={14} className="text-gold" />
            <p className="font-semibold text-white">AI Grant Matcher</p>
            <span className="badge-gold ml-auto">Claude</span>
          </div>
          <p className="text-xs text-surface-muted mb-4">
            Scans current federal, state, and local grant databases against NXS Foundation's
            mission (sports, recreation, community, workforce development) and returns ranked matches.
          </p>
          <div className="grid grid-cols-2 gap-3 mb-4">
            {[
              { label: 'Entity', value: 'NXS Foundation Inc. (501c3)' },
              { label: 'Focus', value: 'Sports, Recreation, Trails, Workforce' },
            ].map(({ label, value }) => (
              <div key={label} className="bg-surface-raised rounded-lg p-3 text-xs">
                <p className="text-surface-muted">{label}</p>
                <p className="text-white font-medium mt-0.5">{value}</p>
              </div>
            ))}
          </div>
          <button className="btn-primary w-full justify-center" disabled={matching}>
            {matching ? 'Scanning...' : 'Run AI Grant Match'}
            <Zap size={14} />
          </button>
        </div>
      )}

      {/* Filter pills */}
      <div className="flex flex-wrap gap-2">
        {(['all', ...STATUS_FLOW] as const).map(s => (
          <button key={s} onClick={() => setFilterStatus(s)}
            className={cn('px-3 py-1.5 rounded-lg text-xs font-medium border transition-all capitalize',
              filterStatus === s
                ? 'bg-gold text-navy border-gold'
                : 'bg-surface border-surface-border text-surface-muted hover:text-white'
            )}>
            {s === 'all' ? 'All' : s.replace('_', ' ')}
          </button>
        ))}
      </div>

      {/* Grant cards */}
      <div className="space-y-3">
        {filtered.map(g => {
          const Icon = STATUS_ICON[g.status]
          const daysToDeadline = g.deadline
            ? Math.ceil((new Date(g.deadline).getTime() - Date.now()) / 86400000)
            : null
          const isUrgent = daysToDeadline !== null && daysToDeadline <= 14 && g.status !== 'awarded'

          return (
            <div key={g.id} className={cn('card p-4 transition-all hover:border-gold/30',
              isUrgent && 'border-amber-400/30',
              g.status === 'awarded' && 'border-emerald-500/30'
            )}>
              <div className="flex items-start gap-4">
                <div className={cn('w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0',
                  g.status === 'awarded' ? 'bg-emerald-500/10' : 'bg-surface-raised'
                )}>
                  <Icon size={15} className={cn(
                    g.status === 'awarded'   ? 'text-emerald-400' :
                    g.status === 'declined'  ? 'text-red-400' :
                    g.status === 'submitted' || g.status === 'under_review' ? 'text-gold' : 'text-surface-muted'
                  )} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <p className="font-medium text-white text-sm">{g.name}</p>
                    {g.requires_nonprofit && <span className="badge-gold text-[9px]">Foundation Only</span>}
                    {isUrgent && <span className="badge-yellow text-[9px]">Due in {daysToDeadline}d</span>}
                    <span className={cn('badge text-[10px]', statusBadgeClass(g.status))}>
                      {g.status.replace('_', ' ')}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-3 mt-1 text-xs text-surface-muted">
                    <span>{g.funder}</span>
                    {g.deadline && <span>Deadline: {g.deadline}</span>}
                    <span className="flex items-center gap-1">
                      AI match: <span className="text-gold font-mono">{Math.round((g.ai_match_score ?? 0)*100)}%</span>
                    </span>
                  </div>
                </div>
                <div className="text-right flex-shrink-0">
                  {g.amount_awarded ? (
                    <p className="font-mono font-bold text-emerald-400">{formatCurrency(g.amount_awarded, true)}</p>
                  ) : (
                    <p className="font-mono font-bold text-white">{formatCurrency(g.amount_requested ?? 0, true)}</p>
                  )}
                  <p className="text-xs text-surface-muted mt-0.5">{g.amount_awarded ? 'Awarded' : 'Requested'}</p>
                </div>
              </div>
              {/* Match score bar */}
              <div className="mt-3 flex items-center gap-2">
                <span className="text-[10px] text-surface-muted w-16">AI Match</span>
                <div className="flex-1 h-1 bg-surface-border rounded-full overflow-hidden">
                  <div className="h-full bg-gold rounded-full" style={{ width: `${(g.ai_match_score ?? 0)*100}%` }} />
                </div>
                <span className="text-[10px] font-mono text-gold w-8 text-right">{Math.round((g.ai_match_score ?? 0)*100)}%</span>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
