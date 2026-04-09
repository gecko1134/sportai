'use client'

/**
 * StripePayment — embedded Stripe Elements payment form.
 * Integrates into the booking flow at the confirmation step.
 *
 * Flow:
 *   1. Backend creates PaymentIntent via /api/bookings/ → returns client_secret
 *   2. This component loads Stripe Elements with the client_secret
 *   3. User enters card → Stripe confirms → webhook fires → booking status → confirmed
 *   4. onSuccess() callback redirects to confirmation screen
 */

import { useState } from 'react'
import {
  Elements,
  PaymentElement,
  useStripe,
  useElements,
} from '@stripe/react-stripe-js'
import { loadStripe } from '@stripe/stripe-js'
import { Loader2, Lock, CreditCard, ShieldCheck } from 'lucide-react'
import { formatCurrency, cn } from '@/lib/utils'

const stripePromise = loadStripe(
  process.env.NEXT_PUBLIC_STRIPE_PUB_KEY ?? ''
)

// ── Stripe appearance matching NXS brand ─────────────────────────────────────
const STRIPE_APPEARANCE = {
  theme: 'night' as const,
  variables: {
    colorPrimary:          '#C9A84C',
    colorBackground:       '#0F2D4E',
    colorText:             '#FFFFFF',
    colorTextSecondary:    '#8896A6',
    colorDanger:           '#EF4444',
    fontFamily:            '"DM Sans", system-ui, sans-serif',
    borderRadius:          '8px',
    spacingUnit:           '4px',
  },
  rules: {
    '.Input': {
      border:          '1px solid #1E3D6B',
      backgroundColor: '#0A2240',
    },
    '.Input:focus': {
      border:     '1px solid #C9A84C',
      boxShadow:  '0 0 0 2px rgba(201,168,76,0.2)',
    },
    '.Label': { color: '#8896A6', fontWeight: '500' },
    '.Tab':   { border: '1px solid #1E3D6B', backgroundColor: '#0A2240' },
    '.Tab--selected': { border: '1px solid #C9A84C', backgroundColor: '#0F2D4E' },
  },
}

// ── Inner form (must be inside <Elements>) ────────────────────────────────────
function PaymentForm({
  amount,
  bookingId,
  onSuccess,
  onCancel,
}: {
  amount: number
  bookingId: string
  onSuccess: () => void
  onCancel:  () => void
}) {
  const stripe   = useStripe()
  const elements = useElements()
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState<string | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!stripe || !elements) return

    setLoading(true)
    setError(null)

    const { error: submitError } = await elements.submit()
    if (submitError) {
      setError(submitError.message ?? 'Payment failed')
      setLoading(false)
      return
    }

    const { error: confirmError } = await stripe.confirmPayment({
      elements,
      confirmParams: {
        return_url: `${window.location.origin}/bookings/confirmed?booking_id=${bookingId}`,
      },
      redirect: 'if_required',
    })

    if (confirmError) {
      setError(confirmError.message ?? 'Payment failed')
      setLoading(false)
    } else {
      // Payment succeeded without redirect (card, no 3DS)
      onSuccess()
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* Summary */}
      <div className="flex items-center justify-between p-4 bg-surface-raised rounded-xl border border-surface-border">
        <div className="flex items-center gap-2">
          <CreditCard size={16} className="text-gold" />
          <span className="text-sm text-white">Total due</span>
        </div>
        <span className="font-mono font-bold text-gold text-lg">{formatCurrency(amount)}</span>
      </div>

      {/* Stripe Elements */}
      <div className="rounded-xl overflow-hidden border border-surface-border p-4 bg-navy">
        <PaymentElement
          options={{
            layout: 'tabs',
            wallets: { applePay: 'auto', googlePay: 'auto' },
          }}
        />
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 text-red-400 text-sm">
          <span className="w-2 h-2 rounded-full bg-red-400 flex-shrink-0" />
          {error}
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-3">
        <button type="button" onClick={onCancel} className="btn-secondary flex-1 justify-center">
          Back
        </button>
        <button
          type="submit"
          disabled={!stripe || loading}
          className="btn-primary flex-1 justify-center disabled:opacity-60"
        >
          {loading
            ? <Loader2 size={16} className="animate-spin" />
            : <Lock size={14} />
          }
          {loading ? 'Processing...' : `Pay ${formatCurrency(amount)}`}
        </button>
      </div>

      {/* Trust badges */}
      <div className="flex items-center justify-center gap-4 text-xs text-surface-muted">
        <span className="flex items-center gap-1">
          <ShieldCheck size={11} className="text-emerald-400" /> SSL encrypted
        </span>
        <span className="flex items-center gap-1">
          <Lock size={11} /> Powered by Stripe
        </span>
      </div>
    </form>
  )
}

// ── Public component ──────────────────────────────────────────────────────────
export function StripePayment({
  clientSecret,
  amount,
  bookingId,
  onSuccess,
  onCancel,
}: {
  clientSecret: string
  amount:       number
  bookingId:    string
  onSuccess:    () => void
  onCancel:     () => void
}) {
  if (!clientSecret) {
    return (
      <div className="flex items-center justify-center py-8 gap-2 text-surface-muted text-sm">
        <Loader2 size={16} className="animate-spin text-gold" />
        Preparing payment...
      </div>
    )
  }

  return (
    <Elements
      stripe={stripePromise}
      options={{
        clientSecret,
        appearance: STRIPE_APPEARANCE,
      }}
    >
      <PaymentForm
        amount={amount}
        bookingId={bookingId}
        onSuccess={onSuccess}
        onCancel={onCancel}
      />
    </Elements>
  )
}

/**
 * WaitlistPaymentCapture — stores card details for waitlist auto-charge.
 * Card is not charged until waitlist slot opens (via Stripe SetupIntent).
 */
export function WaitlistPaymentCapture({
  setupIntentSecret,
  bookingId,
  price,
  onSuccess,
  onCancel,
}: {
  setupIntentSecret: string
  bookingId:         string
  price:             number
  onSuccess:         () => void
  onCancel:          () => void
}) {
  return (
    <div className="space-y-3">
      <div className="card p-4 border-amber-400/20 flex gap-3">
        <Lock size={14} className="text-amber-400 flex-shrink-0 mt-0.5" />
        <div className="text-xs">
          <p className="font-semibold text-white mb-0.5">Waitlist Auto-Charge</p>
          <p className="text-surface-muted">
            Your card will be saved but <span className="text-white">not charged</span> until
            a slot opens. When a cancellation occurs, you'll be charged {formatCurrency(price)} and
            your booking will be automatically confirmed.
          </p>
        </div>
      </div>
      <Elements
        stripe={stripePromise}
        options={{ clientSecret: setupIntentSecret, appearance: STRIPE_APPEARANCE }}
      >
        <WaitlistSetupForm price={price} onSuccess={onSuccess} onCancel={onCancel} />
      </Elements>
    </div>
  )
}

function WaitlistSetupForm({
  price,
  onSuccess,
  onCancel,
}: {
  price:     number
  onSuccess: () => void
  onCancel:  () => void
}) {
  const stripe   = useStripe()
  const elements = useElements()
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState<string | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!stripe || !elements) return
    setLoading(true)
    const { error } = await stripe.confirmSetup({
      elements,
      confirmParams: { return_url: window.location.href },
      redirect: 'if_required',
    })
    if (error) {
      setError(error.message ?? 'Failed to save card')
      setLoading(false)
    } else {
      onSuccess()
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="rounded-xl border border-surface-border p-4 bg-navy">
        <PaymentElement />
      </div>
      {error && <p className="text-red-400 text-sm">{error}</p>}
      <div className="flex gap-3">
        <button type="button" onClick={onCancel} className="btn-secondary flex-1 justify-center">Back</button>
        <button type="submit" disabled={!stripe || loading}
          className="btn-primary flex-1 justify-center disabled:opacity-60">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Lock size={14} />}
          Save Card · Join Waitlist
        </button>
      </div>
    </form>
  )
}
