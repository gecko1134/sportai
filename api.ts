import axios, { type AxiosInstance } from 'axios'
import Cookies from 'js-cookie'
import type {
  AuthTokens, AuthUser, Booking, PriceQuote,
  Member, Sponsor, SportEvent, DashboardStats,
  ChurnRisk, DemandForecast, RevenueInsight, Grant,
} from '@/types'

const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

// ── Axios instance ────────────────────────────────────────────────────────────
const api: AxiosInstance = axios.create({
  baseURL: BASE,
  headers: { 'Content-Type': 'application/json' },
})

// Attach JWT on every request
api.interceptors.request.use((config) => {
  const token = Cookies.get('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auto-refresh on 401
api.interceptors.response.use(
  (res) => res,
  async (err) => {
    if (err.response?.status === 401) {
      const refresh = Cookies.get('refresh_token')
      if (refresh) {
        try {
          const { data } = await axios.post<AuthTokens>(`${BASE}/api/auth/refresh`, { refresh_token: refresh })
          Cookies.set('access_token', data.access_token, { secure: true, sameSite: 'strict' })
          err.config.headers.Authorization = `Bearer ${data.access_token}`
          return api(err.config)
        } catch {
          Cookies.remove('access_token')
          Cookies.remove('refresh_token')
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(err)
  }
)

// ── Auth ──────────────────────────────────────────────────────────────────────
export const authApi = {
  login: async (email: string, password: string): Promise<AuthTokens> => {
    const form = new URLSearchParams({ username: email, password })
    const { data } = await api.post<AuthTokens>('/api/auth/token', form, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    Cookies.set('access_token',  data.access_token,  { secure: true, sameSite: 'strict' })
    Cookies.set('refresh_token', data.refresh_token, { secure: true, sameSite: 'strict' })
    return data
  },

  me: async (): Promise<AuthUser> => {
    const { data } = await api.get<AuthUser>('/api/auth/me')
    return data
  },

  logout: () => {
    Cookies.remove('access_token')
    Cookies.remove('refresh_token')
    window.location.href = '/login'
  },
}

// ── Bookings ──────────────────────────────────────────────────────────────────
export const bookingsApi = {
  getPrice: async (params: {
    facility_id: string
    sport_type: string
    booking_date: string
    start_time: string
    duration_mins: number
  }): Promise<PriceQuote> => {
    const { data } = await api.post<PriceQuote>('/api/bookings/price', params)
    return data
  },

  create: async (payload: {
    facility_id: string
    sport_type: string
    booking_date: string
    start_time: string
    duration_mins: number
    expected_price: number
  }): Promise<Booking> => {
    const { data } = await api.post<Booking>('/api/bookings/', payload)
    return data
  },

  list: async (params?: { facility_id?: string; booking_date?: string }): Promise<Booking[]> => {
    const { data } = await api.get<Booking[]>('/api/bookings/', { params })
    return data
  },

  cancel: async (id: string): Promise<void> => {
    await api.delete(`/api/bookings/${id}`)
  },
}

// ── Members ───────────────────────────────────────────────────────────────────
export const membersApi = {
  list: async (): Promise<Member[]> => {
    const { data } = await api.get<Member[]>('/api/members/')
    return data
  },
  get: async (id: string): Promise<Member> => {
    const { data } = await api.get<Member>(`/api/members/${id}`)
    return data
  },
}

// ── Sponsors ──────────────────────────────────────────────────────────────────
export const sponsorsApi = {
  list: async (): Promise<Sponsor[]> => {
    const { data } = await api.get<Sponsor[]>('/api/sponsors/')
    return data
  },
}

// ── Events ────────────────────────────────────────────────────────────────────
export const eventsApi = {
  list: async (): Promise<SportEvent[]> => {
    const { data } = await api.get<SportEvent[]>('/api/events/')
    return data
  },
}

// ── Financials ────────────────────────────────────────────────────────────────
export const financialsApi = {
  dashboard: async (): Promise<DashboardStats> => {
    const { data } = await api.get<DashboardStats>('/api/financials/dashboard')
    return data
  },
}

// ── Grants ────────────────────────────────────────────────────────────────────
export const grantsApi = {
  list: async (): Promise<Grant[]> => {
    const { data } = await api.get<Grant[]>('/api/grants/')
    return data
  },
}

// ── AI Engine ─────────────────────────────────────────────────────────────────
export const aiApi = {
  churnRisk: async (memberId: string): Promise<ChurnRisk> => {
    const { data } = await api.get<ChurnRisk>(`/api/ai/churn/${memberId}`)
    return data
  },

  demandForecast: async (facilityId: string, targetDate: string): Promise<DemandForecast> => {
    const { data } = await api.post<DemandForecast>('/api/ai/demand-forecast', {
      facility_id: facilityId,
      target_date: targetDate,
    })
    return data
  },

  revenueInsights: async (period = 'last_30_days'): Promise<RevenueInsight> => {
    const { data } = await api.get<RevenueInsight>('/api/ai/revenue-insights', { params: { period } })
    return data
  },

  chat: async (message: string): Promise<{ response: string }> => {
    const { data } = await api.get<{ response: string }>('/api/ai/facility-chat', { params: { message } })
    return data
  },
}

export default api
