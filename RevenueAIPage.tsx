'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  Cloud, Shield, Grid, Film, Heart, Network, Settings, LayoutDashboard, Calendar, Users, Building2, Trophy,
  DollarSign, Megaphone, Brain, FileText, ListOrdered,
  LogOut, ChevronRight, Tent, Heart,
} from 'lucide-react'
import { authApi } from '@/lib/api'
import type { UserRole } from '@/types'
import { cn } from '@/lib/utils'

interface NavItem {
  label: string
  href: string
  icon: React.ElementType
  roles: UserRole[]
  badge?: string
}

const NAV: NavItem[] = [
  { label: 'Dashboard',    href: '/dashboard',   icon: LayoutDashboard, roles: ['staff','admin','investor'] },
  { label: 'Bookings',     href: '/bookings',    icon: Calendar,        roles: ['member','staff','admin'] },
  { label: 'Members',      href: '/members',     icon: Users,           roles: ['staff','admin'] },
  { label: 'Events',       href: '/events',      icon: Trophy,          roles: ['staff','admin'] },
  { label: 'Tournaments',  href: '/tournaments', icon: Trophy,          roles: ['staff','admin'], badge: 'AI' },
  { label: 'Weather AI',   href: '/weather',     icon: Cloud,           roles: ['staff','admin'], badge: 'AI' },
  { label: 'Membership AI', href: '/membership-ai', icon: Users,          roles: ['staff','admin'], badge: 'AI' },
  { label: 'Board AI',      href: '/board',        icon: Shield,         roles: ['staff','admin'], badge: 'AI' },
  { label: 'Court & Turf AI', href: '/court-turf',  icon: Grid,           roles: ['staff','admin'], badge: 'AI' },
  { label: 'Replay AI',      href: '/replay',       icon: Film,           roles: ['staff','admin'], badge: 'AI' },
  { label: 'Foundation AI',  href: '/foundation',  icon: Heart,          roles: ['staff','admin'], badge: 'AI' },
  { label: 'Org & Business AI',href: '/org',          icon: Network,        roles: ['staff','admin'], badge: 'AI' },
  { label: 'Waitlist AI',      href: '/waitlist',     icon: ListOrdered,    roles: ['staff','admin'], badge: 'AI' },
  { label: 'Revenue AI',       href: '/revenue-ai',   icon: TrendingUp,     roles: ['staff','admin','investor'], badge: 'AI' },
  { label: 'Docs',             href: '/docs',         icon: BookOpen,       roles: ['staff','admin','investor'] },
  // Settings
  { label: 'API Keys',          href: '/settings/api-keys', icon: Settings,   roles: ['admin'] },
  { label: 'Billing',           href: '/settings/billing',  icon: Settings,   roles: ['admin'] },
  { label: 'Team',              href: '/settings/team',     icon: Users,      roles: ['admin'] },
  { label: 'Facilities',   href: '/facilities',  icon: Building2,       roles: ['staff','admin'] },
  { label: 'Sponsors',     href: '/sponsors',    icon: Megaphone,       roles: ['sponsor','staff','admin'] },
  { label: 'Financials',   href: '/financials',  icon: DollarSign,      roles: ['investor','admin'] },
  { label: 'Grants',       href: '/grants',      icon: FileText,        roles: ['staff','admin'] },
  { label: 'Health',       href: '/health',      icon: Heart,           roles: ['member','staff','admin'] },
  { label: 'Campground',   href: '/campground',  icon: Tent,            roles: ['member','staff','admin'] },
  { label: 'AI Engine',    href: '/ai',          icon: Brain,           roles: ['staff','admin'], badge: 'AI' },
  { label: 'Admin',        href: '/admin',       icon: Settings,        roles: ['admin'] },
]

interface SidebarProps {
  role: UserRole
  displayName: string
}

export function Sidebar({ role, displayName }: SidebarProps) {
  const path = usePathname()
  const visible = NAV.filter(item => item.roles.includes(role))

  return (
    <aside className="fixed inset-y-0 left-0 z-50 w-60 flex flex-col bg-navy border-r border-surface-border">

      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-surface-border">
        <div className="flex-shrink-0 w-8 h-8 rounded bg-gold flex items-center justify-center">
          <span className="font-display text-navy text-sm leading-none">NXS</span>
        </div>
        <div className="min-w-0">
          <p className="font-display text-lg leading-none text-white tracking-wide">SportAI</p>
          <p className="text-[10px] text-surface-muted mt-0.5 truncate">National Complex</p>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto scrollbar-none px-2 py-4 space-y-0.5">
        <p className="section-label px-3 mb-3">Navigation</p>
        {visible.map((item) => {
          const active = path === item.href || path.startsWith(item.href + '/')
          const Icon = item.icon
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn('nav-item group', active && 'nav-item-active')}
            >
              <Icon size={16} className={active ? 'text-gold' : 'text-surface-muted group-hover:text-white'} />
              <span className="flex-1">{item.label}</span>
              {item.badge && (
                <span className="badge-gold text-[9px] px-1.5 py-0.5">{item.badge}</span>
              )}
              {active && <ChevronRight size={12} className="text-gold opacity-60" />}
            </Link>
          )
        })}
      </nav>

      {/* User */}
      <div className="border-t border-surface-border px-3 py-4">
        <div className="flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-surface transition-colors">
          <div className="w-8 h-8 rounded-full bg-gold/20 border border-gold/30 flex items-center justify-center flex-shrink-0">
            <span className="text-gold text-xs font-bold">
              {displayName.charAt(0).toUpperCase()}
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-white truncate">{displayName}</p>
            <p className="text-[10px] text-surface-muted capitalize">{role}</p>
          </div>
          <button
            onClick={authApi.logout}
            className="text-surface-muted hover:text-red-400 transition-colors"
            title="Sign out"
          >
            <LogOut size={14} />
          </button>
        </div>
      </div>
    </aside>
  )
}
