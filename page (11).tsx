// app/public/page.tsx — no authentication required
import { Calendar, MapPin, Clock, ChevronRight, Trophy, Star } from 'lucide-react'
import Link from 'next/link'

const PUBLIC_SCHEDULE = [
  { time: '06:00', facility: 'Large Dome',    sport: 'Open Turf',          available: true,  price: 149 },
  { time: '07:00', facility: 'Large Dome',    sport: 'Soccer Practice',    available: false, price: 175 },
  { time: '08:00', facility: 'Smaller Dome',  sport: 'Open Basketball',    available: true,  price: 100 },
  { time: '09:00', facility: 'Large Dome',    sport: 'Youth Soccer',       available: false, price: 175 },
  { time: '09:00', facility: 'Soccer Field A',sport: 'Adult Soccer League',available: true,  price: 60  },
  { time: '10:00', facility: 'Smaller Dome',  sport: 'Volleyball',         available: true,  price: 100 },
  { time: '11:00', facility: 'Large Dome',    sport: 'Open Turf',          available: true,  price: 175 },
  { time: '12:00', facility: 'Smaller Dome',  sport: 'Pickleball Open',    available: true,  price: 85  },
  { time: '17:00', facility: 'Large Dome',    sport: 'Soccer League',      available: false, price: 236 },
  { time: '18:00', facility: 'Smaller Dome',  sport: 'Basketball League',  available: false, price: 135 },
  { time: '19:00', facility: 'Large Dome',    sport: 'Open Turf',          available: true,  price: 236 },
  { time: '20:00', facility: 'Smaller Dome',  sport: 'Adult Volleyball',   available: true,  price: 135 },
]

const UPCOMING_EVENTS = [
  { name: 'Upper Midwest Soccer Championship',  date: 'Apr 12–14', category: 'National', sport: 'Soccer'    },
  { name: 'NXS Spring Basketball Classic',      date: 'Apr 19–20', category: 'Regional', sport: 'Basketball'},
  { name: 'Proctor Corporate Challenge',        date: 'Apr 26',    category: 'Corporate',sport: 'Multi'     },
  { name: 'D1 Training Elite Camp',             date: 'May 3–7',   category: 'Camp',     sport: 'Multi'     },
]

export default function PublicSchedulePage() {
  const today = new Date().toLocaleDateString('en-US', { weekday:'long', month:'long', day:'numeric', year:'numeric' })

  return (
    <div className="min-h-screen bg-navy-gradient bg-grid-pattern bg-grid">

      {/* Header */}
      <header className="border-b border-surface-border bg-navy/95 backdrop-blur-sm">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-gold flex items-center justify-center">
              <span className="font-display text-navy text-sm">NXS</span>
            </div>
            <div>
              <p className="font-display text-lg text-white tracking-wide leading-none">NXS National Complex</p>
              <p className="text-[10px] text-surface-muted mt-0.5">704 Kirkus Street · Proctor, MN</p>
            </div>
          </div>
          <Link href="/login" className="btn-primary text-sm">
            Member Login <ChevronRight size={14} />
          </Link>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8 space-y-8">

        {/* Hero */}
        <div className="text-center py-6">
          <p className="section-label mb-3">Today's Schedule</p>
          <h1 className="font-display text-4xl text-white tracking-wide mb-2">{today}</h1>
          <p className="text-surface-muted text-sm">
            Walk-ins welcome · Members get priority booking · 
            <Link href="/login" className="text-gold hover:underline ml-1">Sign in to book</Link>
          </p>
        </div>

        {/* Campus quick facts */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { label: 'Large Dome',      value: "294' × 584'",    sub: '171,700 sq ft turf' },
            { label: 'Smaller Dome',    value: '36,100 sq ft',   sub: 'Full hardcourt' },
            { label: 'Outdoor Fields',  value: '(2) Soccer',     sub: "195' × 330' each" },
            { label: 'Parking',         value: '1,656 stalls',   sub: 'Free for all guests' },
          ].map(({ label, value, sub }) => (
            <div key={label} className="card p-3 text-center">
              <p className="font-mono font-bold text-gold">{value}</p>
              <p className="text-xs text-white mt-0.5">{label}</p>
              <p className="text-[10px] text-surface-muted">{sub}</p>
            </div>
          ))}
        </div>

        {/* Today's availability */}
        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-surface-border flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Calendar size={15} className="text-gold" />
              <p className="font-semibold text-white">Availability Today</p>
            </div>
            <div className="flex items-center gap-3 text-xs text-surface-muted">
              <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-400" /> Open</span>
              <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-400" /> Booked</span>
            </div>
          </div>
          <div className="divide-y divide-surface-border">
            {PUBLIC_SCHEDULE.map((slot, i) => (
              <div key={i} className="px-5 py-3 flex items-center gap-4 hover:bg-surface/30 transition-colors">
                <div className="w-14 flex-shrink-0">
                  <p className="font-mono text-sm text-white">{slot.time}</p>
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-white">{slot.sport}</p>
                  <p className="text-xs text-surface-muted flex items-center gap-1 mt-0.5">
                    <MapPin size={9} /> {slot.facility}
                  </p>
                </div>
                <div className="text-right flex-shrink-0">
                  <p className="text-sm font-mono text-white">${slot.price}<span className="text-xs text-surface-muted">/hr</span></p>
                </div>
                <div className="w-24 text-right flex-shrink-0">
                  {slot.available ? (
                    <Link href="/login?redirect=/bookings" className="btn-primary text-xs px-3 py-1.5">
                      Book
                    </Link>
                  ) : (
                    <span className="badge-red text-[10px]">Full</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Upcoming events */}
        <div>
          <div className="flex items-center gap-2 mb-4">
            <Trophy size={15} className="text-gold" />
            <p className="font-semibold text-white">Upcoming Events</p>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {UPCOMING_EVENTS.map(e => (
              <div key={e.name} className="card p-4 flex items-center gap-3">
                <div className="flex-shrink-0 w-12 h-12 rounded-xl bg-gold/10 border border-gold/20 flex items-center justify-center">
                  <Trophy size={18} className="text-gold" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-white text-sm leading-snug">{e.name}</p>
                  <div className="flex items-center gap-2 mt-0.5 text-xs text-surface-muted">
                    <Clock size={9} /> {e.date} · {e.sport}
                    <span className="badge-gold text-[9px] ml-1">{e.category}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* CTA */}
        <div className="card p-8 text-center border-gold/20">
          <Star size={24} className="text-gold mx-auto mb-3" />
          <h2 className="font-display text-2xl text-white tracking-wide mb-2">Become a Member</h2>
          <p className="text-sm text-surface-muted mb-5">
            Members get priority booking, 20–30% F&B discounts, guest passes, and Health Center access.<br />
            Plans starting at $49/month.
          </p>
          <div className="flex gap-3 justify-center">
            <Link href="/login" className="btn-primary">Get Started <ChevronRight size={14} /></Link>
            <Link href="/login" className="btn-secondary">View Membership Plans</Link>
          </div>
        </div>

        {/* Footer */}
        <footer className="text-center text-xs text-surface-muted pb-4">
          <p>NXS National Complex · 704 Kirkus Street, Proctor, MN 55810</p>
          <p className="mt-1">ISG Engineering Project #24688001 · April 2026 · Funded by visitors, not taxpayers</p>
        </footer>
      </main>
    </div>
  )
}
