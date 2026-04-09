'use client'

import { useQuery } from '@tanstack/react-query'
import { DollarSign, CreditCard, TrendingUp, Zap, AlertTriangle, CheckCircle, ArrowUpRight, RefreshCw } from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'
import Link from 'next/link'

const billingApi = {
  tenant: () => api.get('/api/saas/me/tenant').then(r => r.data),
  usage:  () => api.get('/api/saas/billing/usage').then(r => r.data),
  portal: () => api.post('/api/saas/billing/portal').then(r => r.data),
}

const PLAN_FEATURES: Record<string, string[]> = {
  starter:      ['1 facility', '5 users', '500 AI calls/mo', 'Core modules'],
  professional: ['5 facilities', '20 users', '2,000 AI calls/mo', 'All 8 AI modules', 'API access'],
  enterprise:   ['Unlimited everything', 'White-label', 'SLA guarantee', 'Dedicated support'],
  trial:        ['14-day full access', 'All features unlocked during trial'],
}

const STATUS_CFG: Record<string, { color: string; icon: any; label: string }> = {
  trial:    { color: 'text-blue-400 bg-blue-400/10 border-blue-400/20',    icon: Zap,           label: 'Free Trial' },
  active:   { color: 'text-green-400 bg-green-400/10 border-green-400/20', icon: CheckCircle,   label: 'Active' },
  past_due: { color: 'text-red-400 bg-red-400/10 border-red-400/20',       icon: AlertTriangle, label: 'Payment Past Due' },
  paused:   { color: 'text-yellow-400 bg-yellow-400/10 border-yellow-400/20',icon: AlertTriangle,label: 'Cancelling at Period End' },
  cancelled:{ color: 'text-red-400 bg-red-400/10 border-red-400/20',       icon: AlertTriangle, label: 'Cancelled' },
}

export default function BillingPage() {
  const { data: tenant } = useQuery({ queryKey: ['tenant'], queryFn: billingApi.tenant })
  const { data: usage }  = useQuery({ queryKey: ['billing-usage'], queryFn: billingApi.usage })

  const openPortal = async () => {
    const r = await billingApi.portal()
    if (r.url) window.open(r.url, '_blank')
  }

  if (!tenant) return <div className="flex items-center justify-center py-24 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /></div>

  const st = STATUS_CFG[tenant.status] || STATUS_CFG.active
  const StatusIcon = st.icon
  const aiPct = tenant.max_ai_calls_month > 0 ? (tenant.ai_calls_this_month / tenant.max_ai_calls_month) * 100 : 0

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><CreditCard size={20} className="text-gold" /> Billing & Subscription</h1>
        <p className="text-sm text-surface-muted mt-0.5">{tenant.org_name}</p>
      </div>

      {/* Status banner */}
      {(tenant.status === 'trial' || tenant.status === 'past_due') && (
        <div className={cn('flex items-center gap-3 p-4 rounded-xl border mb-6', st.color)}>
          <StatusIcon size={16} className="flex-shrink-0" />
          <div className="flex-1">
            {tenant.status === 'trial' && (
              <p className="text-sm font-semibold">Trial expires {new Date(tenant.trial_ends_at).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}</p>
            )}
            {tenant.status === 'past_due' && (
              <p className="text-sm font-semibold">Payment failed — update your payment method to keep access</p>
            )}
          </div>
          {tenant.status === 'trial' && (
            <Link href="/pricing" className="btn-primary text-xs py-1.5 flex-shrink-0">Upgrade now</Link>
          )}
          {tenant.status === 'past_due' && (
            <button onClick={openPortal} className="btn-primary text-xs py-1.5 flex-shrink-0">Fix payment</button>
          )}
        </div>
      )}

      {/* Current plan */}
      <div className="card p-6 mb-5">
        <div className="flex items-start justify-between gap-4 mb-5">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className={cn('text-xs font-semibold px-2.5 py-1 rounded-full border', st.color)}>
                <span className="flex items-center gap-1.5"><StatusIcon size={11} />{st.label}</span>
              </span>
            </div>
            <h3 className="text-xl font-bold text-white capitalize mt-2">{tenant.plan.replace(/_/g, ' ')} Plan</h3>
          </div>
          <button onClick={openPortal} className="btn-secondary text-sm gap-2 flex-shrink-0">
            <CreditCard size={14} /> Manage Billing <ArrowUpRight size={12} />
          </button>
        </div>
        <div className="grid grid-cols-2 gap-4">
          {(PLAN_FEATURES[tenant.plan] || []).map((f, i) => (
            <div key={i} className="flex items-center gap-2 text-sm text-white/80">
              <CheckCircle size={13} className="text-gold flex-shrink-0" /> {f}
            </div>
          ))}
        </div>
        {tenant.current_period_end && tenant.status === 'active' && (
          <p className="text-xs text-surface-muted mt-4">Next billing date: {new Date(tenant.current_period_end).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}</p>
        )}
      </div>

      {/* Usage */}
      <div className="card p-5 mb-5">
        <div className="flex items-center gap-2 mb-4">
          <Zap size={14} className="text-gold" />
          <h3 className="text-sm font-semibold text-white">AI Usage This Month</h3>
        </div>
        <div className="flex items-center justify-between text-sm mb-2">
          <span className="text-surface-muted">AI Calls</span>
          <span className="font-semibold text-white tabular-nums">
            {tenant.ai_calls_this_month.toLocaleString()} / {tenant.max_ai_calls_month === -1 ? 'Unlimited' : tenant.max_ai_calls_month.toLocaleString()}
          </span>
        </div>
        {tenant.max_ai_calls_month !== -1 && (
          <div className="h-2 bg-navy-500 rounded-full overflow-hidden">
            <div className={cn('h-full rounded-full transition-all',
              aiPct >= 90 ? 'bg-red-400' : aiPct >= 70 ? 'bg-orange-400' : 'bg-gold')}
              style={{ width: `${Math.min(aiPct, 100)}%` }} />
          </div>
        )}
        {aiPct >= 80 && tenant.max_ai_calls_month !== -1 && (
          <p className="text-xs text-orange-400 mt-2 flex items-center gap-1"><AlertTriangle size={11} />Approaching monthly limit — consider upgrading</p>
        )}
      </div>

      {/* Team & facilities */}
      <div className="grid grid-cols-2 gap-4">
        <div className="card p-4">
          <p className="text-xs text-surface-muted mb-1">Team Members</p>
          <p className="text-2xl font-bold text-white">— / {tenant.max_users === -1 ? '∞' : tenant.max_users}</p>
          <Link href="/settings/team" className="text-xs text-gold hover:underline mt-1 inline-block">Manage team →</Link>
        </div>
        <div className="card p-4">
          <p className="text-xs text-surface-muted mb-1">Facilities</p>
          <p className="text-2xl font-bold text-white">— / {tenant.max_facilities === -1 ? '∞' : tenant.max_facilities}</p>
          <Link href="/facilities" className="text-xs text-gold hover:underline mt-1 inline-block">Manage facilities →</Link>
        </div>
      </div>

      {/* Upgrade CTA */}
      {tenant.plan === 'starter' && (
        <div className="card mt-5 p-5 border-gold/20 bg-gold/5">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-sm font-semibold text-white mb-1">Unlock all 8 AI modules</p>
              <p className="text-xs text-surface-muted">Upgrade to Professional for Court & Turf AI, Replay AI, Membership churn scoring, and more.</p>
            </div>
            <Link href="/pricing" className="btn-primary text-sm flex-shrink-0">Upgrade →</Link>
          </div>
        </div>
      )}
    </div>
  )
}
