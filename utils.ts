import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatCurrency(value: number, compact = false): string {
  if (compact && value >= 1_000_000)
    return `$${(value / 1_000_000).toFixed(1)}M`
  if (compact && value >= 1_000)
    return `$${(value / 1_000).toFixed(0)}K`
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value)
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('en-US').format(value)
}

export function formatPct(value: number, decimals = 1): string {
  return `${(value * 100).toFixed(decimals)}%`
}

export function riskColor(score: number): string {
  if (score >= 0.75) return 'text-red-400'
  if (score >= 0.5)  return 'text-amber-400'
  if (score >= 0.25) return 'text-yellow-400'
  return 'text-emerald-400'
}

export function riskLabel(score: number): string {
  if (score >= 0.75) return 'critical'
  if (score >= 0.5)  return 'high'
  if (score >= 0.25) return 'medium'
  return 'low'
}

export function demandLabel(score: number): string {
  if (score >= 0.8) return 'Peak'
  if (score >= 0.6) return 'High'
  if (score >= 0.4) return 'Moderate'
  if (score >= 0.2) return 'Low'
  return 'Off-Peak'
}

export function statusBadgeClass(status: string): string {
  const map: Record<string, string> = {
    confirmed:  'badge-green',
    completed:  'badge-green',
    awarded:    'badge-green',
    pending:    'badge-yellow',
    under_review: 'badge-yellow',
    drafting:   'badge-yellow',
    waitlist:   'badge-blue',
    submitted:  'badge-blue',
    cancelled:  'badge-red',
    declined:   'badge-red',
    no_show:    'badge-red',
    identified: 'badge-muted',
  }
  return map[status] ?? 'badge-muted'
}
