// ── Auth ──────────────────────────────────────────────────────────────────────
export type UserRole = 'public' | 'member' | 'sponsor' | 'investor' | 'staff' | 'admin'

export interface AuthUser {
  id: string
  email: string
  display_name: string
  role: UserRole
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  role: UserRole
}

// ── Facility ──────────────────────────────────────────────────────────────────
export type FacilityType =
  | 'large_dome'
  | 'smaller_dome'
  | 'health_center'
  | 'outdoor_soccer'
  | 'hockey_rink'
  | 'campground'

export interface Facility {
  id: string
  name: string
  type: FacilityType
  sqft?: number
  capacity?: number
  is_active: boolean
  ffe_elevation?: number
  dimensions?: string
}

// ── Booking ───────────────────────────────────────────────────────────────────
export type BookingStatus = 'pending' | 'confirmed' | 'waitlist' | 'cancelled' | 'no_show' | 'completed'

export interface Booking {
  id: string
  status: BookingStatus
  facility_name: string
  sport_type: string
  booking_date: string
  start_time: string
  duration_mins: number
  final_price: number
  stripe_payment_intent?: string
  waitlist_position?: number
}

export interface PriceQuote {
  base_rate: number
  demand_score: number
  time_multiplier: number
  experience_multiplier: number
  yield_adjustment: number
  final_price: number
  price_per_hour: number
  availability_pct: number
  recommendation: string
}

// ── Member ────────────────────────────────────────────────────────────────────
export type MembershipTier =
  | 'youth_senior'
  | 'community'
  | 'premier'
  | 'championship'
  | 'elite_performance'

export const MEMBERSHIP_RATES: Record<MembershipTier, number> = {
  youth_senior:      49,
  community:         79,
  premier:          149,
  championship:     199,
  elite_performance: 299,
}

export const MEMBERSHIP_LABELS: Record<MembershipTier, string> = {
  youth_senior:      'Youth / Senior',
  community:         'Community',
  premier:           'Premier',
  championship:      'Championship',
  elite_performance: 'Elite Performance',
}

export interface Member {
  id: string
  first_name: string
  last_name: string
  email: string
  phone?: string
  tier: MembershipTier
  join_date: string
  last_visit?: string
  is_active: boolean
  churn_score?: number
  lifetime_value: number
}

// ── Sponsor ───────────────────────────────────────────────────────────────────
export type SponsorTier = 'title' | 'founding' | 'premium' | 'champion' | 'associate' | 'community'

export const SPONSOR_RATES: Record<SponsorTier, number> = {
  title:     2_000_000,
  founding:    500_000,
  premium:     250_000,
  champion:    100_000,
  associate:    50_000,
  community:    20_000,
}

export interface Sponsor {
  id: string
  company_name: string
  contact_name?: string
  contact_email?: string
  tier: SponsorTier
  sector?: string
  annual_spend: number
  contract_start: string
  contract_end: string
  engagement_score?: number
  renewal_risk?: number
  naming_rights?: string
  is_active: boolean
}

// ── Event ─────────────────────────────────────────────────────────────────────
export type EventCategory =
  | 'national_championship'
  | 'regional_tournament'
  | 'local_league'
  | 'corporate_event'
  | 'camp'
  | 'clinic'
  | 'community'

export interface SportEvent {
  id: string
  name: string
  category: EventCategory
  sport: string
  facility_id?: string
  start_date: string
  end_date: string
  expected_attendance?: number
  actual_attendance?: number
  organizer?: string
  revenue: number
  status: string
}

// ── Revenue ───────────────────────────────────────────────────────────────────
export type RevenueCategory =
  | 'membership' | 'tournament' | 'sponsorship' | 'rental'
  | 'sportai_license' | 'elite_training' | 'food_beverage'
  | 'retail' | 'health_wellness' | 'youth_camps'
  | 'hotel' | 'parking' | 'grant' | 'donation'

export interface RevenueRecord {
  id: string
  date: string
  category: RevenueCategory
  amount: number
  source?: string
  entity: string
}

// ── AI ────────────────────────────────────────────────────────────────────────
export interface ChurnRisk {
  member_id: string
  churn_score: number
  risk_level: 'low' | 'medium' | 'high' | 'critical'
  key_factors: string[]
  recommended_action: string
  retention_offer: string
}

export interface DemandForecast {
  facility_id: string
  forecast_date: string
  predicted_bookings: number
  demand_score: number
  peak_hours: number[]
  recommended_pricing_adjustment: number
  reasoning: string
}

export interface RevenueInsight {
  period: string
  total_revenue: number
  top_stream: string
  underperforming_streams: string[]
  ai_recommendations: string[]
  projected_next_month: number
}

// ── Grants ────────────────────────────────────────────────────────────────────
export type GrantStatus =
  | 'identified' | 'drafting' | 'submitted'
  | 'under_review' | 'awarded' | 'declined' | 'renewed'

export interface Grant {
  id: string
  name: string
  funder: string
  requires_nonprofit: boolean
  amount_requested?: number
  amount_awarded?: number
  deadline?: string
  status: GrantStatus
  ai_match_score?: number
  notes?: string
}

// ── Dashboard stats ───────────────────────────────────────────────────────────
export interface DashboardStats {
  revenue_mtd: number
  revenue_target_mtd: number
  active_members: number
  bookings_today: number
  facility_utilization: number
  active_sponsors: number
  open_grants: number
  events_this_month: number
}

// ── Facility specs (ISG April 2026) ──────────────────────────────────────────
export const NXS_CAMPUS = {
  address:          '704 Kirkus Street, Proctor, MN 55810',
  isg_project:      '24688001',
  plan_date:        'April 2026',
  large_dome:       { sqft: 171700, dimensions: "294' × 584'", ffe: 1252 },
  smaller_dome:     { sqft: 36100,  ffe: 1286 },
  health_center:    { sqft: 15700 },
  daycare_office:   { sqft: 12800,  ffe: 1280 },
  dome_entry:       { sqft: 3700 },
  restroom_shower:  { sqft: 4600 },
  total_indoor:     244200,
  hotel:            { units: 85, stories: 3, ffe: 1240, subsurface_parking: 50 },
  apartments:       { units: 40, stories: 3, ffe: 1240, subsurface_parking: 50 },
  soccer_fields:    { count: 2, dimensions: "195' × 330'" },
  parking_total:    1656,
} as const
