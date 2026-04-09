'use client'

import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Key, Plus, Trash2, Copy, Eye, EyeOff, RefreshCw, CheckCircle, AlertTriangle, Shield } from 'lucide-react'
import { cn } from '@/lib/utils'
import api from '@/lib/api'

interface APIKey {
  id: string; name: string; key_prefix: string; scope: string
  is_active: boolean; calls_total: number; calls_today: number
  last_used_at: string|null; expires_at: string|null; created_at: string
}

const scopeApi = {
  list:   () => api.get<APIKey[]>('/api/saas/api-keys').then(r => r.data),
  create: (d: any) => api.post('/api/saas/api-keys', d).then(r => r.data),
  revoke: (id: string) => api.delete(`/api/saas/api-keys/${id}`),
}

const SCOPES = [
  { value: 'full',       label: 'Full Access',    desc: 'Read + write all endpoints' },
  { value: 'read_only',  label: 'Read Only',      desc: 'GET requests only' },
  { value: 'analytics',  label: 'Analytics Only', desc: 'Reports and analytics endpoints' },
  { value: 'webhooks',   label: 'Webhooks',       desc: 'Webhook receiver only' },
]

export default function APIKeysPage() {
  const qc = useQueryClient()
  const { data: keys = [], isLoading } = useQuery({ queryKey: ['api-keys'], queryFn: scopeApi.list })
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ name: '', scope: 'full', expires_in_days: '' })
  const [newKey, setNewKey] = useState<{ raw_key: string; name: string } | null>(null)
  const [copied, setCopied] = useState(false)
  const [loading, setLoading] = useState(false)

  const create = async () => {
    if (!form.name.trim()) return
    setLoading(true)
    try {
      const r = await scopeApi.create({
        name: form.name, scope: form.scope,
        expires_in_days: form.expires_in_days ? +form.expires_in_days : null,
      })
      setNewKey({ raw_key: r.raw_key, name: r.name })
      setCreating(false)
      setForm({ name: '', scope: 'full', expires_in_days: '' })
      qc.invalidateQueries({ queryKey: ['api-keys'] })
    } finally { setLoading(false) }
  }

  const revoke = async (id: string) => {
    if (!confirm('Revoke this API key? It will stop working immediately.')) return
    await scopeApi.revoke(id)
    qc.invalidateQueries({ queryKey: ['api-keys'] })
  }

  const copyKey = () => {
    if (!newKey) return
    navigator.clipboard.writeText(newKey.raw_key)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Key size={20} className="text-gold" /> API Keys</h1>
          <p className="text-sm text-surface-muted mt-0.5">Authenticate your integrations and programmatic access</p>
        </div>
        <button onClick={() => setCreating(true)} className="btn-primary gap-2 py-2.5">
          <Plus size={14} /> Create API Key
        </button>
      </div>

      {/* New key revealed */}
      {newKey && (
        <div className="card p-5 mb-6 border-green-400/30 bg-green-400/5">
          <div className="flex items-start gap-3">
            <CheckCircle size={18} className="text-green-400 flex-shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-green-400 mb-1">API key created — copy it now!</p>
              <p className="text-xs text-surface-muted mb-3">This is the only time you'll see this key. Store it securely.</p>
              <div className="flex items-center gap-2">
                <code className="flex-1 px-3 py-2 rounded-lg bg-navy-500 border border-surface-border text-xs text-white font-mono truncate">{newKey.raw_key}</code>
                <button onClick={copyKey} className={cn('btn-secondary gap-1.5 text-xs flex-shrink-0', copied && 'text-green-400')}>
                  {copied ? <><CheckCircle size={12}/>Copied!</> : <><Copy size={12}/>Copy</>}
                </button>
              </div>
            </div>
          </div>
          <button onClick={() => setNewKey(null)} className="text-xs text-surface-muted mt-3 hover:text-white">I've copied it — dismiss</button>
        </div>
      )}

      {/* Create form */}
      {creating && (
        <div className="card p-5 mb-6">
          <h3 className="text-sm font-semibold text-white mb-4">New API Key</h3>
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-xs text-surface-muted uppercase tracking-wide font-medium mb-1.5">Key Name *</label>
              <input className="input" placeholder="e.g. Production Integration"
                value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} />
            </div>
            <div>
              <label className="block text-xs text-surface-muted uppercase tracking-wide font-medium mb-1.5">Expires In (days)</label>
              <input className="input" type="number" placeholder="Never"
                value={form.expires_in_days} onChange={e => setForm(f => ({ ...f, expires_in_days: e.target.value }))} />
            </div>
          </div>
          <div className="mb-4">
            <label className="block text-xs text-surface-muted uppercase tracking-wide font-medium mb-2">Scope</label>
            <div className="grid grid-cols-2 gap-2">
              {SCOPES.map(s => (
                <button key={s.value} onClick={() => setForm(f => ({ ...f, scope: s.value }))}
                  className={cn('text-left p-3 rounded-xl border transition-colors',
                    form.scope === s.value ? 'border-gold/40 bg-gold/5' : 'border-surface-border bg-navy-500 hover:border-gold/20')}>
                  <p className="text-xs font-semibold text-white">{s.label}</p>
                  <p className="text-xs text-surface-muted">{s.desc}</p>
                </button>
              ))}
            </div>
          </div>
          <div className="flex gap-2">
            <button onClick={create} disabled={loading || !form.name.trim()} className="btn-primary gap-2">
              {loading ? <RefreshCw size={14} className="animate-spin" /> : <Key size={14} />}
              {loading ? 'Creating…' : 'Create Key'}
            </button>
            <button onClick={() => setCreating(false)} className="btn-ghost">Cancel</button>
          </div>
        </div>
      )}

      {/* Keys list */}
      {isLoading ? (
        <div className="flex items-center justify-center py-12 gap-2 text-surface-muted"><RefreshCw size={16} className="animate-spin" /></div>
      ) : (
        <div className="card overflow-hidden">
          <div className="px-4 py-3 border-b border-surface-border flex items-center gap-2">
            <Shield size={13} className="text-gold" />
            <p className="text-sm font-semibold text-white">{keys.length} API {keys.length === 1 ? 'Key' : 'Keys'}</p>
          </div>
          {keys.length === 0 ? (
            <div className="flex flex-col items-center py-12 gap-3 text-surface-muted">
              <Key size={32} className="opacity-20" />
              <p className="text-sm">No API keys yet</p>
            </div>
          ) : (
            <div className="divide-y divide-surface-border/50">
              {keys.map(k => (
                <div key={k.id} className="flex items-center gap-4 px-4 py-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <p className="text-sm font-semibold text-white">{k.name}</p>
                      <span className={cn('text-xs px-1.5 py-0.5 rounded font-medium',
                        k.is_active ? 'bg-green-400/10 text-green-400' : 'bg-red-400/10 text-red-400')}>
                        {k.is_active ? 'Active' : 'Revoked'}
                      </span>
                      <span className="text-xs px-1.5 py-0.5 rounded bg-navy-500 border border-surface-border text-surface-muted capitalize">{k.scope.replace(/_/g, ' ')}</span>
                    </div>
                    <div className="flex items-center gap-3 text-xs text-surface-muted">
                      <code className="font-mono">{k.key_prefix}</code>
                      <span>·</span>
                      <span>{k.calls_total.toLocaleString()} total calls</span>
                      {k.last_used_at && <span>· Last used {new Date(k.last_used_at).toLocaleDateString()}</span>}
                      {k.expires_at && <span className="text-orange-400">· Expires {new Date(k.expires_at).toLocaleDateString()}</span>}
                    </div>
                  </div>
                  {k.is_active && (
                    <button onClick={() => revoke(k.id)} title="Revoke key"
                      className="text-surface-muted hover:text-red-400 transition-colors p-1.5">
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Usage guide */}
      <div className="card-raised p-5 mt-6">
        <p className="text-xs font-semibold text-gold uppercase tracking-wide mb-3">API Authentication</p>
        <p className="text-xs text-surface-muted mb-3">Pass your API key in the Authorization header:</p>
        <code className="block text-xs font-mono bg-navy-500 border border-surface-border rounded-lg px-4 py-3 text-green-400 whitespace-pre">
{`curl https://api.sportaisuite.com/api/bookings \\
  -H "Authorization: Bearer sk_live_YOUR_API_KEY"`}
        </code>
        <p className="text-xs text-surface-muted mt-3">
          Full API documentation at{' '}
          <a href="https://docs.sportaisuite.com" className="text-gold hover:underline">docs.sportaisuite.com</a>
        </p>
      </div>
    </div>
  )
}
