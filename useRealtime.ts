/**
 * useRealtime — WebSocket hook for SportAI real-time channels.
 *
 * Channels:
 *   bookings   — confirmed/cancelled/waitlist events
 *   facility   — utilization % per surface (every 30s)
 *   alerts     — AI-generated churn, demand, grant, renewal alerts
 *   dashboard  — aggregated stats (every 60s)
 *
 * Usage:
 *   const { data, connected } = useRealtime<BookingEvent>('bookings')
 *   const { data: stats }     = useRealtime<DashboardStats>('dashboard')
 */

'use client'

import { useEffect, useRef, useState, useCallback } from 'react'
import Cookies from 'js-cookie'

const WS_BASE = (process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000')
  .replace('http://', 'ws://')
  .replace('https://', 'wss://')

type Channel = 'bookings' | 'facility' | 'alerts' | 'dashboard'

interface UseRealtimeOptions {
  enabled?: boolean
  onMessage?: (data: unknown) => void
}

interface UseRealtimeReturn<T> {
  data: T | null
  history: T[]
  connected: boolean
  error: string | null
}

export function useRealtime<T = unknown>(
  channel: Channel,
  options: UseRealtimeOptions = {}
): UseRealtimeReturn<T> {
  const { enabled = true, onMessage } = options
  const [data,      setData]      = useState<T | null>(null)
  const [history,   setHistory]   = useState<T[]>([])
  const [connected, setConnected] = useState(false)
  const [error,     setError]     = useState<string | null>(null)
  const ws      = useRef<WebSocket | null>(null)
  const ping    = useRef<ReturnType<typeof setInterval> | null>(null)
  const reconnect = useRef<ReturnType<typeof setTimeout> | null>(null)
  const attempts  = useRef(0)

  const connect = useCallback(() => {
    if (!enabled) return
    const token = Cookies.get('access_token')
    if (!token) { setError('No auth token'); return }

    const url = `${WS_BASE}/ws/${channel}?token=${token}`
    const socket = new WebSocket(url)
    ws.current = socket

    socket.onopen = () => {
      setConnected(true)
      setError(null)
      attempts.current = 0
      // Keepalive ping every 25 seconds
      ping.current = setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) socket.send('ping')
      }, 25_000)
    }

    socket.onmessage = (evt) => {
      try {
        const parsed = JSON.parse(evt.data) as T
        if ((parsed as any).type === 'pong') return
        setData(parsed)
        setHistory(h => [parsed, ...h].slice(0, 50))
        onMessage?.(parsed)
      } catch { /* ignore malformed */ }
    }

    socket.onerror = () => setError('WebSocket error')

    socket.onclose = () => {
      setConnected(false)
      if (ping.current) clearInterval(ping.current)
      // Exponential backoff: 1s, 2s, 4s, 8s, max 30s
      const delay = Math.min(1000 * Math.pow(2, attempts.current), 30_000)
      attempts.current++
      reconnect.current = setTimeout(connect, delay)
    }
  }, [channel, enabled, onMessage])

  useEffect(() => {
    connect()
    return () => {
      ws.current?.close()
      if (ping.current)    clearInterval(ping.current)
      if (reconnect.current) clearTimeout(reconnect.current)
    }
  }, [connect])

  return { data, history, connected, error }
}

// ── Typed convenience hooks ───────────────────────────────────────────────────

export interface BookingEvent {
  type:        'confirmed' | 'cancelled' | 'waitlist_promoted' | 'waitlist_added'
  booking_id:  string
  facility:    string
  sport_type:  string
  start_time:  string
  status:      string
  timestamp:   string
}

export interface FacilityUtilization {
  type:      'utilization'
  timestamp: string
  data:      Record<string, number>  // e.g. { 'Large Dome': 0.81, ... }
}

export interface RealtimeAlert {
  type:       'churn_alert' | 'demand_surge' | 'grant_deadline' | 'renewal_risk' | 'waitlist_full'
  severity:   'info' | 'warning' | 'critical'
  title:      string
  body:       string
  action_url?: string
  timestamp:  string
}

export interface DashboardStats {
  type:             'stats'
  timestamp:        string
  revenue_mtd:      number
  bookings_today:   number
  active_members:   number
  utilization_avg:  number
  alerts_count:     number
  waitlist_count:   number
}

export const useBookingStream    = (opts?: UseRealtimeOptions) =>
  useRealtime<BookingEvent>('bookings', opts)

export const useFacilityStream   = (opts?: UseRealtimeOptions) =>
  useRealtime<FacilityUtilization>('facility', opts)

export const useAlertStream      = (opts?: UseRealtimeOptions) =>
  useRealtime<RealtimeAlert>('alerts', opts)

export const useDashboardStream  = (opts?: UseRealtimeOptions) =>
  useRealtime<DashboardStats>('dashboard', opts)
