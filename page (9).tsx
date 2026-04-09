'use client'

import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Play, Rewind, Film, Trophy, Calendar, DollarSign, Zap,
  Brain, RefreshCw, ChevronRight, BarChart2, TrendingUp,
  Star, Sparkles, Clock, Users, AlertTriangle, CheckCircle,
  ArrowRight, Layers, Activity, Target, Repeat,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'

// ── Types ─────────────────────────────────────────────────────────────────────
interface ReplayMoment { timestamp: string; event_type: string; title: string; detail: string; value?: number; significance: string }
interface FeedItem { id: string; timestamp: string; domain: string; event_type: string; title: string; detail: string; value?: number; icon: string }
interface HourlyBeat { hour: number; label: string; bookings: number; revenue: number; sports: string[]; peak: boolean; annotation?: string }
interface SessionReplay { date: string; day_of_week: string; total_bookings: number; confirmed: number; cancelled: number; waitlisted: number; total_revenue: number; peak_hour: number; dead_hours: number; top_sport?: string; top_facility?: string; timeline: HourlyBeat[]; moments: ReplayMoment[]; ai_narrative: string; generated_at: string }
interface RevenueBeat { date: string; total: number; delta: number; category_breakdown: Record<string, number>; driver: string; anomaly: boolean }
interface RevenueReplay { period_start: string; period_end: string; total_revenue: number; daily_avg: number; best_day: string; best_day_revenue: number; worst_day: string; worst_day_revenue: number; top_category: string; category_totals: Record<string, number>; trajectory: string; beats: RevenueBeat[]; moments: ReplayMoment[]; ai_narrative: string }
interface TournamentReplay { tournament_id: string; tournament_name: string; sport: string; format: string; dates: string; teams_count: number; games_played: number; champion?: string; runner_up?: string; highest_score?: string; closest_game?: string; total_goals: number; avg_margin: number; upset_count: number; revenue_actual?: number; rounds: any[]; moments: ReplayMoment[]; ai_narrative: string }
interface EventRecap { event_id: string; event_name: string; sport: string; category: string; dates: string; expected_attendance?: number; actual_attendance?: number; attendance_delta?: number; attendance_pct?: number; revenue_actual: number; economic_impact: number; moments: ReplayMoment[]; ai_narrative: string; lessons_learned: string[]; next_edition_rec: string[] }
interface HighlightReel { period_start: string; period_end: string; title: string; subtitle: string; chapters: {chapter:string;headline:string;body:string;emoji?:string}[]; top_moments: ReplayMoment[]; closing_line: string }
interface ComparisonReplay { period_a: any; period_b: any; revenue_delta: number; revenue_delta_pct: number; booking_delta: number; ai_analysis: string; winner: string; key_differences: string[] }

// ── API ───────────────────────────────────────────────────────────────────────
const replayApi = {
  feed:         () => api.get<FeedItem[]>('/api/replay-ai/feed').then(r => r.data),
  session:      (date: string) => api.post<SessionReplay>(`/api/replay-ai/session/${date}`).then(r => r.data),
  revenue:      (d: any) => api.post<RevenueReplay>('/api/replay-ai/revenue', d).then(r => r.data),
  tournament:   (id: string) => api.post<TournamentReplay>(`/api/replay-ai/tournament/${id}`).then(r => r.data),
  event:        (id: string) => api.post<EventRecap>(`/api/replay-ai/event/${id}`).then(r => r.data),
  highlight:    (d: any) => api.post<HighlightReel>('/api/replay-ai/highlight-reel', d).then(r => r.data),
  compare:      (d: any) => api.post<ComparisonReplay>('/api/replay-ai/compare', d).then(r => r.data),
  tournaments:  () => api.get('/api/tournaments/').then(r => r.data),
  events:       () => api.get('/api/events/').then(r => r.data),
}

// ── Helpers ───────────────────────────────────────────────────────────────────
const fmt = (n: number) => n >= 1_000_000 ? `$${(n/1_000_000).toFixed(1)}M` : n >= 1_000 ? `$${(n/1_000).toFixed(0)}K` : `$${n.toFixed(0)}`
const today = () => new Date().toISOString().split('T')[0]
const daysAgo = (n: number) => { const d = new Date(); d.setDate(d.getDate()-n); return d.toISOString().split('T')[0] }

const SIG_CFG = {
  landmark: { color: 'text-gold border-gold/30 bg-gold/10', dot: 'bg-gold' },
  high:     { color: 'text-white border-surface-border bg-navy-500', dot: 'bg-green-400' },
  medium:   { color: 'text-white/70 border-surface-border/50 bg-navy-500/50', dot: 'bg-blue-400' },
  low:      { color: 'text-surface-muted border-surface-border/30 bg-navy-500/30', dot: 'bg-surface-muted' },
}
const TRAJ_CFG = {
  rising:   { color: 'text-green-400', icon: TrendingUp, label: 'Rising' },
  falling:  { color: 'text-red-400',   icon: TrendingUp, label: 'Falling' },
  stable:   { color: 'text-blue-400',  icon: Activity,   label: 'Stable' },
  volatile: { color: 'text-orange-400',icon: Zap,        label: 'Volatile' },
}
const DOMAIN_ICON: Record<string, string> = {
  booking: '📅', revenue: '💰', member: '👤', tournament: '🏆', event: '📍',
}

// ── Moment Card ───────────────────────────────────────────────────────────────
function MomentCard({ m }: { m: ReplayMoment }) {
  const cfg = SIG_CFG[m.significance as keyof typeof SIG_CFG] || SIG_CFG.medium
  return (
    <div className={cn('rounded-xl border p-3 flex items-start gap-3', cfg.color)}>
      <span className={cn('w-2 h-2 rounded-full flex-shrink-0 mt-1.5', cfg.dot)} />
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2 mb-0.5">
          <p className="text-sm font-semibold truncate">{m.title}</p>
          <span className="text-xs opacity-60 flex-shrink-0">{m.timestamp}</span>
        </div>
        <p className="text-xs opacity-80 leading-relaxed">{m.detail}</p>
      </div>
    </div>
  )
}

// ── AI Narrative Box ──────────────────────────────────────────────────────────
function AIBox({ text, label = 'AI Narrative' }: { text: string; label?: string }) {
  return (
    <div className="rounded-xl bg-gold/5 border border-gold/20 p-4">
      <p className="text-xs font-semibold text-gold uppercase tracking-wide flex items-center gap-1.5 mb-2">
        <Brain size={12} />{label}
      </p>
      <p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{text}</p>
    </div>
  )
}

// ── Activity Feed ─────────────────────────────────────────────────────────────
function ActivityFeed() {
  const { data: feed, isLoading } = useQuery({ queryKey: ['replay-feed'], queryFn: replayApi.feed, refetchInterval: 60_000 })
  const [domain, setDomain] = useState<string>('all')
  const domains = ['all', 'booking', 'revenue', 'member', 'tournament']
  const filtered = (feed || []).filter(f => domain === 'all' || f.domain === domain)

  return (
    <div className="space-y-4">
      {/* Domain filter */}
      <div className="flex gap-1 flex-wrap">
        {domains.map(d => (
          <button key={d} onClick={() => setDomain(d)}
            className={cn('px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition-colors',
              domain === d ? 'bg-gold text-navy-dark' : 'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>
            {d === 'all' ? 'All Activity' : d}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-12 gap-2 text-surface-muted">
          <RefreshCw size={16} className="animate-spin" /><span>Loading feed…</span>
        </div>
      ) : (
        <div className="space-y-1.5 max-h-[600px] overflow-y-auto">
          {filtered.map(item => (
            <div key={item.id} className="flex items-start gap-3 p-3 rounded-xl bg-navy-500 border border-surface-border hover:border-gold/20 transition-colors">
              <span className="text-lg flex-shrink-0 leading-none mt-0.5">{item.icon}</span>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-2 mb-0.5">
                  <p className="text-sm font-medium text-white truncate">{item.title}</p>
                  {item.value && <span className="text-xs font-bold text-gold flex-shrink-0">{fmt(item.value)}</span>}
                </div>
                <p className="text-xs text-surface-muted">{item.detail}</p>
                <p className="text-xs text-surface-muted/60 mt-0.5">{new Date(item.timestamp).toLocaleString('en-US', {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})}</p>
              </div>
            </div>
          ))}
          {filtered.length === 0 && <div className="text-center py-8 text-surface-muted text-sm">No recent activity</div>}
        </div>
      )}
    </div>
  )
}

// ── Session Replay ────────────────────────────────────────────────────────────
function SessionReplayView() {
  const [date, setDate] = useState(daysAgo(1))
  const [running, setRunning] = useState(false)
  const [data, setData] = useState<SessionReplay|null>(null)

  const run = async () => {
    setRunning(true)
    try { setData(await replayApi.session(date)) } finally { setRunning(false) }
  }

  const maxBookings = data ? Math.max(...data.timeline.map(h => h.bookings), 1) : 1

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <input type="date" value={date} onChange={e => setDate(e.target.value)} className="input w-44" />
        <button onClick={run} disabled={running} className="btn-primary gap-2">
          {running ? <><RefreshCw size={14} className="animate-spin"/>Replaying…</> : <><Play size={14}/>Replay Session</>}
        </button>
      </div>

      {data && (
        <div className="space-y-5 animate-slide-up">
          {/* KPIs */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {[
              { label: 'Confirmed', value: String(data.confirmed), color: 'text-green-400' },
              { label: 'Waitlisted', value: String(data.waitlisted), color: 'text-gold' },
              { label: 'Cancelled', value: String(data.cancelled), color: 'text-red-400' },
              { label: 'Revenue', value: fmt(data.total_revenue), color: 'text-white' },
              { label: 'Dead Hours', value: String(data.dead_hours), color: 'text-surface-muted' },
            ].map(({ label, value, color }) => (
              <div key={label} className="card p-3 text-center">
                <p className="text-xs text-surface-muted mb-1">{label}</p>
                <p className={cn('text-xl font-bold tabular-nums', color)}>{value}</p>
              </div>
            ))}
          </div>

          {/* Timeline */}
          <div className="card overflow-hidden">
            <div className="px-4 py-3 border-b border-surface-border flex items-center gap-2">
              <Clock size={13} className="text-gold" />
              <h3 className="text-sm font-semibold text-white">{data.day_of_week} Timeline · {data.date}</h3>
            </div>
            <div className="p-4">
              <div className="flex items-end gap-1 h-24">
                {data.timeline.map(slot => {
                  const height = (slot.bookings / maxBookings) * 100
                  const barColor = slot.peak ? 'bg-gold' : slot.bookings > 0 ? 'bg-blue-400/70' : 'bg-navy-500'
                  return (
                    <div key={slot.hour} className="flex-1 flex flex-col items-center gap-1 group relative"
                      title={`${slot.label}: ${slot.bookings} bookings · ${fmt(slot.revenue)}`}>
                      <div className="w-full rounded-t transition-all" style={{ height: `${Math.max(height, slot.bookings > 0 ? 8 : 2)}%`, background: 'transparent' }}>
                        <div className={cn('w-full rounded-t', barColor)} style={{ height: `${Math.max(height, slot.bookings > 0 ? 8 : 2)}%` }} />
                      </div>
                    </div>
                  )
                })}
              </div>
              {/* Hour labels */}
              <div className="flex items-center gap-1 mt-1">
                {data.timeline.filter((_, i) => i % 2 === 0).map(slot => (
                  <div key={slot.hour} className="flex-1 text-center" style={{ flex: '2 1 0' }}>
                    <span className={cn('text-xs', slot.peak ? 'text-gold' : 'text-surface-muted/60')}>{slot.hour}</span>
                  </div>
                ))}
              </div>
              <div className="flex items-center gap-4 mt-3 text-xs text-surface-muted">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-sm bg-gold inline-block" /> Peak (5–10pm)</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-sm bg-blue-400/70 inline-block" /> Active</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-sm bg-navy-500 inline-block" /> Empty</span>
                <span className="ml-auto">Peak: {data.peak_hour}:00 · Top sport: {data.top_sport}</span>
              </div>
            </div>
          </div>

          <AIBox text={data.ai_narrative} label="Session Narrative" />
          {data.moments.length > 0 && (
            <div className="space-y-2">{data.moments.map((m, i) => <MomentCard key={i} m={m} />)}</div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Revenue Replay ────────────────────────────────────────────────────────────
function RevenueReplayView() {
  const [startDate, setStart] = useState(daysAgo(30))
  const [endDate, setEnd]     = useState(today())
  const [running, setRunning] = useState(false)
  const [data, setData]       = useState<RevenueReplay|null>(null)

  const run = async () => {
    setRunning(true)
    try { setData(await replayApi.revenue({ start_date: startDate, end_date: endDate })) }
    finally { setRunning(false) }
  }

  const TrajIcon = data ? TRAJ_CFG[data.trajectory as keyof typeof TRAJ_CFG]?.icon || TrendingUp : TrendingUp
  const trajColor = data ? TRAJ_CFG[data.trajectory as keyof typeof TRAJ_CFG]?.color || 'text-white' : 'text-white'
  const maxRev = data ? Math.max(...data.beats.map(b => b.total), 1) : 1

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3 flex-wrap">
        <input type="date" value={startDate} onChange={e => setStart(e.target.value)} className="input w-40 text-sm" />
        <span className="text-surface-muted text-sm">→</span>
        <input type="date" value={endDate} onChange={e => setEnd(e.target.value)} className="input w-40 text-sm" />
        <button onClick={run} disabled={running} className="btn-primary gap-2">
          {running ? <><RefreshCw size={14} className="animate-spin"/>Replaying…</> : <><Rewind size={14}/>Replay Revenue</>}
        </button>
      </div>

      {data && (
        <div className="space-y-5 animate-slide-up">
          {/* Header stats */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="card p-4 border-gold/30 bg-gold/5">
              <p className="text-xs text-gold mb-1">Total Revenue</p>
              <p className="text-2xl font-bold text-gold tabular-nums">{fmt(data.total_revenue)}</p>
            </div>
            <div className="card p-4">
              <p className="text-xs text-surface-muted mb-1">Daily Average</p>
              <p className="text-2xl font-bold text-white tabular-nums">{fmt(data.daily_avg)}</p>
            </div>
            <div className="card p-4 border-green-400/20 bg-green-400/5">
              <p className="text-xs text-green-400 mb-1">Best Day</p>
              <p className="text-xl font-bold text-green-400 tabular-nums">{fmt(data.best_day_revenue)}</p>
              <p className="text-xs text-surface-muted">{new Date(data.best_day).toLocaleDateString('en-US',{month:'short',day:'numeric'})}</p>
            </div>
            <div className={cn('card p-4', `border-opacity-20 bg-opacity-5`)}>
              <div className="flex items-center gap-1.5 mb-1">
                <TrajIcon size={12} className={trajColor} />
                <p className={cn('text-xs font-semibold', trajColor)}>Trajectory</p>
              </div>
              <p className={cn('text-xl font-bold capitalize', trajColor)}>{data.trajectory}</p>
            </div>
          </div>

          {/* Revenue bars */}
          <div className="card p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-white">Daily Revenue</h3>
              <span className="text-xs text-surface-muted">{data.beats.length} days</span>
            </div>
            <div className="flex items-end gap-0.5 h-20">
              {data.beats.map(b => {
                const h = (b.total / maxRev) * 100
                return (
                  <div key={b.date} className="flex-1 relative group" title={`${new Date(b.date).toLocaleDateString('en-US',{month:'short',day:'numeric'})}: ${fmt(b.total)} · ${b.driver}`}>
                    <div className={cn('w-full rounded-t transition-all',
                      b.anomaly && b.delta > 0 ? 'bg-green-400' : b.anomaly ? 'bg-red-400/70' : 'bg-gold/60')}
                      style={{ height: `${Math.max(h, 3)}%` }} />
                  </div>
                )
              })}
            </div>
            {/* Category breakdown */}
            <div className="mt-4 flex flex-wrap gap-2">
              {Object.entries(data.category_totals).sort((a,b) => b[1]-a[1]).slice(0,6).map(([cat, amt]) => (
                <div key={cat} className="flex items-center gap-1.5 text-xs">
                  <span className="font-medium text-white capitalize">{cat.replace(/_/g,' ')}</span>
                  <span className="text-surface-muted">{fmt(amt)}</span>
                </div>
              ))}
            </div>
          </div>

          <AIBox text={data.ai_narrative} label="Revenue Narrative" />
          {data.moments.length > 0 && <div className="space-y-2">{data.moments.map((m,i)=><MomentCard key={i} m={m}/>)}</div>}
        </div>
      )}
    </div>
  )
}

// ── Tournament Replay ─────────────────────────────────────────────────────────
function TournamentReplayView() {
  const { data: tournaments } = useQuery({ queryKey: ['tournaments'], queryFn: replayApi.tournaments })
  const [selectedId, setSelectedId] = useState('')
  const [running, setRunning] = useState(false)
  const [data, setData] = useState<TournamentReplay|null>(null)
  const [showRounds, setShowRounds] = useState(false)

  const run = async () => {
    if (!selectedId) return
    setRunning(true)
    try { setData(await replayApi.tournament(selectedId)) } finally { setRunning(false) }
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <select className="input flex-1" value={selectedId} onChange={e => setSelectedId(e.target.value)}>
          <option value="">Select tournament…</option>
          {(tournaments || []).map((t: any) => (
            <option key={t.id} value={t.id}>{t.name} · {t.sport} · {t.status}</option>
          ))}
        </select>
        <button onClick={run} disabled={running || !selectedId} className="btn-primary gap-2">
          {running ? <><RefreshCw size={14} className="animate-spin"/>Replaying…</> : <><Trophy size={14}/>Replay Tournament</>}
        </button>
      </div>

      {data && (
        <div className="space-y-5 animate-slide-up">
          {/* Header */}
          <div className="card p-5">
            <h2 className="text-xl font-bold text-white mb-1">{data.tournament_name}</h2>
            <p className="text-sm text-surface-muted">{data.sport} · {data.format.replace(/_/g,' ')} · {data.dates}</p>
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-3 mt-4">
              {[
                { label: 'Teams', value: String(data.teams_count) },
                { label: 'Games', value: String(data.games_played) },
                { label: 'Goals', value: String(data.total_goals) },
                { label: 'Avg Margin', value: `${data.avg_margin.toFixed(1)}` },
                { label: 'Upsets', value: String(data.upset_count) },
                { label: 'Revenue', value: data.revenue_actual ? fmt(data.revenue_actual) : '—' },
              ].map(({ label, value }) => (
                <div key={label} className="text-center">
                  <p className="text-xs text-surface-muted">{label}</p>
                  <p className="text-lg font-bold text-white tabular-nums">{value}</p>
                </div>
              ))}
            </div>
            {(data.champion || data.runner_up) && (
              <div className="flex items-center gap-4 mt-4 pt-4 border-t border-surface-border">
                {data.champion && <div className="flex items-center gap-2"><span className="text-xl">🏆</span><div><p className="text-xs text-gold font-semibold">Champion</p><p className="text-sm font-bold text-white">{data.champion}</p></div></div>}
                {data.runner_up && <div className="flex items-center gap-2"><span className="text-xl">🥈</span><div><p className="text-xs text-surface-muted">Runner-up</p><p className="text-sm font-medium text-white">{data.runner_up}</p></div></div>}
              </div>
            )}
          </div>

          {/* Moments */}
          {data.moments.length > 0 && (
            <div className="space-y-2">{data.moments.map((m,i)=><MomentCard key={i} m={m}/>)}</div>
          )}

          {/* AI Narrative */}
          <AIBox text={data.ai_narrative} label="Tournament Narrative" />

          {/* Rounds toggle */}
          <button onClick={() => setShowRounds(v => !v)} className="btn-ghost w-full justify-between">
            <span>View Bracket / Round Data</span>
            <ChevronRight size={14} className={cn('transition-transform', showRounds && 'rotate-90')} />
          </button>

          {showRounds && data.rounds.map((round: any) => (
            <div key={round.round_name} className="card overflow-hidden">
              <div className="px-4 py-2.5 bg-navy-500 border-b border-surface-border flex items-center justify-between">
                <p className="text-sm font-semibold text-white">{round.round_name}</p>
                <span className="text-xs text-surface-muted">{round.games.length} games</span>
              </div>
              {round.games.map((g: any) => (
                <div key={g.game_number} className="flex items-center gap-4 px-4 py-2.5 border-b border-surface-border/50 last:border-0 hover:bg-navy-500/20">
                  <span className="text-xs text-surface-muted w-12 flex-shrink-0">Ct {g.court} · {g.time}</span>
                  <span className={cn('text-sm flex-1 text-right', g.winner===g.team_a?'text-gold font-semibold':'text-white')}>{g.team_a}</span>
                  <span className="text-sm font-bold tabular-nums text-white w-12 text-center">{g.score}</span>
                  <span className={cn('text-sm flex-1', g.winner===g.team_b?'text-gold font-semibold':'text-white')}>{g.team_b}</span>
                  {g.status === 'completed' ? <CheckCircle size={12} className="text-green-400 flex-shrink-0" /> : <Clock size={12} className="text-surface-muted flex-shrink-0" />}
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Highlight Reel ────────────────────────────────────────────────────────────
function HighlightReelView() {
  const [startDate, setStart] = useState(daysAgo(30))
  const [endDate, setEnd]     = useState(today())
  const [focus, setFocus]     = useState('all')
  const [running, setRunning] = useState(false)
  const [data, setData]       = useState<HighlightReel|null>(null)

  const run = async () => {
    setRunning(true)
    try { setData(await replayApi.highlight({ start_date: startDate, end_date: endDate, focus })) }
    finally { setRunning(false) }
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div>
          <label className="block text-xs text-surface-muted uppercase tracking-wide mb-1.5 font-medium">Start</label>
          <input type="date" value={startDate} onChange={e => setStart(e.target.value)} className="input" />
        </div>
        <div>
          <label className="block text-xs text-surface-muted uppercase tracking-wide mb-1.5 font-medium">End</label>
          <input type="date" value={endDate} onChange={e => setEnd(e.target.value)} className="input" />
        </div>
        <div>
          <label className="block text-xs text-surface-muted uppercase tracking-wide mb-1.5 font-medium">Focus</label>
          <select className="input" value={focus} onChange={e => setFocus(e.target.value)}>
            {['all','revenue','tournaments','membership','operations'].map(f => <option key={f} value={f} className="capitalize">{f}</option>)}
          </select>
        </div>
        <div className="flex items-end">
          <button onClick={run} disabled={running} className="btn-primary w-full gap-2 py-2.5">
            {running ? <><RefreshCw size={14} className="animate-spin"/>Generating…</> : <><Sparkles size={14}/>Generate Reel</>}
          </button>
        </div>
      </div>

      {data && (
        <div className="space-y-5 animate-slide-up">
          {/* Title card */}
          <div className="card p-6 border-gold/30 bg-gold/5 text-center">
            <p className="text-xs text-gold uppercase tracking-widest font-semibold mb-2">NXS Highlight Reel</p>
            <h2 className="text-2xl font-bold text-white mb-1">{data.title}</h2>
            <p className="text-sm text-surface-muted">{data.subtitle}</p>
          </div>

          {/* Chapters */}
          <div className="space-y-3">
            {data.chapters.map((ch, i) => (
              <div key={i} className="card p-5">
                <div className="flex items-start gap-4">
                  <div className="text-3xl flex-shrink-0">{ch.emoji || '⭐'}</div>
                  <div>
                    <p className="text-xs text-surface-muted uppercase tracking-wide font-medium mb-1">{ch.chapter}</p>
                    <h3 className="text-base font-bold text-white mb-2">{ch.headline}</h3>
                    <p className="text-sm text-white/80 leading-relaxed">{ch.body}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Top moments */}
          {data.top_moments.length > 0 && (
            <div className="space-y-2">{data.top_moments.map((m,i) => <MomentCard key={i} m={m} />)}</div>
          )}

          {/* Closing line */}
          <div className="card p-4 text-center border-gold/20">
            <p className="text-sm text-gold font-semibold italic">"{data.closing_line}"</p>
          </div>
        </div>
      )}
    </div>
  )
}

// ── Period Comparison ─────────────────────────────────────────────────────────
function ComparisonView() {
  const [aStart, setAS] = useState(daysAgo(60))
  const [aEnd,   setAE] = useState(daysAgo(31))
  const [bStart, setBS] = useState(daysAgo(30))
  const [bEnd,   setBE] = useState(today())
  const [running, setRunning] = useState(false)
  const [data, setData] = useState<ComparisonReplay|null>(null)

  const run = async () => {
    setRunning(true)
    try { setData(await replayApi.compare({ period_a_start: aStart, period_a_end: aEnd, period_b_start: bStart, period_b_end: bEnd })) }
    finally { setRunning(false) }
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4">
        {[{label:'Period A', s:aStart, e:aEnd, setS:setAS, setE:setAE, color:'text-blue-400'}, {label:'Period B', s:bStart, e:bEnd, setS:setBS, setE:setBE, color:'text-gold'}].map(p => (
          <div key={p.label} className="card p-4 space-y-3">
            <p className={cn('text-xs font-semibold uppercase tracking-wide', p.color)}>{p.label}</p>
            <div className="flex gap-2">
              <input type="date" value={p.s} onChange={e => p.setS(e.target.value)} className="input text-sm flex-1" />
              <input type="date" value={p.e} onChange={e => p.setE(e.target.value)} className="input text-sm flex-1" />
            </div>
          </div>
        ))}
      </div>
      <button onClick={run} disabled={running} className="btn-primary w-full gap-2 py-3">
        {running ? <><RefreshCw size={15} className="animate-spin"/>Comparing…</> : <><Repeat size={15}/>Compare Periods</>}
      </button>

      {data && (
        <div className="space-y-5 animate-slide-up">
          <div className="grid grid-cols-2 gap-4">
            {[{label:'Period A', snap:data.period_a, color:'text-blue-400', winner: data.winner==='period_a'}, {label:'Period B', snap:data.period_b, color:'text-gold', winner: data.winner==='period_b'}].map(p => (
              <div key={p.label} className={cn('card p-5', p.winner && 'border-green-400/30 bg-green-400/5')}>
                <div className="flex items-center justify-between mb-3">
                  <p className={cn('text-xs font-semibold uppercase tracking-wide', p.color)}>{p.label}</p>
                  {p.winner && <span className="text-xs font-bold text-green-400">Winner</span>}
                </div>
                <p className="text-xs text-surface-muted mb-4">{p.snap.period}</p>
                {[['Revenue', `$${p.snap.revenue.toLocaleString()}`], ['Bookings', String(p.snap.bookings)], ['New Members', String(p.snap.new_members)], ['Events', String(p.snap.events)], ['Top Sport', p.snap.top_sport || '—']].map(([label, value]) => (
                  <div key={label} className="flex justify-between text-sm py-1.5 border-b border-surface-border/50 last:border-0">
                    <span className="text-surface-muted">{label}</span>
                    <span className="font-medium text-white">{value}</span>
                  </div>
                ))}
              </div>
            ))}
          </div>

          {/* Delta */}
          <div className={cn('card p-4 text-center', data.revenue_delta >= 0 ? 'border-green-400/20 bg-green-400/5' : 'border-red-400/20 bg-red-400/5')}>
            <p className="text-xs text-surface-muted mb-1">Revenue Change</p>
            <p className={cn('text-3xl font-bold tabular-nums', data.revenue_delta >= 0 ? 'text-green-400' : 'text-red-400')}>
              {data.revenue_delta >= 0 ? '+' : ''}{data.revenue_delta_pct.toFixed(1)}%
            </p>
            <p className="text-sm text-surface-muted">{data.revenue_delta >= 0 ? '+' : ''}{fmt(Math.abs(data.revenue_delta))} · {data.booking_delta >= 0 ? '+' : ''}{data.booking_delta} bookings</p>
          </div>

          <AIBox text={data.ai_analysis} label="Comparison Analysis" />

          {data.key_differences.length > 0 && (
            <div className="card-raised p-4">
              <p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3">Key Differences</p>
              <ul className="space-y-2">
                {data.key_differences.map((d, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-white/80">
                    <ChevronRight size={13} className="text-gold flex-shrink-0 mt-0.5" />{d}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
const TABS = [
  { key: 'feed',        label: 'Live Feed',         icon: Activity },
  { key: 'session',     label: 'Session Replay',    icon: Clock    },
  { key: 'revenue',     label: 'Revenue Replay',    icon: DollarSign },
  { key: 'tournament',  label: 'Tournament Replay', icon: Trophy   },
  { key: 'highlight',   label: 'Highlight Reel',    icon: Sparkles },
  { key: 'compare',     label: 'Compare Periods',   icon: Repeat   },
]

export default function ReplayAIPage() {
  const [tab, setTab] = useState('feed')

  return (
    <div className="flex flex-col min-h-full">
      {/* Header */}
      <div className="px-6 pt-6 pb-4 border-b border-surface-border">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2">
              <Film size={22} className="text-gold" /> Replay AI
            </h1>
            <p className="text-sm text-surface-muted mt-0.5">
              Live activity feed · Session replay · Revenue walkthrough · Tournament narratives · Highlight reels
            </p>
          </div>
          <span className="text-xs px-3 py-1.5 rounded-full bg-gold/10 text-gold font-semibold border border-gold/20 flex items-center gap-1.5">
            <Brain size={12} /> Claude-Powered
          </span>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-surface-border overflow-x-auto">
        {TABS.map(({ key, label, icon: Icon }) => (
          <button key={key} onClick={() => setTab(key)}
            className={cn(
              'flex items-center gap-2 px-5 py-3 text-xs font-semibold uppercase tracking-wide whitespace-nowrap transition-colors border-b-2',
              tab === key ? 'text-gold border-gold' : 'text-surface-muted hover:text-white border-transparent'
            )}>
            <Icon size={13} />{label}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-6">
        {tab === 'feed'       && <ActivityFeed />}
        {tab === 'session'    && <SessionReplayView />}
        {tab === 'revenue'    && <RevenueReplayView />}
        {tab === 'tournament' && <TournamentReplayView />}
        {tab === 'highlight'  && <HighlightReelView />}
        {tab === 'compare'    && <ComparisonView />}
      </div>
    </div>
  )
}
