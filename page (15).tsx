'use client'

import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Building2, Network, FileText, TrendingUp, Hammer, Brain,
  RefreshCw, ChevronRight, Zap, Star, Target, AlertTriangle,
  CheckCircle, Clock, DollarSign, Users, BarChart2, Layers,
  ArrowRight, Shield, Heart, Wrench, Globe, Sparkles, Play,
  Plus, Lock,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'

// ── Types ─────────────────────────────────────────────────────────────────────
type LegalEntity = 'nexus_domes_inc'|'nxs_national_complex'|'lpf_foundation_inc'|'ngp_development'
type EntityStage = 'concept'|'planning'|'pre_launch'|'operational'|'expansion'|'mature'
type BPSection = 'executive_summary'|'company_overview'|'market_analysis'|'competitive_analysis'|'products_services'|'marketing_strategy'|'operations'|'management_team'|'financial_projections'|'funding_request'|'exit_strategy'|'risk_analysis'|'appendix'
type InitStatus = 'identified'|'planning'|'active'|'on_hold'|'complete'|'cancelled'
type InitPriority = 'critical'|'high'|'medium'|'low'
type DevPhase = 'feasibility'|'design'|'permitting'|'construction'|'commissioning'|'operational'
type DevStatus = 'pipeline'|'active'|'on_hold'|'complete'|'cancelled'

interface Entity { id:string; entity_type:LegalEntity; legal_name:string; dba?:string; entity_structure?:string; stage:EntityStage; description?:string; mission?:string; vision?:string; headcount?:number; annual_revenue?:number; total_assets?:number; website?:string; primary_contact?:string }
interface BPlan { id:string; entity_type:LegalEntity; section:BPSection; version:number; title:string; content:string; ai_generated:boolean; word_count?:number; is_approved:boolean; created_at:string }
interface Initiative { id:string; title:string; description?:string; owner_entity:LegalEntity; entities_involved?:string; status:InitStatus; priority:InitPriority; target_date?:string; budget_required?:number; budget_approved?:number; kpi_target?:string; kpi_actual?:string; progress_pct:number }
interface DevProject { id:string; project_name:string; entity_type:LegalEntity; phase:DevPhase; status:DevStatus; description?:string; sqft?:number; total_investment?:number; spent_to_date?:number; projected_revenue?:number; expected_roi_pct?:number; payback_years?:number; target_completion?:string; engineer?:string; project_number?:string; jobs_created?:number; spend_pct:number }
interface KPIDash { nexus_domes:any; lpf_foundation:any; ngp_development:any; consolidated:any; strategic:any }

// ── API ───────────────────────────────────────────────────────────────────────
const orgApi = {
  entities:      () => api.get<Entity[]>('/api/org/entities').then(r=>r.data),
  seedEntities:  () => api.post('/api/org/entities/seed').then(r=>r.data),
  structure:     () => api.get('/api/org/structure').then(r=>r.data),
  kpi:           () => api.get<KPIDash>('/api/org/kpi-dashboard').then(r=>r.data),
  plans:         (e?:string) => api.get<BPlan[]>('/api/org/business-plans',{params:e?{entity_type:e}:{}}).then(r=>r.data),
  generatePlan:  (entity:string, section:string, d:any) => api.post(`/api/org/business-plans/${entity}/${section}`,d).then(r=>r.data),
  approvePlan:   (id:string) => api.patch(`/api/org/business-plans/${id}`,{is_approved:true,reviewer:'Admin',last_reviewed:new Date().toISOString().split('T')[0]}).then(r=>r.data),
  initiatives:   () => api.get<Initiative[]>('/api/org/initiatives').then(r=>r.data),
  seedInits:     () => api.post('/api/org/initiatives/seed').then(r=>r.data),
  initBrief:     (id:string) => api.post(`/api/org/initiatives/${id}/ai-brief`).then(r=>r.data),
  development:   () => api.get<DevProject[]>('/api/org/development').then(r=>r.data),
  seedDev:       () => api.post('/api/org/development/seed').then(r=>r.data),
  devReport:     (id:string) => api.post(`/api/org/development/${id}/report`).then(r=>r.data),
  consolidated:  (aud:string) => api.post('/api/org/report/consolidated',null,{params:{audience:aud}}).then(r=>r.data),
  investor:      () => api.post('/api/org/report/investor').then(r=>r.data),
  grantDeck:     (f:string) => api.post('/api/org/report/grant-deck',null,{params:{funder:f}}).then(r=>r.data),
  swot:          (e:string) => api.post(`/api/org/swot/${e}`).then(r=>r.data),
  strategicPlan: (y:number,e?:string) => api.post('/api/org/strategic-plan',null,{params:{horizon_years:y,...(e?{focus_entity:e}:{})}}).then(r=>r.data),
}

// ── Constants ─────────────────────────────────────────────────────────────────
const ENTITY_CFG: Record<LegalEntity, {label:string;color:string;bg:string;icon:any;type:string}> = {
  nexus_domes_inc:       {label:'Nexus Domes Inc.',           color:'text-blue-400',   bg:'border-blue-400/20 bg-blue-400/5',   icon:Building2, type:'For-Profit LLC'},
  nxs_national_complex:  {label:'NXS National Complex',        color:'text-gold',       bg:'border-gold/20 bg-gold/5',           icon:Globe,     type:'Operations Division'},
  lpf_foundation_inc:    {label:'Level Playing Field Foundation',color:'text-green-400',bg:'border-green-400/20 bg-green-400/5',icon:Heart,     type:'501(c)(3) Nonprofit'},
  ngp_development:       {label:'NGP Development',             color:'text-orange-400', bg:'border-orange-400/20 bg-orange-400/5',icon:Hammer,   type:'Development Entity'},
}
const STAGE_COLOR: Record<EntityStage,string> = {
  concept:'text-surface-muted', planning:'text-blue-400', pre_launch:'text-yellow-400',
  operational:'text-green-400', expansion:'text-gold', mature:'text-purple-400',
}
const PRIORITY_CFG: Record<InitPriority,{color:string;dot:string}> = {
  critical:{color:'text-red-400',dot:'bg-red-400'},
  high:    {color:'text-orange-400',dot:'bg-orange-400'},
  medium:  {color:'text-gold',dot:'bg-gold'},
  low:     {color:'text-surface-muted',dot:'bg-surface-muted'},
}
const DEV_PHASE_COLOR: Record<DevPhase,string> = {
  feasibility:'text-surface-muted', design:'text-blue-400', permitting:'text-yellow-400',
  construction:'text-orange-400', commissioning:'text-gold', operational:'text-green-400',
}
const DEV_STATUS_COLOR: Record<DevStatus,string> = {
  pipeline:'text-blue-400', active:'text-gold', on_hold:'text-yellow-400',
  complete:'text-green-400', cancelled:'text-red-400',
}
const BP_SECTIONS: {value:BPSection;label:string}[] = [
  {value:'executive_summary',label:'Executive Summary'},{value:'company_overview',label:'Company Overview'},
  {value:'market_analysis',label:'Market Analysis'},{value:'competitive_analysis',label:'Competitive Analysis'},
  {value:'products_services',label:'Products & Services'},{value:'marketing_strategy',label:'Marketing Strategy'},
  {value:'operations',label:'Operations'},{value:'management_team',label:'Management Team'},
  {value:'financial_projections',label:'Financial Projections'},{value:'funding_request',label:'Funding Request'},
  {value:'exit_strategy',label:'Exit Strategy'},{value:'risk_analysis',label:'Risk Analysis'},
]
const fmt = (n:number) => n>=1_000_000?`$${(n/1_000_000).toFixed(1)}M`:n>=1_000?`$${(n/1_000).toFixed(0)}K`:`$${n.toFixed(0)}`

// ── Entity Cards ──────────────────────────────────────────────────────────────
function EntityDashboard() {
  const qc = useQueryClient()
  const {data:entities=[],isLoading} = useQuery({queryKey:['org-entities'],queryFn:orgApi.entities})
  const {data:kpi} = useQuery({queryKey:['org-kpi'],queryFn:orgApi.kpi})
  const [seeding,setSeeding] = useState(false)
  const [swot,setSwot] = useState<Record<string,any>>({})
  const [swotLoading,setSwotLoading] = useState<string|null>(null)

  const seed = async() => {setSeeding(true);try{await orgApi.seedEntities();qc.invalidateQueries({queryKey:['org-entities']})}finally{setSeeding(false)}}
  const getSWOT = async(type:string) => {setSwotLoading(type);try{const r=await orgApi.swot(type);setSwot(p=>({...p,[type]:r}))}finally{setSwotLoading(null)}}

  if(isLoading) return <div className="flex items-center justify-center py-16 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin"/></div>

  if(!entities.length) return (
    <div className="card p-10 flex flex-col items-center gap-4 text-center">
      <Network size={40} className="text-gold/30"/>
      <div><p className="text-white font-semibold mb-1">Org structure not seeded</p><p className="text-sm text-surface-muted mb-4">Seed the 4 canonical NXS ecosystem entities</p></div>
      <button onClick={seed} disabled={seeding} className="btn-primary gap-2">{seeding?<RefreshCw size={14} className="animate-spin"/>:<Plus size={14}/>}{seeding?'Seeding…':'Seed 4 Entities'}</button>
    </div>
  )

  return (
    <div className="space-y-6">
      {/* KPI strip */}
      {kpi&&(
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="card p-4 border-blue-400/20 bg-blue-400/5">
            <p className="text-xs text-blue-400 mb-1">Nexus Domes — YTD Rev</p>
            <p className="text-2xl font-bold text-white tabular-nums">{fmt(kpi.nexus_domes.revenue_ytd)}</p>
            <p className="text-xs text-surface-muted">{kpi.nexus_domes.pacing_pct}% of {fmt(kpi.nexus_domes.annual_target)} target</p>
          </div>
          <div className="card p-4 border-green-400/20 bg-green-400/5">
            <p className="text-xs text-green-400 mb-1">LPF — Scholarships YTD</p>
            <p className="text-2xl font-bold text-white tabular-nums">{fmt(kpi.lpf_foundation.scholarships_awarded_ytd)}</p>
            <p className="text-xs text-surface-muted">{kpi.lpf_foundation.grants_awarded_ytd?fmt(kpi.lpf_foundation.grants_awarded_ytd)+' grants':'Grants pending'}</p>
          </div>
          <div className="card p-4 border-orange-400/20 bg-orange-400/5">
            <p className="text-xs text-orange-400 mb-1">NGP — Capital Spend</p>
            <p className="text-2xl font-bold text-white tabular-nums">{fmt(kpi.ngp_development.total_spent_to_date)}</p>
            <p className="text-xs text-surface-muted">{kpi.ngp_development.spend_pct}% of {fmt(kpi.ngp_development.total_investment_all_phases)}</p>
          </div>
          <div className="card p-4 border-gold/20 bg-gold/5">
            <p className="text-xs text-gold mb-1">5-Year Revenue Target</p>
            <p className="text-2xl font-bold text-gold tabular-nums">{fmt(kpi.consolidated['5yr_revenue_target'])}</p>
            <p className="text-xs text-surface-muted">IRR {kpi.consolidated.irr}% · {kpi.consolidated.payback_years}yr payback</p>
          </div>
        </div>
      )}

      {/* Entity cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
        {entities.map(e=>{
          const cfg = ENTITY_CFG[e.entity_type]
          const Icon = cfg.icon
          const sw = swot[e.entity_type]
          return (
            <div key={e.id} className={cn('card p-5 border space-y-4',cfg.bg)}>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className={cn('w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0',cfg.bg.replace('bg-','bg-').replace('/5','/20'))}>
                    <Icon size={18} className={cfg.color}/>
                  </div>
                  <div>
                    <p className={cn('text-xs font-semibold uppercase tracking-wide mb-0.5',cfg.color)}>{cfg.type}</p>
                    <h3 className="text-base font-bold text-white leading-tight">{e.legal_name}</h3>
                    {e.dba&&e.dba!==e.legal_name&&<p className="text-xs text-surface-muted">DBA: {e.dba.split('—')[0].trim()}</p>}
                  </div>
                </div>
                <span className={cn('text-xs font-semibold capitalize flex-shrink-0',STAGE_COLOR[e.stage])}>{e.stage}</span>
              </div>

              {e.mission&&<p className="text-xs text-white/80 leading-relaxed italic">"{e.mission.slice(0,120)}{e.mission.length>120?'…':''}"</p>}

              <div className="grid grid-cols-3 gap-2 text-center">
                {e.annual_revenue&&<div><p className="text-sm font-bold text-white tabular-nums">{fmt(e.annual_revenue)}</p><p className="text-xs text-surface-muted">Annual Rev</p></div>}
                {e.total_assets&&<div><p className="text-sm font-bold text-white tabular-nums">{fmt(e.total_assets)}</p><p className="text-xs text-surface-muted">Assets</p></div>}
                {e.headcount&&<div><p className="text-sm font-bold text-white tabular-nums">{e.headcount}</p><p className="text-xs text-surface-muted">Headcount</p></div>}
              </div>

              {/* SWOT */}
              {sw?(
                <div className="space-y-2">
                  {[{k:'strengths',label:'Strengths',color:'text-green-400'},{k:'opportunities',label:'Opportunities',color:'text-gold'},{k:'weaknesses',label:'Weaknesses',color:'text-orange-400'},{k:'threats',label:'Threats',color:'text-red-400'}].map(q=>(
                    <div key={q.k}>
                      <p className={cn('text-xs font-semibold uppercase tracking-wide mb-1',q.color)}>{q.label}</p>
                      <ul className="space-y-0.5">{(sw[q.k]||[]).slice(0,2).map((item:string,i:number)=><li key={i} className="text-xs text-white/70 flex items-start gap-1.5"><span className={cn('flex-shrink-0 mt-0.5',q.color)}>▸</span>{item}</li>)}</ul>
                    </div>
                  ))}
                </div>
              ):(
                <button onClick={()=>getSWOT(e.entity_type)} disabled={swotLoading===e.entity_type} className="btn-ghost w-full text-xs gap-1.5 justify-center">
                  {swotLoading===e.entity_type?<><RefreshCw size={11} className="animate-spin"/>Analyzing…</>:<><Brain size={11}/>Generate SWOT Analysis</>}
                </button>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ── Business Plan Builder ─────────────────────────────────────────────────────
function BusinessPlanBuilder() {
  const qc = useQueryClient()
  const {data:plans=[]} = useQuery({queryKey:['org-plans'],queryFn:()=>orgApi.plans()})
  const [selectedEntity, setSelectedEntity] = useState<LegalEntity>('nexus_domes_inc')
  const [selectedSection, setSelectedSection] = useState<BPSection>('executive_summary')
  const [audience, setAudience] = useState('investor')
  const [wordCount, setWordCount] = useState(400)
  const [generating, setGenerating] = useState(false)
  const [activeplan, setActivePlan] = useState<BPlan|null>(null)

  const generate = async () => {
    setGenerating(true)
    try {
      const r = await orgApi.generatePlan(selectedEntity, selectedSection, {audience, word_count: wordCount})
      setActivePlan(r)
      qc.invalidateQueries({queryKey:['org-plans']})
    } finally {setGenerating(false)}
  }

  const entityPlans = plans.filter(p => p.entity_type === selectedEntity)
  const sectionCounts: Record<string,number> = {}
  plans.forEach(p => { sectionCounts[p.entity_type] = (sectionCounts[p.entity_type]||0)+1 })

  return (
    <div className="flex gap-5">
      {/* Left — controls */}
      <div className="w-72 flex-shrink-0 space-y-4">
        {/* Entity selector */}
        <div className="space-y-1.5">
          <p className="text-xs font-semibold text-surface-muted uppercase tracking-wide">Entity</p>
          {(Object.entries(ENTITY_CFG) as [LegalEntity, any][]).map(([k,cfg])=>(
            <button key={k} onClick={()=>setSelectedEntity(k)}
              className={cn('w-full text-left p-3 rounded-xl border transition-colors flex items-center justify-between',
                selectedEntity===k?cn('border',cfg.bg,cfg.color):'border-surface-border bg-navy-500 text-surface-muted hover:text-white')}>
              <span className="text-xs font-semibold">{cfg.label}</span>
              <span className="text-xs opacity-60">{sectionCounts[k]||0} sections</span>
            </button>
          ))}
        </div>

        {/* Section + options */}
        <div className="space-y-3">
          <select className="input" value={selectedSection} onChange={e=>setSelectedSection(e.target.value as BPSection)}>
            {BP_SECTIONS.map(s=><option key={s.value} value={s.value}>{s.label}</option>)}
          </select>
          <div className="flex gap-2">
            <select className="input flex-1 text-xs" value={audience} onChange={e=>setAudience(e.target.value)}>
              {[['investor','Investor'],['grant','Grant Body'],['board','Board'],['bank','Bank/SBA'],['internal','Internal']].map(([v,l])=><option key={v} value={v}>{l}</option>)}
            </select>
            <select className="input w-20 text-xs" value={wordCount} onChange={e=>setWordCount(+e.target.value)}>
              {[200,400,600,800,1000].map(n=><option key={n} value={n}>{n}w</option>)}
            </select>
          </div>
          <button onClick={generate} disabled={generating} className="btn-primary w-full gap-2 py-2.5">
            {generating?<><RefreshCw size={14} className="animate-spin"/>Claude writing…</>:<><Brain size={14}/>Generate Section</>}
          </button>
        </div>

        {/* Existing sections list */}
        <div className="space-y-1.5 overflow-y-auto max-h-[400px]">
          <p className="text-xs font-semibold text-surface-muted uppercase tracking-wide">{ENTITY_CFG[selectedEntity].label}</p>
          {entityPlans.length===0&&<p className="text-xs text-surface-muted text-center py-4">No sections yet</p>}
          {entityPlans.map(p=>(
            <button key={p.id} onClick={()=>setActivePlan(p)}
              className={cn('w-full text-left p-2.5 rounded-lg border transition-colors text-xs',
                activeplan?.id===p.id?'border-gold/30 bg-gold/5':'border-surface-border bg-navy-500 hover:border-gold/20')}>
              <div className="flex items-center justify-between">
                <span className="font-medium text-white capitalize">{p.section.replace(/_/g,' ')}</span>
                <div className="flex items-center gap-1.5">
                  {p.is_approved&&<CheckCircle size={10} className="text-green-400"/>}
                  {p.ai_generated&&<Brain size={10} className="text-gold"/>}
                  <span className="text-surface-muted">v{p.version}</span>
                </div>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Right — content viewer */}
      {activeplan?(
        <div className="flex-1 overflow-y-auto">
          <div className="card-raised p-6">
            <div className="flex items-start justify-between gap-3 mb-4">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className={cn('text-xs font-semibold uppercase tracking-wide',ENTITY_CFG[activeplan.entity_type].color)}>{ENTITY_CFG[activeplan.entity_type].label}</span>
                  {activeplan.ai_generated&&<span className="text-xs px-2 py-0.5 rounded-full bg-gold/10 text-gold">AI Generated</span>}
                  {activeplan.is_approved&&<span className="text-xs px-2 py-0.5 rounded-full bg-green-400/10 text-green-400">Approved</span>}
                </div>
                <h3 className="text-base font-bold text-white">{activeplan.title}</h3>
                <p className="text-xs text-surface-muted">{activeplan.word_count} words · v{activeplan.version}</p>
              </div>
              {!activeplan.is_approved&&(
                <button onClick={async()=>{await orgApi.approvePlan(activeplan.id);qc.invalidateQueries({queryKey:['org-plans']})}}
                  className="btn-secondary text-xs gap-1.5 flex-shrink-0">
                  <CheckCircle size={11}/>Approve
                </button>
              )}
            </div>
            <div className="prose prose-invert prose-sm max-w-none">
              <p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{activeplan.content}</p>
            </div>
          </div>
        </div>
      ):(
        <div className="flex-1 flex items-center justify-center text-surface-muted">
          <div className="text-center"><FileText size={36} className="mx-auto mb-3 opacity-20"/><p className="text-sm">Select a section or generate a new one</p></div>
        </div>
      )}
    </div>
  )
}

// ── Strategic Initiatives ──────────────────────────────────────────────────────
function InitiativesPanel() {
  const qc = useQueryClient()
  const {data:initiatives=[],isLoading} = useQuery({queryKey:['org-inits'],queryFn:orgApi.initiatives})
  const [seeding,setSeeding] = useState(false)
  const [selected,setSelected] = useState<Initiative|null>(null)
  const [brief,setBrief] = useState<string|null>(null)
  const [briefLoading,setBriefLoading] = useState(false)
  const [filterStatus,setFilterStatus] = useState<string>('all')

  const seed = async()=>{setSeeding(true);try{await orgApi.seedInits();qc.invalidateQueries({queryKey:['org-inits']})}finally{setSeeding(false)}}
  const getbrief = async(id:string)=>{setBriefLoading(true);try{const r=await orgApi.initBrief(id);setBrief(r.brief)}finally{setBriefLoading(false)}}

  const filtered = filterStatus==='all'?initiatives:initiatives.filter(i=>i.status===filterStatus)
  const totalBudget = initiatives.reduce((s,i)=>s+(i.budget_required||0),0)
  const activeCount = initiatives.filter(i=>i.status==='active').length
  const criticalCount = initiatives.filter(i=>i.priority==='critical').length

  return (
    <div className="flex gap-5">
      <div className="w-80 flex-shrink-0 space-y-3">
        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="card p-2.5"><p className="text-lg font-bold text-gold">{activeCount}</p><p className="text-xs text-surface-muted">Active</p></div>
          <div className="card p-2.5 border-red-400/20"><p className="text-lg font-bold text-red-400">{criticalCount}</p><p className="text-xs text-surface-muted">Critical</p></div>
          <div className="card p-2.5"><p className="text-lg font-bold text-white">{fmt(totalBudget)}</p><p className="text-xs text-surface-muted">Budget</p></div>
        </div>

        {initiatives.length===0&&(
          <button onClick={seed} disabled={seeding} className="btn-primary w-full gap-2">{seeding?<RefreshCw size={14} className="animate-spin"/>:<Plus size={14}/>}{seeding?'Seeding…':'Seed Strategic Initiatives'}</button>
        )}

        <div className="flex gap-1 flex-wrap">
          {['all','active','planning','identified','on_hold','complete'].map(s=>(
            <button key={s} onClick={()=>setFilterStatus(s)}
              className={cn('px-2.5 py-1 rounded-lg text-xs font-medium capitalize transition-colors',
                filterStatus===s?'bg-gold text-navy-dark':'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>
              {s.replace(/_/g,' ')}
            </button>
          ))}
        </div>

        <div className="space-y-1.5 overflow-y-auto max-h-[500px]">
          {filtered.map(i=>{
            const pc = PRIORITY_CFG[i.priority]
            const ec = ENTITY_CFG[i.owner_entity]
            return (
              <button key={i.id} onClick={()=>{setSelected(i);setBrief(null)}}
                className={cn('w-full text-left p-3 rounded-xl border transition-colors',selected?.id===i.id?'border-gold/40 bg-gold/5':'border-surface-border bg-navy-500 hover:border-gold/20')}>
                <div className="flex items-center gap-1.5 mb-1">
                  <span className={cn('w-2 h-2 rounded-full flex-shrink-0',pc.dot)}/>
                  <p className="text-xs font-semibold text-white leading-tight line-clamp-1">{i.title}</p>
                </div>
                <div className="flex items-center justify-between text-xs text-surface-muted">
                  <span className={ec.color}>{ec.label.split(' ')[0]}</span>
                  <div className="flex items-center gap-2">
                    <div className="w-12 h-1 bg-navy-500 rounded-full overflow-hidden"><div className="h-full bg-gold rounded-full" style={{width:`${i.progress_pct}%`}}/></div>
                    <span>{i.progress_pct}%</span>
                  </div>
                </div>
              </button>
            )
          })}
        </div>
      </div>

      {selected?(
        <div className="flex-1 space-y-4">
          <div className="card p-5">
            <div className="flex items-start justify-between gap-3 mb-3">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className={cn('text-xs font-bold px-2 py-0.5 rounded capitalize',
                    selected.priority==='critical'?'bg-red-400/10 text-red-400':selected.priority==='high'?'bg-orange-400/10 text-orange-400':'bg-gold/10 text-gold')}>
                    {selected.priority}
                  </span>
                  <span className={cn('text-xs font-medium capitalize',ENTITY_CFG[selected.owner_entity].color)}>{ENTITY_CFG[selected.owner_entity].label}</span>
                </div>
                <h3 className="text-lg font-bold text-white leading-tight">{selected.title}</h3>
              </div>
              <div className="text-right flex-shrink-0">
                <p className="text-2xl font-bold text-white tabular-nums">{selected.progress_pct}%</p>
                <p className="text-xs text-surface-muted">progress</p>
              </div>
            </div>
            <div className="h-2 bg-navy-500 rounded-full overflow-hidden mb-4">
              <div className={cn('h-full rounded-full',selected.progress_pct>=75?'bg-green-400':selected.progress_pct>=50?'bg-gold':'bg-blue-400')} style={{width:`${selected.progress_pct}%`}}/>
            </div>
            {selected.description&&<p className="text-sm text-white/80 leading-relaxed mb-4">{selected.description}</p>}
            <div className="grid grid-cols-2 gap-3 text-sm">
              {selected.target_date&&<div><p className="text-xs text-surface-muted">Target Date</p><p className="font-medium text-white">{new Date(selected.target_date).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})}</p></div>}
              {selected.budget_required&&<div><p className="text-xs text-surface-muted">Budget Required</p><p className="font-medium text-gold">{fmt(selected.budget_required)}</p></div>}
            </div>
            {selected.kpi_target&&<div className="mt-3 p-3 rounded-lg bg-navy-500 border border-surface-border"><p className="text-xs text-surface-muted mb-0.5">KPI Target</p><p className="text-sm text-white">{selected.kpi_target}</p></div>}
            <button onClick={()=>getbrief(selected.id)} disabled={briefLoading} className="btn-primary w-full mt-4 gap-2">
              {briefLoading?<><RefreshCw size={14} className="animate-spin"/>Generating brief…</>:<><Brain size={14}/>Generate AI Initiative Brief</>}
            </button>
          </div>
          {brief&&<div className="card-raised p-5"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><Brain size={11}/>Initiative Brief</p><p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{brief}</p></div>}
        </div>
      ):(
        <div className="flex-1 flex items-center justify-center text-surface-muted"><div className="text-center"><Target size={36} className="mx-auto mb-3 opacity-20"/><p className="text-sm">Select an initiative</p></div></div>
      )}
    </div>
  )
}

// ── NGP Development Pipeline ───────────────────────────────────────────────────
function DevelopmentPipeline() {
  const qc = useQueryClient()
  const {data:projects=[],isLoading} = useQuery({queryKey:['org-dev'],queryFn:orgApi.development})
  const [seeding,setSeeding] = useState(false)
  const [selected,setSelected] = useState<DevProject|null>(null)
  const [report,setReport] = useState<string|null>(null)
  const [reportLoading,setReportLoading] = useState(false)
  const seed = async()=>{setSeeding(true);try{await orgApi.seedDev();qc.invalidateQueries({queryKey:['org-dev']})}finally{setSeeding(false)}}
  const getReport = async(id:string)=>{setReportLoading(true);try{const r=await orgApi.devReport(id);setReport(r.report)}finally{setReportLoading(false)}}

  const totalInvest = projects.reduce((s,p)=>s+(p.total_investment||0),0)
  const totalRev    = projects.reduce((s,p)=>s+(p.projected_revenue||0),0)
  const totalJobs   = projects.reduce((s,p)=>s+(p.jobs_created||0),0)

  return (
    <div className="space-y-5">
      {!projects.length&&(
        <div className="card p-8 flex flex-col items-center gap-4 text-center">
          <Hammer size={36} className="text-orange-400/30"/>
          <div><p className="text-white font-semibold mb-1">Development pipeline not seeded</p><p className="text-sm text-surface-muted mb-4">Seed NGP Development's canonical project pipeline</p></div>
          <button onClick={seed} disabled={seeding} className="btn-primary gap-2">{seeding?<RefreshCw size={14} className="animate-spin"/>:<Plus size={14}/>}{seeding?'Seeding…':'Seed Development Projects'}</button>
        </div>
      )}
      {projects.length>0&&(
        <>
          <div className="grid grid-cols-3 gap-3">
            <div className="card p-4 border-orange-400/20 bg-orange-400/5"><p className="text-xs text-orange-400 mb-1">Total Capital Pipeline</p><p className="text-2xl font-bold text-white tabular-nums">{fmt(totalInvest)}</p></div>
            <div className="card p-4 border-green-400/20 bg-green-400/5"><p className="text-xs text-green-400 mb-1">Projected Annual Revenue</p><p className="text-2xl font-bold text-white tabular-nums">{fmt(totalRev)}</p></div>
            <div className="card p-4"><p className="text-xs text-surface-muted mb-1">Total Jobs Created</p><p className="text-2xl font-bold text-white tabular-nums">{totalJobs}+</p></div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {projects.map(p=>(
              <div key={p.id} onClick={()=>{setSelected(p);setReport(null)}}
                className={cn('card p-4 cursor-pointer transition-colors',selected?.id===p.id?'border-gold/40 bg-gold/5':'hover:border-gold/20')}>
                <div className="flex items-start justify-between gap-2 mb-3">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <span className={cn('text-xs font-semibold uppercase capitalize',DEV_STATUS_COLOR[p.status])}>{p.status}</span>
                      <span className={cn('text-xs capitalize',DEV_PHASE_COLOR[p.phase])}>· {p.phase}</span>
                    </div>
                    <h4 className="text-sm font-bold text-white leading-tight">{p.project_name}</h4>
                    {p.sqft&&<p className="text-xs text-surface-muted">{p.sqft.toLocaleString()} sqft</p>}
                  </div>
                  <div className="text-right flex-shrink-0">
                    {p.total_investment&&<p className="text-sm font-bold text-gold tabular-nums">{fmt(p.total_investment)}</p>}
                    {p.expected_roi_pct&&<p className="text-xs text-surface-muted">{p.expected_roi_pct.toFixed(0)}% ROI</p>}
                  </div>
                </div>
                {p.total_investment&&p.spend_pct>0&&(
                  <div className="mb-3">
                    <div className="flex items-center justify-between text-xs text-surface-muted mb-1"><span>Spend</span><span>{fmt(p.spent_to_date||0)} / {fmt(p.total_investment)} ({p.spend_pct.toFixed(0)}%)</span></div>
                    <div className="h-1.5 bg-navy-500 rounded-full overflow-hidden"><div className={cn('h-full rounded-full',p.spend_pct>=90?'bg-red-400':p.spend_pct>=50?'bg-gold':'bg-blue-400')} style={{width:`${p.spend_pct}%`}}/></div>
                  </div>
                )}
                <div className="flex items-center justify-between text-xs text-surface-muted">
                  {p.projected_revenue&&<span>Proj rev: <span className="text-green-400 font-medium">{fmt(p.projected_revenue)}/yr</span></span>}
                  {p.jobs_created&&<span>{p.jobs_created} jobs</span>}
                  {p.target_completion&&<span>{new Date(p.target_completion).toLocaleDateString('en-US',{month:'short',year:'numeric'})}</span>}
                </div>
              </div>
            ))}
          </div>

          {selected&&(
            <div className="card-raised p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-bold text-white">{selected.project_name}</h3>
                <button onClick={()=>getReport(selected.id)} disabled={reportLoading} className="btn-secondary text-xs gap-1.5">
                  {reportLoading?<><RefreshCw size={11} className="animate-spin"/>Generating…</>:<><Brain size={11}/>Project Report</>}
                </button>
              </div>
              {selected.description&&<p className="text-sm text-white/80 leading-relaxed">{selected.description}</p>}
              {selected.project_number&&<p className="text-xs text-surface-muted">Engineer: {selected.engineer||'ISG Engineering'} · {selected.project_number}</p>}
              {report&&<div className="mt-2 rounded-lg bg-navy-500 border border-surface-border p-4"><p className="text-xs font-semibold text-gold mb-2 flex items-center gap-1.5"><Brain size={11}/>Project Status Report</p><p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{report}</p></div>}
            </div>
          )}
        </>
      )}
    </div>
  )
}

// ── Reports & Decks ───────────────────────────────────────────────────────────
function ReportsPanel() {
  const [mode, setMode] = useState<'consolidated'|'investor'|'grant'|'strategic'>('consolidated')
  const [audience, setAudience] = useState('investor')
  const [grantFunder, setGrantFunder] = useState('IRRRB')
  const [stratYears, setStratYears] = useState(5)
  const [stratEntity, setStratEntity] = useState<string>('')
  const [running, setRunning] = useState(false)
  const [output, setOutput] = useState<any>(null)

  const run = async () => {
    setRunning(true)
    setOutput(null)
    try {
      if (mode==='consolidated') {const r=await orgApi.consolidated(audience); setOutput({type:'text',data:r.report})}
      else if (mode==='investor') {const r=await orgApi.investor(); setOutput({type:'deck',data:r})}
      else if (mode==='grant')    {const r=await orgApi.grantDeck(grantFunder); setOutput({type:'grant',data:r})}
      else                        {const r=await orgApi.strategicPlan(stratYears, stratEntity||undefined); setOutput({type:'strategic',data:r})}
    } finally {setRunning(false)}
  }

  return (
    <div className="space-y-5">
      <div className="flex gap-1 bg-navy-500 rounded-lg p-1 overflow-x-auto">
        {[['consolidated','Consolidated Report',BarChart2],['investor','Investor Deck',TrendingUp],['grant','Grant Deck',Shield],['strategic','Strategic Plan',Target]].map(([v,l,Icon])=>(
          <button key={v as string} onClick={()=>{setMode(v as any);setOutput(null)}}
            className={cn('flex-1 flex items-center justify-center gap-1.5 py-2 rounded-md text-xs font-semibold uppercase tracking-wide whitespace-nowrap transition-colors min-w-[100px]',
              mode===v?'bg-gold text-navy-dark':'text-surface-muted hover:text-white')}>
            {/* @ts-ignore */}
            <Icon size={11}/>{l as string}
          </button>
        ))}
      </div>

      {mode==='consolidated'&&<div className="flex gap-2 flex-wrap">{[['investor','Investor'],['grant','Grant Body'],['board','Board'],['bank','Bank'],['internal','Internal']].map(([v,l])=><button key={v} onClick={()=>setAudience(v)} className={cn('px-3 py-1.5 rounded-lg text-xs font-medium transition-colors',audience===v?'bg-gold text-navy-dark':'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>{l}</button>)}</div>}
      {mode==='grant'&&<div className="flex gap-2 flex-wrap">{['IRRRB','MN_DEED','LCCMR','GMRPTC','general'].map(f=><button key={f} onClick={()=>setGrantFunder(f)} className={cn('px-3 py-1.5 rounded-lg text-xs font-medium transition-colors',grantFunder===f?'bg-gold text-navy-dark':'bg-navy-500 border border-surface-border text-surface-muted hover:text-white')}>{f.replace(/_/g,' ')}</button>)}</div>}
      {mode==='strategic'&&(
        <div className="flex items-center gap-3">
          <select className="input w-32 text-sm" value={stratYears} onChange={e=>setStratYears(+e.target.value)}>{[1,3,5,10].map(y=><option key={y} value={y}>{y}-Year</option>)}</select>
          <select className="input flex-1 text-sm" value={stratEntity} onChange={e=>setStratEntity(e.target.value)}>
            <option value="">Full Ecosystem (All 4 Entities)</option>
            {Object.entries(ENTITY_CFG).map(([k,cfg])=><option key={k} value={k}>{cfg.label}</option>)}
          </select>
        </div>
      )}

      <button onClick={run} disabled={running} className="btn-primary w-full gap-2 py-3">
        {running?<><RefreshCw size={15} className="animate-spin"/>Claude generating…</>
        : mode==='investor' ? <><TrendingUp size={15}/>Generate Investor Deck</>
        : mode==='grant'    ? <><Shield size={15}/>Generate {grantFunder.replace(/_/g,' ')} Grant Deck</>
        : mode==='strategic'? <><Target size={15}/>Generate {stratYears}-Year Strategic Plan</>
        :                     <><BarChart2 size={15}/>Generate {audience.replace(/_/g,' ')} Report</>}
      </button>

      {output&&(
        <div className="space-y-4 animate-slide-up">
          {output.type==='text'&&<div className="card-raised p-5"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3 flex items-center gap-1.5"><Sparkles size={11}/>NXS Consolidated Report</p><p className="text-sm text-white/85 leading-relaxed whitespace-pre-wrap">{output.data}</p></div>}

          {output.type==='deck'&&output.data.chapters&&(
            <div className="space-y-3">
              <div className="card p-5 border-gold/20 bg-gold/5 text-center">
                <p className="text-xl font-bold text-white mb-1">{output.data.title}</p>
                <p className="text-sm text-surface-muted">{output.data.subtitle}</p>
              </div>
              {output.data.chapters.map((ch:any,i:number)=>(
                <div key={i} className="card p-4">
                  <p className="text-xs text-surface-muted uppercase tracking-wide mb-1">{ch.chapter}</p>
                  <p className="text-sm font-bold text-white mb-2">{ch.headline}</p>
                  <p className="text-sm text-white/80">{ch.body}</p>
                  {ch.data_point&&<p className="text-xs text-gold mt-2 font-semibold">{ch.data_point}</p>}
                </div>
              ))}
              <div className="card p-4 border-green-400/20 bg-green-400/5">
                <p className="text-xs text-green-400 mb-1 font-semibold">Investment Ask</p>
                <p className="text-sm font-bold text-white">{output.data.investment_ask}</p>
              </div>
            </div>
          )}

          {output.type==='grant'&&output.data.sections&&(
            <div className="space-y-3">
              <div className="card p-5 border-gold/20 bg-gold/5"><p className="text-lg font-bold text-white mb-1">{output.data.title}</p><p className="text-xs text-gold">→ {output.data.funder}</p></div>
              {output.data.sections.map((s:any,i:number)=>(
                <div key={i} className="card p-4">
                  <p className="text-xs font-semibold text-surface-muted uppercase tracking-wide mb-1">{s.section}</p>
                  <p className="text-sm text-white/85">{s.content}</p>
                  {s.data&&<p className="text-xs text-gold mt-1.5 font-semibold">{s.data}</p>}
                </div>
              ))}
              {output.data.ask&&<div className="card p-4 border-gold/20 bg-gold/5"><p className="text-xs text-gold mb-1">Funding Ask</p><p className="text-sm font-bold text-white">{output.data.ask}</p></div>}
            </div>
          )}

          {output.type==='strategic'&&(
            <div className="space-y-3">
              {output.data.vision_statement&&<div className="card p-4 border-gold/20 bg-gold/5 text-center"><p className="text-sm font-bold text-white italic">"{output.data.vision_statement}"</p></div>}
              {output.data.strategic_pillars&&(
                <div className="card p-4"><p className="text-xs font-semibold text-gold uppercase tracking-wide mb-2">Strategic Pillars</p><div className="flex flex-wrap gap-2">{output.data.strategic_pillars.map((p:string,i:number)=><span key={i} className="text-xs px-2.5 py-1 rounded-full bg-navy-500 border border-gold/20 text-white">{p}</span>)}</div></div>
              )}
              {output.data.years&&output.data.years.map((yr:any)=>(
                <div key={yr.year} className="card p-4">
                  <div className="flex items-center justify-between mb-2"><p className="text-sm font-bold text-gold">Year {yr.year} — {yr.theme}</p>{yr.revenue_target&&<p className="text-sm font-bold text-white tabular-nums">{fmt(yr.revenue_target)}</p>}</div>
                  {yr.priorities?.map((p:string,i:number)=><p key={i} className="text-xs text-white/70 flex items-center gap-1.5 mb-1"><ChevronRight size={11} className="text-gold"/>{p}</p>)}
                  {yr.milestone&&<p className="text-xs text-gold mt-2 font-semibold">★ {yr.milestone}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
const TABS = [
  {key:'entities',     label:'Entity Dashboard', icon:Building2},
  {key:'business-plan',label:'Business Plans',   icon:FileText},
  {key:'initiatives',  label:'Strategic Initiatives', icon:Target},
  {key:'development',  label:'NGP Development',  icon:Hammer},
  {key:'reports',      label:'Reports & Decks',  icon:TrendingUp},
]

export default function OrgAIPage() {
  const [tab, setTab] = useState('entities')

  return (
    <div className="flex flex-col min-h-full">
      <div className="px-6 pt-6 pb-4 border-b border-surface-border">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Network size={22} className="text-gold"/>NXS Organizational Structure & Business Plan AI</h1>
            <p className="text-sm text-surface-muted mt-0.5">
              <span className="text-blue-400">Nexus Domes Inc.</span>
              {' · '}
              <span className="text-gold">NXS National Complex</span>
              {' · '}
              <span className="text-green-400">Level Playing Field Foundation</span>
              {' · '}
              <span className="text-orange-400">NGP Development</span>
            </p>
          </div>
          <div className="text-right text-xs text-surface-muted">
            <p className="font-medium text-white">Shaun Marline — CEO & ED</p>
            <p>Proctor, MN · ISG #24688001</p>
          </div>
        </div>
      </div>

      <div className="flex border-b border-surface-border overflow-x-auto">
        {TABS.map(({key,label,icon:Icon})=>(
          <button key={key} onClick={()=>setTab(key)}
            className={cn('flex items-center gap-2 px-5 py-3 text-xs font-semibold uppercase tracking-wide whitespace-nowrap transition-colors border-b-2',
              tab===key?'text-gold border-gold':'text-surface-muted hover:text-white border-transparent')}>
            <Icon size={13}/>{label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-6">
        {tab==='entities'     &&<EntityDashboard/>}
        {tab==='business-plan'&&<BusinessPlanBuilder/>}
        {tab==='initiatives'  &&<InitiativesPanel/>}
        {tab==='development'  &&<DevelopmentPipeline/>}
        {tab==='reports'      &&<ReportsPanel/>}
      </div>
    </div>
  )
}
