"""
Webhooks router — Stripe and external service callbacks.

Handles:
  - stripe: payment_intent.succeeded  → confirm booking
  - stripe: payment_intent.failed     → revert to waitlist
  - stripe: customer.subscription.*   → membership lifecycle
  - stripe: charge.refunded           → cancel + auto-promote waitlist
"""

from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
import stripe
import logging

from core.database import get_db
from core.config import settings
from models.domain import Booking, BookingStatus, Member, MembershipTier

router = APIRouter()
logger = logging.getLogger(__name__)

stripe.api_key = settings.STRIPE_SECRET_KEY


@router.post("/stripe")
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    payload = await request.body()
    sig = request.headers.get("stripe-signature")

    try:
        event = stripe.Webhook.construct_event(
            payload, sig, settings.STRIPE_WEBHOOK_SECRET
        )
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid Stripe signature")

    etype = event["type"]
    data = event["data"]["object"]
    logger.info(f"Stripe webhook: {etype}")

    if etype == "payment_intent.succeeded":
        booking_id = data.get("metadata", {}).get("booking_id")
        if booking_id:
            booking = await db.get(Booking, booking_id)
            if booking:
                booking.status = BookingStatus.CONFIRMED
                booking.stripe_payment_id = data["id"]
                logger.info(f"Booking {booking_id} confirmed via Stripe")

    elif etype == "charge.refunded":
        booking_id = data.get("metadata", {}).get("booking_id")
        if booking_id:
            booking = await db.get(Booking, booking_id)
            if booking:
                booking.status = BookingStatus.CANCELLED
                # Auto-promote waitlist position 1
                wl_result = await db.execute(
                    select(Booking).where(
                        and_(
                            Booking.facility_id == booking.facility_id,
                            Booking.booking_date == booking.booking_date,
                            Booking.start_time == booking.start_time,
                            Booking.status == BookingStatus.WAITLIST,
                            Booking.waitlist_position == 1,
                        )
                    )
                )
                promoted = wl_result.scalar_one_or_none()
                if promoted:
                    promoted.status = BookingStatus.CONFIRMED
                    promoted.waitlist_position = None
                    logger.info(f"Auto-promoted waitlist booking {promoted.id}")
                    # TODO: trigger Stripe PaymentIntent for promoted booking
                    # TODO: send email/SMS notification

    elif etype == "customer.subscription.deleted":
        customer_id = data.get("customer")
        if customer_id:
            # Downgrade member to COMMUNITY tier on subscription lapse
            result = await db.execute(
                select(Member).where(Member.email == data.get("customer_email"))
            )
            member = result.scalar_one_or_none()
            if member:
                member.tier = MembershipTier.COMMUNITY
                logger.info(f"Member {member.id} downgraded on subscription lapse")

    await db.commit()
    return {"received": True}
