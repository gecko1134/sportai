'use client'

import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  User, CreditCard, Activity, Heart, Award,
  TrendingDown, Calendar, Star, ChevronRight,
  Shield, Zap,
} from 'lucide-react'
import { membersApi, aiApi } from '@/lib/api'
import {
  formatCurrency, formatNumber, riskColor, riskLabel,
  statusBadgeClass, cn,
} from '@/lib/utils'
import { MEMBERSHIP_LABELS, MEMBERSHIP_RATES, type MembershipTier } from '@/types'

// ── Mock current member (replace with auth context) ───────────────────────────
const CURRENT_MEMBER_ID = 'member-001'

const MOCK_MEMBER = {
  id: CURRENT_MEMBER_ID,
  first_name: 'Jordan',
  last_name: 'Kim',
  email: 'jordan.kim@email.com',
  phone: '(218) 555-0142',
  tier: 'championship' as MembershipTier,
  join_date: '2024-03-15',
  last_visit: '2025-04-05',
  is_active: true,
  churn_score: 0.18,
  lifetime_value: 4850,
}

const MOCK_BOOKINGS = [
  { id: '1', sport_type: 'Soccer',     facility_name: 'Large Dome',    booking_date: '2025-04-05', start_time: '10:00', duration_mins: 90,  final_price: 262.50, status: 'completed' },
  { id: '2', sport_type: 'Basketball', facility_name: 'Smaller Dome',  booking_date: '2025-04-02', start_time: '18:00', duration_mins: 60,  final_price: 100.00, status: 'completed' },
  { id: '3', sport_type: 'Soccer',     facility_name: 'Soccer Field A', booking_date: '2025-04-08', start_time: '09:00', duration_mins: 120, final_price: 150.00, status: 'confirmed' },
  { id: '4', sport_type: 'Volleyball', facility_name: 'Smaller Dome',  booking_date: '2025-03-28', start_time: '19:00', duration_mins: 60,  final_price: 110.00, status: 'completed' },
]

const TIER_BENEFITS: Record<MembershipTier, string[]> = {
  youth_senior:      ['Facility access 6AM–10PM', 'Group classes', 'Trail access'],
  community:         ['Facility access 6AM–10PM', 'Group classes', 'Trail access', '10% F&B discount'],
  premier:           ['Priority booking 48h advance', '20% F&B discount', 'Guest passes (2/mo)', 'Trail access', 'Locker room'],
  championship:      ['Priority booking 72h advance', '25% F&B discount', 'Guest passes (4/mo)', 'Trail access', 'Locker room', 'Health Center discount'],
  elite_performance: ['Priority booking 1-week advance', '30% F&B discount', 'Unlimited guest passes', 'Trail access', 'Private locker', 'Complimentary health assessment', 'D1 Training access'],
}

const TIER_ORDER: MembershipTier[] = ['youth_senior','community','premier','championship','elite_performance']

// ── Tier badge colors ─────────────────────────────────────────────────────────
const TIER_COLORS: Record<MembershipTier, string> = {
  youth_senior:      'bg-slate-500/20 text-slate-300 border-slate-500/30',
  community:         'bg-blue-500/20 text-blue-300 border-blue-500/30',
  premier:           'bg-violet-500/20 text-violet-300 border-violet-500/30',
  championship:      'bg-amber-500/20 text-amber-300 border-amber-500/30',
  elite_performance: 'bg-gold/20 text-gold-300 border-gold/30',
}

// ── Health program tracks (HSA/FSA) ───────────────────────────────────────────
const HEALTH_TRACKS = [
  {
    id: 'youth',
    name: 'Youth Health',
    description: 'Preventative programming for members under 18',
    hsa_eligible: true,
    price_mo: 49,
  },
  {
    id: 'adult',
    name: 'Adult Preventative',
    description: 'Wellness, nutrition coaching, and group fitness',
    hsa_eligible: true,
    price_mo: 89,
  },
  {
    id: 'rehab',
    name: 'Rehab / Return-to-Play',
    description: 'PT-guided recovery with sports medicine team',
    hsa_eligible: true,
    price_mo: 149,
    anchor: 'Aspirus Health / Essentia Health',
  },
]

// ── Main component ────────────────────────────────────────────────────────────
export default function MemberPortalPage() {
  const [activeTab, setActiveTab] = useState<'overview' | 'history' | 'membership' | 'health'>('overview')

  // In production: use current_user.member_id from auth context
  const member = MOCK_MEMBER

  const { data: churnData } = useQuery({
    queryKey: ['churn', member.id],
    queryFn: () => aiApi.churnRisk(member.id),
    staleTime: 5 * 60_000,
  })

  const tenureDays = Math.floor((Date.now() - new Date(member.join_date).getTime()) / 86_400_000)
  const tenureLabel = tenureDays >= 365
    ? `${Math.floor(tenureDays / 365)}yr ${Math.floor((tenureDays % 365) / 30)}mo`
    : `${Math.floor(tenureDays / 30)} months`

  const tabs = [
    { id: 'overview',    label: 'Overview',    icon: User },
    { id: 'history',     label: 'Bookings',    icon: Calendar },
    { id: 'membership',  label: 'Membership',  icon: CreditCard },
    { id: 'health',      label: 'Health',      icon: Heart },
  ] as const

  return (
    <div className="max-w-3xl mx-auto animate-fade-in">

      {/* Profile header */}
      <div className="card p-6 mb-6">
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-2xl bg-gold/15 border border-gold/30 flex items-center justify-center flex-shrink-0">
            <span className="font-display text-2xl text-gold">
              {member.first_name[0]}{member.last_name[0]}
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="font-bold text-white text-lg">{member.first_name} {member.last_name}</h1>
              <span className={cn('badge border', TIER_COLORS[member.tier])}>
                {MEMBERSHIP_LABELS[member.tier]}
              </span>
              {member.is_active && <span className="badge-green">Active</span>}
            </div>
            <p className="text-sm text-surface-muted mt-0.5">{member.email}</p>
            <div className="flex flex-wrap gap-4 mt-3">
              {[
                { label: 'Member since', value: new Date(member.join_date).toLocaleDateString('en-US', { month:'short', year:'numeric' }) },
                { label: 'Tenure',       value: tenureLabel },
                { label: 'Lifetime value', value: formatCurrency(member.lifetime_value, true) },
                { label: 'Monthly rate', value: `${formatCurrency(MEMBERSHIP_RATES[member.tier])}/mo` },
              ].map(({ label, value }) => (
                <div key={label}>
                  <p className="text-[10px] text-surface-muted uppercase tracking-wider">{label}</p>
                  <p className="text-sm font-mono font-semibold text-white mt-0.5">{value}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-border mb-6 -mt-2">
        {tabs.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            className={cn(
              'flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 -mb-px transition-colors',
              activeTab === id
                ? 'border-gold text-gold'
                : 'border-transparent text-surface-muted hover:text-white'
            )}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      {/* ── Overview tab ─────────────────────────────────────────────────── */}
      {activeTab === 'overview' && (
        <div className="space-y-4 animate-slide-up">

          {/* Stats row */}
          <div className="grid grid-cols-3 gap-4">
            {[
              { label: 'Total visits',    value: '47',    icon: Activity },
              { label: 'This month',      value: '8',     icon: Calendar },
              { label: 'Sports played',   value: '4',     icon: Award },
            ].map(({ label, value, icon: Icon }) => (
              <div key={label} className="card p-4 text-center">
                <Icon size={18} className="text-gold mx-auto mb-2" />
                <p className="text-2xl font-mono font-bold text-white">{value}</p>
                <p className="text-xs text-surface-muted mt-0.5">{label}</p>
              </div>
            ))}
          </div>

          {/* AI wellness insight */}
          {churnData && (
            <div className="card p-4">
              <div className="flex items-center gap-2 mb-3">
                <Zap size={14} className="text-gold" />
                <p className="text-sm font-semibold text-white">AI Member Insight</p>
                <span className="badge-gold ml-auto">Claude</span>
              </div>
              <div className="flex items-center gap-4">
                <div className="flex-shrink-0">
                  <div className={cn('text-2xl font-mono font-bold', riskColor(churnData.churn_score))}>
                    {Math.round(churnData.churn_score * 100)}%
                  </div>
                  <div className="text-xs text-surface-muted capitalize">
                    {riskLabel(churnData.churn_score)} retention risk
                  </div>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-white/80">{churnData.recommended_action}</p>
                  {churnData.retention_offer && (
                    <div className="mt-2 px-3 py-1.5 rounded-lg bg-gold/10 border border-gold/20 text-xs text-gold">
                      Offer: {churnData.retention_offer}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Recent bookings preview */}
          <div className="card p-4">
            <div className="flex items-center justify-between mb-3">
              <p className="font-semibold text-white text-sm">Recent Bookings</p>
              <button onClick={() => setActiveTab('history')} className="text-xs text-gold hover:underline">View all</button>
            </div>
            <div className="space-y-2">
              {MOCK_BOOKINGS.slice(0,3).map(b => (
                <div key={b.id} className="flex items-center gap-3 py-2 border-b border-surface-border last:border-0">
                  <div className="w-8 h-8 rounded-lg bg-surface-raised flex items-center justify-center flex-shrink-0">
                    <Calendar size={13} className="text-surface-muted" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm text-white">{b.sport_type} · {b.facility_name}</p>
                    <p className="text-xs text-surface-muted">{b.booking_date} · {b.start_time}</p>
                  </div>
                  <div className="text-right flex-shrink-0">
                    <p className="text-sm font-mono text-white">{formatCurrency(b.final_price)}</p>
                    <span className={cn('badge text-[10px]', statusBadgeClass(b.status))}>{b.status}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ── Bookings history tab ──────────────────────────────────────────── */}
      {activeTab === 'history' && (
        <div className="space-y-2 animate-slide-up">
          {MOCK_BOOKINGS.map(b => (
            <div key={b.id} className="card p-4 flex items-center gap-4">
              <div className="flex-shrink-0 w-10 h-10 rounded-xl bg-surface-raised flex items-center justify-center">
                <Activity size={16} className="text-gold" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-white">{b.sport_type}</p>
                <p className="text-xs text-surface-muted">{b.facility_name} · {b.booking_date} · {b.start_time} · {b.duration_mins}min</p>
              </div>
              <div className="text-right flex-shrink-0">
                <p className="font-mono font-semibold text-white">{formatCurrency(b.final_price)}</p>
                <span className={cn('badge text-[10px] mt-0.5', statusBadgeClass(b.status))}>{b.status}</span>
              </div>
            </div>
          ))}
          <div className="text-center py-4 text-xs text-surface-muted">
            Showing 4 of 47 total bookings
          </div>
        </div>
      )}

      {/* ── Membership tab ────────────────────────────────────────────────── */}
      {activeTab === 'membership' && (
        <div className="space-y-4 animate-slide-up">

          {/* Current tier */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-4">
              <div>
                <p className="section-label mb-1">Current Plan</p>
                <p className="text-xl font-bold text-white">{MEMBERSHIP_LABELS[member.tier]}</p>
              </div>
              <div className={cn('badge border text-sm px-3 py-1', TIER_COLORS[member.tier])}>
                {formatCurrency(MEMBERSHIP_RATES[member.tier])}/mo
              </div>
            </div>
            <div className="space-y-2">
              {TIER_BENEFITS[member.tier].map(b => (
                <div key={b} className="flex items-center gap-2 text-sm text-white/80">
                  <Star size={11} className="text-gold flex-shrink-0" />
                  {b}
                </div>
              ))}
            </div>
          </div>

          {/* Upgrade options */}
          <p className="section-label">Upgrade Options</p>
          {TIER_ORDER.filter(t => TIER_ORDER.indexOf(t) > TIER_ORDER.indexOf(member.tier)).map(tier => (
            <div key={tier} className="card p-4 hover:border-gold/30 transition-all">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <span className={cn('badge border', TIER_COLORS[tier])}>
                    {MEMBERSHIP_LABELS[tier]}
                  </span>
                  {tier === 'elite_performance' && <span className="badge-gold">Best Value</span>}
                </div>
                <p className="font-mono font-bold text-white">
                  {formatCurrency(MEMBERSHIP_RATES[tier])}<span className="text-xs font-normal text-surface-muted">/mo</span>
                </p>
              </div>
              <div className="flex items-center justify-between">
                <p className="text-xs text-surface-muted">
                  +{formatCurrency(MEMBERSHIP_RATES[tier] - MEMBERSHIP_RATES[member.tier])}/mo
                </p>
                <button className="btn-secondary text-xs px-3 py-1.5">
                  Upgrade <ChevronRight size={12} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── Health tab ────────────────────────────────────────────────────── */}
      {activeTab === 'health' && (
        <div className="space-y-4 animate-slide-up">
          <div className="card p-4 flex gap-3">
            <Shield size={16} className="text-gold flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-white mb-1">HSA/FSA Eligible Programs</p>
              <p className="text-xs text-surface-muted">
                NXS Health Center programs qualify for HSA/FSA reimbursement.
                Anchored by Aspirus Health and Essentia Health.
              </p>
            </div>
          </div>

          {HEALTH_TRACKS.map(track => (
            <div key={track.id} className="card p-5">
              <div className="flex items-start justify-between gap-3 mb-3">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <p className="font-semibold text-white">{track.name}</p>
                    {track.hsa_eligible && <span className="badge-green">HSA/FSA</span>}
                  </div>
                  <p className="text-xs text-surface-muted">{track.description}</p>
                  {track.anchor && (
                    <p className="text-xs text-gold mt-1">Provider: {track.anchor}</p>
                  )}
                </div>
                <div className="text-right flex-shrink-0">
                  <p className="font-mono font-bold text-white">
                    {formatCurrency(track.price_mo)}<span className="text-xs font-normal text-surface-muted">/mo</span>
                  </p>
                </div>
              </div>
              <button className="btn-secondary w-full text-xs justify-center">
                Enroll · Get LMN <ChevronRight size={12} />
              </button>
            </div>
          ))}

          <div className="card p-4 text-xs text-surface-muted">
            <p className="font-semibold text-white mb-1">About our Health Programs</p>
            <p>
              NXS Health Center operates in partnership with regional healthcare anchors.
              A Letter of Medical Necessity (LMN) is generated by our sports medicine staff
              for HSA/FSA reimbursement. Medical billing exported directly to your insurance provider.
            </p>
          </div>
        </div>
      )}

    </div>
  )
}
