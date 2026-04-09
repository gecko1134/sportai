'use client'

import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Heart, Star, Users, DollarSign, Brain, Zap, RefreshCw,
  Plus, ChevronRight, CheckCircle, AlertTriangle, Clock,
  FileText, Sparkles, Target, TrendingUp, Shield,
  BookOpen, Award, Gift, BarChart2, Layers, ArrowUpRight,
  Trophy, Zap as ZapIcon, Play, Music, Instagram,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'

// ── Types ─────────────────────────────────────────────────────────────────────
type ScholarshipStatus = 'applied'|'under_review'|'approved'|'awarded'|'declined'|'waitlisted'|'expired'
type ScholarshipType = 'full_membership'|'partial_membership'|'camp_clinic'|'league_season'|'training'|'equipment'|'transportation'|'multi_year'
type ProgramCategory = 'youth_league'|'free_play'|'community_clinic'|'adaptive_sports'|'senior_wellness'|'after_school'|'summer_camp'|'elite_pathway'|'academic_sports'|'health_wellness'
type DonorTier = 'founding_patron'|'champion'|'ambassador'|'advocate'|'supporter'|'friend'

interface FoundationSummary {
  total_scholarships_active: number; scholarships_pending_review: number; total_awarded_ytd: number
  total_youth_served_ytd: number; active_programs: number; total_subsidy_committed: number
  equipment_pieces_distributed: number; total_donors: number; total_raised_ytd: number
  recurring_donors: number; donors_at_risk: number; grants_funding_programs: number
  open_grant_pipeline: number; phase1_ytd_revenue: number; phase1_annual_target: number
  phase2_status: string; program_service_ratio: number; ai_impact_headline: string
}
interface Application {
  id: string; applicant_name: string; applicant_age?: number; guardian_email?: string
  school?: string; grade?: string; sport: string; scholarship_type: ScholarshipType
  amount_requested?: number; status: ScholarshipStatus; ai_score?: number
  ai_notes?: string; reviewer_notes?: string; applied_at: string; has_award: boolean
}
interface Program {
  id: string; name: string; category: ProgramCategory; sport?: string; description?: string
  target_age_min?: number; target_age_max?: number; capacity?: number; enrolled: number
  fill_pct: number; cost_per_participant: number; participant_fee: number
  subsidy_per_head: number; total_subsidy: number; youth_served: number
  sessions_per_week: number; grant_funded: boolean; is_active: boolean
}
interface Donor {
  id: string; name: string; donor_type: string; email?: string; tier: DonorTier
  total_given: number; last_gift_date?: string; is_recurring: boolean
  giving_interests?: string; recognition_name?: string; anonymous: boolean
  is_active: boolean; churn_risk?: number; days_since_last_gift?: number; gift_count: number
}
interface Phase2Dashboard {
  status: string; investment_required: number; launch_target_year: number
  revenue_streams: Record<string,number>; year1_revenue_target: number
  year3_revenue_target: number; five_year_revenue: number
  puttview_detail: any; financing_plan: any; ai_narrative: string
}
interface BatchResult { scored: number; updated: number; high_need: number; duration_ms: number }

// ── API ───────────────────────────────────────────────────────────────────────
const fdApi = {
  summary:       () => api.get<FoundationSummary>('/api/foundation/summary').then(r => r.data),
  scholarships:  (p?:any) => api.get<Application[]>('/api/foundation/scholarships', {params:p}).then(r => r.data),
  schStats:      () => api.get('/api/foundation/scholarships/stats').then(r => r.data),
  batchScore:    () => api.post<BatchResult>('/api/foundation/scholarships/batch-score').then(r => r.data),
  letter:        (id:string) => api.post(`/api/foundation/scholarships/${id}/letter`).then(r => r.data),
  story:         (id:string) => api.post(`/api/foundation/story/${id}`).then(r => r.data),
  updateApp:     (id:string, d:any) => api.patch(`/api/foundation/scholarships/${id}`, d).then(r => r.data),
  programs:      () => api.get<Program[]>('/api/foundation/programs').then(r => r.data),
  seedPrograms:  () => api.get('/api/foundation/programs/seed').then(r => r.data),
  programImpact: (id:string) => api.post(`/api/foundation/programs/${id}/impact`).then(r => r.data),
  phase2:        () => api.get<Phase2Dashboard>('/api/foundation/phase2').then(r => r.data),
  donors:        () => api.get<Donor[]>('/api/foundation/donors').then(r => r.data),
  donorRisk:     () => api.post('/api/foundation/donors/batch-risk').then(r => r.data),
  donorLetter:   (id:string, type:string) => api.post(`/api/foundation/donors/${id}/letter`, null, {params:{letter_type:type}}).then(r => r.data),
  impactReport:  (p:any) => api.post('/api/foundation/report/impact', null, {params:p}).then(r => r.data),
  grantAlign:    () => api.post('/api/foundation/report/grant-alignment').then(r => r.data),
  grantProposal: (funder:string, section:string) => api.post(`/api/foundation/grant-proposal/${funder}`, null, {params:{section}}).then(r => r.data),
  equityAnalysis:() => api.post('/api/foundation/equity-analysis').then(r => r.data),
  nilProfile:    (p:any) => api.post(`/api/foundation/nil/${p.athlete_id}/profile`, null, {params:p}).then(r => r.data),
}

// ── Constants ─────────────────────────────────────────────────────────────────
const STATUS_CFG: Record<ScholarshipStatus, {label:string;color:string;bg:string}> = {
  applied:      {label:'Applied',    color:'text-blue-400',   bg:'bg-blue-400/10 border-blue-400/20'},
  under_review: {label:'In Review',  color:'text-gold',       bg:'bg-gold/10 border-gold/20'},
  approved:     {label:'Approved',   color:'text-green-400',  bg:'bg-green-400/10 border-green-400/20'},
  awarded:      {label:'Awarded',    color:'text-green-400',  bg:'bg-green-400/10 border-green-400/20'},
  declined:     {label:'Declined',   color:'text-red-400',    bg:'bg-red-400/10 border-red-400/20'},
  waitlisted:   {label:'Waitlisted', color:'text-yellow-400', bg:'bg-yellow-400/10 border-yellow-400/20'},
  expired:      {label:'Expired',    color:'text-surface-muted',bg:'bg-navy-500 border-surface-border'},
}
const TIER_CFG: Record<DonorTier, {label:string;color:string;emoji:string}> = {
  founding_patron:{label:'Founding Patron $100K+',color:'text-gold',   emoji:'👑'},
  champion:       {label:'Champion $25K+',        color:'text-gold',   emoji:'🏆'},
  ambassador:     {label:'Ambassador $10K+',      color:'text-purple-400',emoji:'⭐'},
  advocate:       {label:'Advocate $2.5K+',       color:'text-blue-400',emoji:'💙'},
  supporter:      {label:'Supporter $500+',       color:'text-green-400',emoji:'🌱'},
  friend:         {label:'Friend',                color:'text-surface-muted',emoji:'🤝'},
}
const PROG_COLORS: Record<string,string> = {
  youth_league:'text-blue-400', free_play:'text-green-400', community_clinic:'text-emerald-400',
  adaptive_sports:'text-gold', senior_wellness:'text-teal-400', after_school:'text-orange-400',
  summer_camp:'text-yellow-400', elite_pathway:'text-red-400', academic_sports:'text-indigo-400', health_wellness:'text-pink-400',
}
const GRANT_FUNDERS = ['IRRRB','MN_DEED','LCCMR','GMRPTC','Community_Foundation','Otto_Bremer']
const fmt = (n:number) => n>=1_000_000?`$${(n/1_000_000).toFixed(1)}M`:n>=1_000?`$${(n/1_000).toFixed(0)}K`:`$${n.toFixed(0)}`

function KPI({label,value,sub,icon:Icon,accent=false,alert=false}:{label:string;value:string;sub?:string;icon:any;accent?:boolean;alert?:boolean}) {
  return (
    <div className={cn('card p-4',accent&&'border-gold/30 bg-gold/5',alert&&'border-red-400/20 bg-red-400/5')}>
      <div className="flex items-center justify-between mb-2">
        <p className="text-xs text-surface-muted uppercase tracking-wider font-medium">{label}</p>
        <Icon size={13} className={accent?'text-gold':alert?'text-red-400':'text-surface-muted'} />
      </div>
      <p className={cn('text-2xl font-bold tabular-nums',accent?'text-gold':alert?'text-red-400':'text-white')}>{value}</p>
      {sub&&<p className="text-xs text-surface-muted mt-0.5">{sub}</p>}
    </div>
  )
}

// ── Phase 1 Pacing Bar ─────────────────────────────────────────────────────────
function PacingBar({ytd, target}: {ytd: number; target: number}) {
  const pct = Math.min(100, (ytd / target) * 100)
  return (
    <div className="card p-4 border-gold/20 bg-gold/5">
      <div className="flex items-center justify-between mb-2">
        <p className="text-xs font-semibold text-gold uppercase tracking-wide">Phase 1 Revenue Pacing</p>
        <span className="text-xs text-surface-muted">Target: {fmt(target)}/yr</span>
      </div>
      <div className="flex items-end gap-2 mb-2">
        <p className="text-2xl font-bold text-white tabular-nums">{fmt(ytd)}</p>
        <p className="text-sm text-surface-muted pb-0.5">YTD</p>
        <p className={cn('text-sm font-bold pb-0.5 ml-auto',pct>=100?'text-green-400':pct>=75?'text-gold':'text-yellow-400')}>{pct.toFixed(0)}%</p>
      </div>
      <div className="h-2 bg-navy-500 rounded-full overflow-hidden">
        <div className={cn('h-full rounded-full transition-all',pct>=100?'bg-green-400':pct>=75?'bg-gold':'bg-yellow-400')} style={{width:`${pct}%`}}/>
      </div>
    </div>
  )
}

// ── Scholarship Queue ─────────────────────────────────────────────────────────
function ScholarshipQueue() {
  const qc = useQueryClient()
  const {data:apps=[],isLoading} = useQuery({queryKey:['fd-apps'],queryFn:()=>fdApi.scholarships()})
  const [filter, setFilter] = useState<ScholarshipStatus|'all'>('all')
  const [scoring, setScoring] = useState(false)
  const [scoreResult, setScoreResult] = useState<BatchResult|null>(null)
  const [selected, setSelected] = useState<Application|null>(null)
  const [letterLoading, setLetterLoading] = useState(false)
  const [letter, setLetter] = useState<string|null>(null)
  const [storyLoading, setStoryLoading] = useState(false)
  const [story, setStory] = useState<string|null>(null)

  const runScore = async () => {
    setScoring(true)
    try {
      const r = await fdApi.batchScore()
      setScoreResult(r)
      qc.invalidateQueries({queryKey:['fd-apps']})
      qc.invalidateQueries({queryKey:['fd-summary']})
    } finally {setScoring(false)}
  }

  const filtered = filter==='all'?apps:apps.filter(a=>a.status===filter)

  return (
    <div className="flex gap-5 h-full">
      <div className="w-80 flex-shrink-0 flex flex-col gap-3">
        <button onClick={runScore} disabled={scoring} className="btn-primary gap-2 py-2.5">
          {scoring?<><RefreshCw size={14} className="animate-spin"/>Scoring…</>:<><Brain size={14}/>AI Batch Score</>}
        </button>
        {scoreResult&&(
          <div className="card p-3 text-xs space-y-1">
            <div className="flex justify-between"><span className="text-surface-muted">Scored</span><span className="text-white">{scoreResult.scored}</span></div>
            <div className="flex justify-between"><span className="text-surface-muted">High need (≥70)</span><span className="text-red-400 font-bold">{scoreResult.high_need}</span></div>
            <div className="flex justify-between"><span className="text-surface-muted">Duration</span><span>{scoreResult.duration_ms}ms</span></div>
          </div>
        )}
        <div className="flex flex-wrap gap-1">
          {(['all','applied','under_review','approved','awarded','declined'] as const).map(f=>(
            <button key={f} onClick={()=>setFilter(f as any)}
              className={cn('px-2.5 py-1 rounded-lg text-xs font-medium transition-colors capitalize',
                filter===f?'bg-gold text-navy-dark':'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>
              {f.replace(/_/g,' ')}
            </button>
          ))}
        </div>
        <div className="flex-1 overflow-y-auto space-y-1.5">
          {isLoading?<div className="flex items-center justify-center py-8 gap-2 text-surface-muted"><RefreshCw size={14} className="animate-spin"/></div>
          :filtered.map(app=>{
            const sc=STATUS_CFG[app.status]
            return (
              <button key={app.id} onClick={()=>{setSelected(app);setLetter(null);setStory(null)}}
                className={cn('w-full text-left p-3 rounded-xl border transition-colors',
                  selected?.id===app.id?'border-gold/40 bg-gold/5':sc.bg,'hover:border-gold/20')}>
                <div className="flex items-center justify-between gap-2 mb-1">
                  <p className="text-sm font-semibold text-white truncate">{app.applicant_name}</p>
                  <span className={cn('text-xs font-medium flex-shrink-0',sc.color)}>{sc.label}</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-surface-muted">
                  <span className="capitalize">{app.sport}</span>
                  {app.applicant_age&&<span>Age {app.applicant_age}</span>}
                  {app.ai_score!=null&&<span className={cn('font-bold ml-auto',app.ai_score>=0.7?'text-red-400':app.ai_score>=0.5?'text-gold':'text-surface-muted')}>{(app.ai_score*100).toFixed(0)}/100</span>}
                </div>
              </button>
            )
          })}
          {filtered.length===0&&<div className="text-center py-8 text-surface-muted text-sm">No applications in this status</div>}
        </div>
      </div>
      {selected?(
        <div className="flex-1 overflow-y-auto space-y-4">
          <div className="card p-5">
            <div className="flex items-start justify-between gap-3 mb-4">
              <div>
                <h3 className="text-lg font-bold text-white">{selected.applicant_name}</h3>
                <p className="text-sm text-surface-muted">{selected.school} · Grade {selected.grade} · Age {selected.applicant_age}</p>
              </div>
              <span className={cn('text-xs font-medium px-2.5 py-1 rounded-full border',STATUS_CFG[selected.status].bg,STATUS_CFG[selected.status].color)}>
                {STATUS_CFG[selected.status].label}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm mb-4">
              <div><p className="text-xs text-surface-muted">Sport</p><p className="font-medium text-white capitalize">{selected.sport}</p></div>
              <div><p className="text-xs text-surface-muted">Type</p><p className="font-medium text-white capitalize">{selected.scholarship_type.replace(/_/g,' ')}</p></div>
              {selected.amount_requested&&<div><p className="text-xs text-surface-muted">Requested</p><p className="font-bold text-gold">{fmt(selected.amount_requested)}</p></div>}
              {selected.ai_score!=null&&<div><p className="text-xs text-surface-muted">AI Need Score</p><p className={cn('font-bold tabular-nums text-lg',selected.ai_score>=0.7?'text-red-400':selected.ai_score>=0.5?'text-gold':'text-green-400')}>{(selected.ai_score*100).toFixed(0)}<span className="text-xs font-normal text-surface-muted">/100</span></p></div>}
            </div>
            {selected.ai_notes&&<div className="rounded-lg bg-gold/5 border border-gold/15 p-3 mb-4"><p className="text-xs font-semibold text-gold mb-1 flex items-center gap-1"><Brain size={11}/>AI Assessment</p><p className="text-xs text-white/80 leading-relaxed">{selected.ai_notes}</p></div>}
            <div className="flex gap-2 flex-wrap">
              <button onClick={async()=>{setLetterLoading(true);try{const r=await fdApi.letter(selected.id);setLetter(r.letter)}finally{setLetterLoading(false)}}} disabled={letterLoading} className="btn-secondary text-xs gap-1.5">
                {letterLoading?<RefreshCw size={11} className="animate-spin"/>:<FileText size={11}/>}{letterLoading?'Writing…':'Generate Letter'}
              </button>
              <button onClick={async()=>{setStoryLoading(true);try{const r=await fdApi.story(selected.id);setStory(r.story)}finally{setStoryLoading(false)}}} disabled={storyLoading} className="btn-secondary text-xs gap-1.5">
                {storyLoading?<RefreshCw size={11} className="animate-spin"/>:<Sparkles size={11}/>}{storyLoading?'Writing…':'Recipient Story'}
              </button>
            </div>
          </div>
          {letter&&<div className="card-raised p-5"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><FileText size={11}/>LPF Letter</p><pre className="text-xs text-white/85 whitespace-pre-wrap leading-relaxed font-sans">{letter}</pre></div>}
          {story&&<div className="card-raised p-5"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><Sparkles size={11}/>Recipient Story — Iron Range</p><p className="text-sm text-white/85 leading-relaxed">{story}</p></div>}
        </div>
      ):(
        <div className="flex-1 flex items-center justify-center text-surface-muted"><div className="text-center"><Award size={36} className="mx-auto mb-3 opacity-20"/><p className="text-sm">Select an application</p></div></div>
      )}
    </div>
  )
}

// ── Programs Grid ─────────────────────────────────────────────────────────────
function ProgramsGrid() {
  const qc = useQueryClient()
  const {data:programs=[],isLoading} = useQuery({queryKey:['fd-programs'],queryFn:fdApi.programs})
  const [seeding,setSeeding] = useState(false)
  const [impact,setImpact] = useState<Record<string,string>>({})
  const [impactLoading,setImpactLoading] = useState<string|null>(null)
  const seed = async()=>{setSeeding(true);try{await fdApi.seedPrograms();qc.invalidateQueries({queryKey:['fd-programs']})}finally{setSeeding(false)}}
  const getImpact = async(id:string)=>{if(impact[id])return;setImpactLoading(id);try{const r=await fdApi.programImpact(id);setImpact(p=>({...p,[id]:r.narrative}))}finally{setImpactLoading(null)}}

  if(isLoading) return <div className="flex items-center justify-center py-12 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin"/></div>
  if(!programs.length) return (
    <div className="card p-10 flex flex-col items-center gap-4 text-center">
      <Layers size={36} className="text-gold/30"/>
      <div><p className="text-white font-semibold mb-1">No programs seeded yet</p><p className="text-sm text-surface-muted mb-4">Seed LPF's 8 signature programs (Equipment Exchange, Scholarships, NIL, Replay Store, Foundation Card + more)</p></div>
      <button onClick={seed} disabled={seeding} className="btn-primary gap-2">{seeding?<RefreshCw size={14} className="animate-spin"/>:<Plus size={14}/>}{seeding?'Seeding…':'Seed LPF Programs'}</button>
    </div>
  )

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between"><p className="text-sm text-surface-muted">{programs.length} active programs · 85% program service ratio</p><button onClick={seed} disabled={seeding} className="btn-ghost text-xs gap-1.5"><RefreshCw size={11} className={seeding?'animate-spin':''}/>Re-seed</button></div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {programs.map(p=>{
          const catColor = PROG_COLORS[p.category]||'text-surface-muted'
          return (
            <div key={p.id} className="card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className={cn('text-xs font-semibold uppercase tracking-wide',catColor)}>{p.category.replace(/_/g,' ')}</span>
                  <h4 className="text-sm font-bold text-white mt-0.5 leading-snug">{p.name}</h4>
                  {p.sport&&<p className="text-xs text-surface-muted capitalize mt-0.5">{p.sport}{p.target_age_min?` · Ages ${p.target_age_min}–${p.target_age_max||'+'}`:''}</p>}
                </div>
                {p.grant_funded&&<span className="text-xs px-2 py-0.5 rounded-full bg-green-400/10 text-green-400 font-medium flex-shrink-0">Grant Funded</span>}
              </div>
              {p.description&&<p className="text-xs text-surface-muted leading-relaxed line-clamp-3">{p.description}</p>}
              {p.capacity&&(
                <div>
                  <div className="flex items-center justify-between text-xs text-surface-muted mb-1"><span>Enrollment</span><span className="font-medium text-white">{p.enrolled}/{p.capacity} ({p.fill_pct.toFixed(0)}%)</span></div>
                  <div className="h-1.5 bg-navy-500 rounded-full overflow-hidden"><div className={cn('h-full rounded-full',p.fill_pct>=90?'bg-red-400':p.fill_pct>=70?'bg-gold':'bg-green-400')} style={{width:`${p.fill_pct}%`}}/></div>
                </div>
              )}
              <div className="grid grid-cols-3 gap-2 text-center">
                <div><p className="text-lg font-bold text-white tabular-nums">{p.youth_served}</p><p className="text-xs text-surface-muted">Youth Served</p></div>
                <div><p className="text-lg font-bold text-gold tabular-nums">{fmt(p.total_subsidy)}</p><p className="text-xs text-surface-muted">Subsidy</p></div>
                <div><p className="text-lg font-bold text-white tabular-nums">{fmt(p.subsidy_per_head)}</p><p className="text-xs text-surface-muted">Per Youth</p></div>
              </div>
              {impact[p.id]?(
                <div className="rounded-lg bg-gold/5 border border-gold/15 p-3"><p className="text-xs text-white/80 leading-relaxed">{impact[p.id]}</p></div>
              ):(
                <button onClick={()=>getImpact(p.id)} disabled={impactLoading===p.id} className="btn-ghost w-full text-xs gap-1.5 justify-center">
                  {impactLoading===p.id?<><RefreshCw size={11} className="animate-spin"/>Generating grant narrative…</>:<><Brain size={11}/>Generate Grant Narrative</>}
                </button>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ── Phase 2 — Skill Shot Academy ──────────────────────────────────────────────
function Phase2Panel() {
  const {data, isLoading} = useQuery({queryKey:['fd-phase2'],queryFn:fdApi.phase2})
  if(isLoading) return <div className="flex items-center justify-center py-12 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin"/></div>
  if(!data) return null
  const streams = Object.entries(data.revenue_streams).sort((a,b)=>b[1]-a[1])
  const maxStream = Math.max(...streams.map(s=>s[1]))
  return (
    <div className="space-y-5">
      <div className="card p-5 border-gold/30 bg-gold/5">
        <div className="flex items-center justify-between mb-3">
          <div><p className="text-xs text-gold uppercase tracking-wide font-semibold mb-1">Skill Shot Academy — Phase 2</p><h3 className="text-xl font-bold text-white">46,600 sq ft Premium Entertainment Destination</h3></div>
          <div className="text-right"><p className="text-2xl font-bold text-gold tabular-nums">{fmt(data.investment_required)}</p><p className="text-xs text-surface-muted">investment required</p></div>
        </div>
        <p className="text-sm text-white/80 leading-relaxed">{data.ai_narrative}</p>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div className="card p-4 border-green-400/20 bg-green-400/5 text-center"><p className="text-xs text-green-400 mb-1">Year 1 Revenue</p><p className="text-2xl font-bold text-green-400 tabular-nums">{fmt(data.year1_revenue_target)}</p></div>
        <div className="card p-4 text-center"><p className="text-xs text-surface-muted mb-1">5-Year Revenue</p><p className="text-2xl font-bold text-white tabular-nums">{fmt(data.five_year_revenue)}</p></div>
        <div className="card p-4 border-gold/20 bg-gold/5 text-center"><p className="text-xs text-gold mb-1">Launch Year</p><p className="text-2xl font-bold text-gold">Year {data.launch_target_year}</p></div>
      </div>
      <div className="card overflow-hidden">
        <div className="px-4 py-3 bg-navy-500 border-b border-surface-border"><p className="text-sm font-semibold text-white">★ PuttView AR System — EXCLUSIVE within 200 miles</p></div>
        <div className="p-4 grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[['Investment', fmt(data.puttview_detail.investment)], ['Monthly Rev', fmt(data.puttview_detail.monthly_revenue)], ['Annual Rev', fmt(data.puttview_detail.annual_revenue)], ['Annual ROI', `${data.puttview_detail.roi_pct}%`]].map(([l,v])=>(
            <div key={l} className="text-center"><p className="text-xs text-surface-muted">{l}</p><p className="text-lg font-bold text-gold tabular-nums">{v}</p></div>
          ))}
        </div>
        <p className="px-4 pb-4 text-xs text-gold italic">{data.puttview_detail.exclusivity} · Nearest competitor: {data.puttview_detail.nearest_competitor}</p>
      </div>
      <div className="card overflow-hidden">
        <div className="px-4 py-3 border-b border-surface-border flex items-center justify-between"><h4 className="text-sm font-semibold text-white">Revenue Streams</h4><span className="text-xs text-surface-muted">Annual</span></div>
        <div className="p-4 space-y-2">
          {streams.map(([key, val])=>(
            <div key={key} className="flex items-center gap-3">
              <p className="text-xs text-white w-52 flex-shrink-0 capitalize">{key.replace(/_/g,' ')}{key==='puttview_ar_exclusive'&&' ★'}</p>
              <div className="flex-1 h-5 bg-navy-500 rounded-lg overflow-hidden relative">
                <div className={cn('h-full rounded-lg',key==='puttview_ar_exclusive'?'bg-gold':'bg-blue-400/60')} style={{width:`${(val/maxStream)*100}%`}}/>
                <span className="absolute right-2 top-1/2 -translate-y-1/2 text-xs font-medium text-white">{fmt(val)}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="card p-4">
        <p className="text-xs font-semibold text-white uppercase tracking-wide mb-3">Financing Plan</p>
        <div className="space-y-2">
          {[['SBA 504 Loan (nonprofit-eligible)', data.financing_plan.sba_504_loan], ['Naming Rights (anchor sponsor)', data.financing_plan.naming_rights], ['State/Federal Grants (IRRRB/DEED)', data.financing_plan.state_federal_grants], ['Community Crowdfunding', data.financing_plan.community_crowdfunding]].map(([l,v])=>(
            <div key={l as string} className="flex items-center justify-between text-sm"><span className="text-surface-muted">{l as string}</span><span className="font-semibold text-white tabular-nums">{fmt(v as number)}</span></div>
          ))}
          <div className="flex items-center justify-between text-sm font-bold border-t border-surface-border pt-2"><span className="text-gold">Total</span><span className="text-gold tabular-nums">{fmt(data.financing_plan.total)}</span></div>
        </div>
      </div>
    </div>
  )
}

// ── Grant Engine ──────────────────────────────────────────────────────────────
function GrantEngine() {
  const [mode, setMode] = useState<'align'|'proposal'|'irrrb'>('align')
  const [funder, setFunder] = useState('IRRRB')
  const [section, setSection] = useState('executive_summary')
  const [audience, setAudience] = useState('irrrb')
  const [running, setRunning] = useState(false)
  const [output, setOutput] = useState<any>(null)

  const run = async () => {
    setRunning(true)
    setOutput(null)
    try {
      if (mode === 'align') {
        const r = await fdApi.grantAlign(); setOutput({type:'align', data: r.alignments})
      } else if (mode === 'proposal') {
        const r = await fdApi.grantProposal(funder, section); setOutput({type:'proposal', data: r.proposal})
      } else {
        const r = await fdApi.impactReport({audience}); setOutput({type:'report', data: r.report})
      }
    } finally {setRunning(false)}
  }

  return (
    <div className="space-y-5">
      <div className="flex gap-1 bg-navy-500 rounded-lg p-1">
        {[['align','Grant Alignment',Target],['proposal','Write Proposal',FileText],['irrrb','Impact Reports',BarChart2]].map(([v,l,Icon])=>(
          <button key={v as string} onClick={()=>{setMode(v as any);setOutput(null)}}
            className={cn('flex-1 flex items-center justify-center gap-2 py-2 rounded-md text-xs font-semibold uppercase tracking-wide transition-colors',
              mode===v?'bg-gold text-navy-dark':'text-surface-muted hover:text-white')}>
            {/* @ts-ignore */}
            <Icon size={12}/>{l as string}
          </button>
        ))}
      </div>

      {mode==='align'&&(
        <>
          <p className="text-xs text-surface-muted">Maps LPF programs to IRRRB, MN DEED, LCCMR, GMRPTC, and national funders.</p>
          <button onClick={run} disabled={running} className="btn-primary w-full gap-2 py-3">
            {running?<><RefreshCw size={15} className="animate-spin"/>Analyzing…</>:<><Target size={15}/>Analyze Grant Alignment</>}
          </button>
          {output?.type==='align'&&(
            <div className="space-y-3 animate-slide-up">
              {output.data.map((item:any,i:number)=>(
                <div key={i} className="card p-4">
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div><p className="text-sm font-bold text-white">{item.grant_name}</p><p className="text-xs text-surface-muted">{item.funder}</p></div>
                    <div className="text-right flex-shrink-0">
                      <p className={cn('text-sm font-bold',item.match_score>=0.75?'text-green-400':item.match_score>=0.5?'text-gold':'text-surface-muted')}>{(item.match_score*100).toFixed(0)}%</p>
                      <p className="text-xs text-surface-muted">match</p>
                    </div>
                  </div>
                  <p className="text-xs text-white/80 mb-2 italic">"{item.narrative_hook}"</p>
                  <div className="flex items-center justify-between">
                    <div className="flex gap-1 flex-wrap">{(item.programs_aligned||[]).map((p:string)=><span key={p} className="text-xs px-1.5 py-0.5 rounded bg-navy-500 border border-surface-border text-surface-muted">{p.split('—')[0].trim()}</span>)}</div>
                    <span className={cn('text-xs font-semibold flex-shrink-0 ml-2',item.action==='apply now'?'text-green-400':item.action==='already funded'?'text-surface-muted':'text-gold')}>{item.action}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {mode==='proposal'&&(
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-surface-muted uppercase tracking-wide font-medium mb-1.5">Funder</label>
              <select className="input" value={funder} onChange={e=>setFunder(e.target.value)}>
                {GRANT_FUNDERS.map(f=><option key={f} value={f}>{f.replace(/_/g,' ')}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs text-surface-muted uppercase tracking-wide font-medium mb-1.5">Section</label>
              <select className="input" value={section} onChange={e=>setSection(e.target.value)}>
                {[['full','Full Proposal'],['executive_summary','Executive Summary'],['problem_statement','Problem Statement'],['program_narrative','Program Narrative'],['budget_narrative','Budget Narrative'],['evaluation','Evaluation Plan']].map(([v,l])=><option key={v} value={v}>{l}</option>)}
              </select>
            </div>
          </div>
          <button onClick={run} disabled={running} className="btn-primary w-full gap-2 py-3">
            {running?<><RefreshCw size={15} className="animate-spin"/>Claude writing for {funder.replace(/_/g,' ')}…</>:<><Brain size={15}/>Generate {section==='full'?'Full Proposal':section.replace(/_/g,' ')} for {funder.replace(/_/g,' ')}</>}
          </button>
          {output?.type==='proposal'&&<div className="card-raised p-5 animate-slide-up"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><Sparkles size={11}/>{funder.replace(/_/g,' ')} — {section.replace(/_/g,' ')}</p><p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{output.data}</p></div>}
        </div>
      )}

      {mode==='irrrb'&&(
        <div className="space-y-4">
          <div className="flex gap-2 flex-wrap">
            {[['irrrb','IRRRB'],['mn_deed','MN DEED'],['grant_body','Generic Grant'],['board','Board'],['donors','Donors'],['public','Public']].map(([v,l])=>(
              <button key={v} onClick={()=>setAudience(v)}
                className={cn('px-3 py-1.5 rounded-lg text-xs font-medium transition-colors',
                  audience===v?'bg-gold text-navy-dark':'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>
                {l}
              </button>
            ))}
          </div>
          <button onClick={run} disabled={running} className="btn-primary w-full gap-2 py-3">
            {running?<><RefreshCw size={15} className="animate-spin"/>Claude writing report…</>:<><Brain size={15}/>Generate {audience.toUpperCase()} Impact Report</>}
          </button>
          {output?.type==='report'&&<div className="card-raised p-5 animate-slide-up"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><Sparkles size={11}/>LPF Impact Report — {audience.toUpperCase()}</p><p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{output.data}</p></div>}
        </div>
      )}
    </div>
  )
}

// ── Donor Panel ───────────────────────────────────────────────────────────────
function DonorPanel() {
  const qc = useQueryClient()
  const {data:donors=[]} = useQuery({queryKey:['fd-donors'],queryFn:fdApi.donors})
  const [selected, setSelected] = useState<Donor|null>(null)
  const [riskLoading, setRiskLoading] = useState(false)
  const [riskResult, setRiskResult] = useState<any>(null)
  const [letterType, setLetterType] = useState('thank_you')
  const [letterLoading, setLetterLoading] = useState(false)
  const [letter, setLetter] = useState<string|null>(null)
  const runRisk = async () => {setRiskLoading(true);try{const r=await fdApi.donorRisk();setRiskResult(r);qc.invalidateQueries({queryKey:['fd-donors']})}finally{setRiskLoading(false)}}
  const generateLetter = async () => {if(!selected)return;setLetterLoading(true);setLetter(null);try{const r=await fdApi.donorLetter(selected.id,letterType);setLetter(r.letter)}finally{setLetterLoading(false)}}
  return (
    <div className="flex gap-5">
      <div className="w-72 flex-shrink-0 space-y-3">
        <button onClick={runRisk} disabled={riskLoading} className="btn-primary w-full gap-2 py-2.5">{riskLoading?<><RefreshCw size={14} className="animate-spin"/>Scoring…</>:<><Brain size={14}/>Score Retention Risk</>}</button>
        {riskResult&&<div className="card p-3 text-xs space-y-1"><div className="flex justify-between"><span className="text-surface-muted">Scored</span><span className="text-white">{riskResult.scored}</span></div><div className="flex justify-between"><span className="text-surface-muted">At risk</span><span className="text-orange-400">{riskResult.at_risk}</span></div><div className="flex justify-between"><span className="text-surface-muted">Lapsed 1yr+</span><span className="text-red-400">{riskResult.lapsed}</span></div></div>}
        <div className="overflow-y-auto max-h-[500px] space-y-1.5">
          {donors.map(d=>{
            const t=TIER_CFG[d.tier]
            return (
              <button key={d.id} onClick={()=>{setSelected(d);setLetter(null)}}
                className={cn('w-full text-left p-3 rounded-xl border transition-colors',selected?.id===d.id?'border-gold/40 bg-gold/5':'border-surface-border bg-navy-500 hover:border-gold/20')}>
                <div className="flex items-center gap-2 mb-1"><span className="text-sm">{t.emoji}</span><p className="text-sm font-semibold text-white truncate">{d.recognition_name||d.name}</p></div>
                <div className="flex items-center justify-between text-xs"><span className={t.color}>{t.label.split(' ')[0]}</span><span className="font-medium text-white tabular-nums">{fmt(d.total_given)}</span></div>
                {d.churn_risk!=null&&d.churn_risk>=0.6&&<div className="flex items-center gap-1 mt-1 text-xs text-orange-400"><AlertTriangle size={10}/> At-risk</div>}
              </button>
            )
          })}
          {donors.length===0&&<div className="text-center py-8 text-surface-muted text-sm">No donors yet — add via API</div>}
        </div>
      </div>
      {selected?(
        <div className="flex-1 space-y-4">
          <div className="card p-5">
            <div className="flex items-start justify-between gap-3 mb-4">
              <div><div className="flex items-center gap-2 mb-1"><span className="text-xl">{TIER_CFG[selected.tier].emoji}</span><span className={cn('text-xs font-semibold',TIER_CFG[selected.tier].color)}>{TIER_CFG[selected.tier].label}</span></div><h3 className="text-lg font-bold text-white">{selected.recognition_name||selected.name}</h3>{selected.email&&<p className="text-xs text-surface-muted">{selected.email}</p>}</div>
              <div className="text-right"><p className="text-2xl font-bold text-gold tabular-nums">{fmt(selected.total_given)}</p><p className="text-xs text-surface-muted">total given</p></div>
            </div>
            <div className="grid grid-cols-3 gap-3 text-sm mb-4">
              <div><p className="text-xs text-surface-muted">Gifts</p><p className="font-bold text-white">{selected.gift_count}</p></div>
              <div><p className="text-xs text-surface-muted">Last Gift</p><p className="font-bold text-white">{selected.days_since_last_gift!=null?`${selected.days_since_last_gift}d ago`:'—'}</p></div>
              <div><p className="text-xs text-surface-muted">Recurring</p><p className={cn('font-bold',selected.is_recurring?'text-green-400':'text-surface-muted')}>{selected.is_recurring?'Yes':'No'}</p></div>
            </div>
            {selected.churn_risk!=null&&<div className={cn('flex items-center gap-2 text-xs px-3 py-2 rounded-lg mb-4',selected.churn_risk>=0.75?'bg-red-400/10 border border-red-400/20 text-red-400':selected.churn_risk>=0.50?'bg-orange-400/10 border border-orange-400/20 text-orange-400':'bg-green-400/10 border border-green-400/20 text-green-400')}><AlertTriangle size={11}/>Retention risk: {(selected.churn_risk*100).toFixed(0)}%</div>}
            <div className="space-y-3">
              <div className="flex gap-2 flex-wrap">{[['thank_you','Thank You'],['impact_report','Impact Report'],['renewal_ask','Renewal Ask'],['major_gift','Major Gift'],['corporate_sponsor','Corporate']].map(([v,l])=><button key={v} onClick={()=>setLetterType(v)} className={cn('px-3 py-1.5 rounded-lg text-xs font-medium transition-colors',letterType===v?'bg-gold text-navy-dark':'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>{l}</button>)}</div>
              <button onClick={generateLetter} disabled={letterLoading} className="btn-primary w-full gap-2 py-2.5">{letterLoading?<><RefreshCw size={14} className="animate-spin"/>Claude writing…</>:<><Brain size={14}/>Generate Stewardship Letter</>}</button>
            </div>
          </div>
          {letter&&<div className="card-raised p-5"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><FileText size={11}/>LPF Stewardship Letter</p><pre className="text-xs text-white/85 whitespace-pre-wrap leading-relaxed font-sans">{letter}</pre></div>}
        </div>
      ):(
        <div className="flex-1 flex items-center justify-center text-surface-muted"><div className="text-center"><Gift size={32} className="mx-auto mb-2 opacity-20"/><p className="text-sm">Select a donor</p></div></div>
      )}
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
const TABS = [
  {key:'scholarships', label:'Scholarships',     icon:Award},
  {key:'programs',     label:'Programs',          icon:Layers},
  {key:'phase2',       label:'Skill Shot Academy',icon:ZapIcon},
  {key:'grants',       label:'Grant Engine',      icon:Target},
  {key:'donors',       label:'Donor Stewardship', icon:Gift},
]

export default function FoundationPage() {
  const [tab, setTab] = useState('scholarships')
  const {data:summary} = useQuery({queryKey:['fd-summary'],queryFn:fdApi.summary,staleTime:5*60*1000})

  return (
    <div className="flex flex-col min-h-full">
      <div className="px-6 pt-6 pb-4 border-b border-surface-border">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Heart size={22} className="text-gold"/>Level Playing Field Foundation</h1>
            <p className="text-sm text-surface-muted mt-0.5">NXS Foundation Inc. (501c3) · Proctor, MN · Shaun Marline, Executive Director · <span className="text-gold">#TimeToLevelUP</span></p>
          </div>
          <div className="flex flex-col items-end gap-1">
            <span className="text-xs px-3 py-1 rounded-full bg-green-400/10 text-green-400 border border-green-400/20 font-semibold">501(c)(3) Nonprofit</span>
            <span className="text-xs text-surface-muted">levelplayingfieldfoundation.org</span>
          </div>
        </div>

        {summary?.ai_impact_headline&&(
          <div className="flex items-center gap-2.5 px-4 py-3 rounded-xl bg-gold/5 border border-gold/20 mb-4">
            <Zap size={14} className="text-gold flex-shrink-0"/>
            <p className="text-sm font-semibold text-white italic">"{summary.ai_impact_headline}"</p>
          </div>
        )}

        {summary&&(
          <>
            <PacingBar ytd={summary.phase1_ytd_revenue} target={summary.phase1_annual_target}/>
            <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-3 mt-3">
              <KPI label="Active Awards"    value={String(summary.total_scholarships_active)}    icon={Award}         accent/>
              <KPI label="Pending Review"   value={String(summary.scholarships_pending_review)}   icon={Clock}         alert={summary.scholarships_pending_review>0}/>
              <KPI label="Awarded YTD"      value={fmt(summary.total_awarded_ytd)}                icon={DollarSign}    accent/>
              <KPI label="Youth Served"     value={String(summary.total_youth_served_ytd)}        icon={Users}         accent/>
              <KPI label="Programs"         value={String(summary.active_programs)}               icon={Layers}/>
              <KPI label="Subsidy Out"      value={fmt(summary.total_subsidy_committed)}          icon={Heart}}/>
              <KPI label="Raised YTD"       value={fmt(summary.total_raised_ytd)}                 icon={Gift}          accent/>
              <KPI label="Grant Pipeline"   value={fmt(summary.open_grant_pipeline)}              icon={Target}/>
            </div>
          </>
        )}
      </div>

      <div className="flex border-b border-surface-border">
        {TABS.map(({key,label,icon:Icon})=>(
          <button key={key} onClick={()=>setTab(key)}
            className={cn('flex items-center gap-2 px-5 py-3 text-xs font-semibold uppercase tracking-wide whitespace-nowrap transition-colors border-b-2',
              tab===key?'text-gold border-gold':'text-surface-muted hover:text-white border-transparent')}>
            <Icon size={13}/>{label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-6">
        {tab==='scholarships'&&<ScholarshipQueue/>}
        {tab==='programs'    &&<ProgramsGrid/>}
        {tab==='phase2'      &&<Phase2Panel/>}
        {tab==='grants'      &&<GrantEngine/>}
        {tab==='donors'      &&<DonorPanel/>}
      </div>
    </div>
  )
}
