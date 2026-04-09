'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { Loader2, AlertCircle } from 'lucide-react'
import { authApi } from '@/lib/api'
import { cn } from '@/lib/utils'

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const tokens = await authApi.login(email, password)
      // Route by role
      const dest = {
        admin:    '/dashboard',
        staff:    '/dashboard',
        investor: '/financials',
        sponsor:  '/sponsors',
        member:   '/bookings',
        public:   '/public',
      }[tokens.role] ?? '/dashboard'
      router.push(dest)
    } catch {
      setError('Invalid email or password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-navy-gradient bg-grid-pattern bg-grid px-4">
      <div className="w-full max-w-sm animate-slide-up">

        {/* Logo */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-gold mb-4 shadow-glow">
            <span className="font-display text-2xl text-navy leading-none">NXS</span>
          </div>
          <h1 className="font-display text-3xl tracking-wide text-white">SportAI Suite</h1>
          <p className="text-sm text-surface-muted mt-1">NXS National Complex · Proctor, MN</p>
        </div>

        {/* Form */}
        <div className="card p-6">
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="section-label block mb-1.5">Email</label>
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="you@example.com"
                required
                className="input"
                autoComplete="email"
              />
            </div>
            <div>
              <label className="section-label block mb-1.5">Password</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                className="input"
                autoComplete="current-password"
              />
            </div>

            {error && (
              <div className="flex items-center gap-2 text-red-400 text-sm">
                <AlertCircle size={14} />
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="btn-primary w-full justify-center mt-2">
              {loading ? <Loader2 size={16} className="animate-spin" /> : null}
              Sign In
            </button>
          </form>

          <div className="gold-line mt-5 mb-4" />

          {/* Role guide */}
          <p className="section-label text-center mb-3">Access Levels</p>
          <div className="grid grid-cols-2 gap-1.5 text-[10px]">
            {[
              { role: 'Admin',    desc: 'Full platform access' },
              { role: 'Staff',    desc: 'Ops & event management' },
              { role: 'Investor', desc: 'Financial dashboards' },
              { role: 'Sponsor',  desc: 'Sponsor portal & ROI' },
              { role: 'Member',   desc: 'Booking & profile' },
              { role: 'Public',   desc: 'Schedule & info' },
            ].map(({ role, desc }) => (
              <div key={role} className="flex items-center gap-1.5 px-2 py-1.5 rounded bg-surface border border-surface-border">
                <span className="text-gold font-semibold">{role}</span>
                <span className="text-surface-muted truncate">{desc}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="text-center text-xs text-surface-muted mt-4">
          ISG Project #24688001 · April 2026
        </p>
      </div>
    </div>
  )
}
