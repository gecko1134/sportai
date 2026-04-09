"""
NXS SportAI — Waitlist AI Router
Priority scoring engine, auto-fill orchestration, no-show management.
Follows v12 patterns: core.database, relative router imports.
"""

import random
import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from core.database import get_db
from models.domain import (
    WaitlistQueue, WaitlistOffer, WaitlistEvent,
    NoShowRecord, WaitlistConfig,
    WaitlistType, WaitlistStatus, WaitlistMemberTier, WaitlistOfferMethod,
)

logger = logging.getLogger("nxs.waitlist")
router = APIRouter()


# ─────────────────────────────────────────────
# Pydantic Schemas
# ─────────────────────────────────────────────

class JoinQueueRequest(BaseModel):
    member_id:      str = Field(..., max_length=50)
    member_name:    str = Field(..., max_length=100)
    member_tier:    WaitlistMemberTier
    waitlist_type:  WaitlistType
    resource_id:    Optional[str] = None
    slot_label:     str = Field(..., max_length=200)
    requested_date: Optional[datetime] = None
    offer_method:   WaitlistOfferMethod = WaitlistOfferMethod.ALL
    notes:          Optional[str] = None


class OfferResponseRequest(BaseModel):
    offer_token: str
    accepted:    bool


class NoShowRequest(BaseModel):
    booking_ref:  str
    member_id:    str
    resource_id:  Optional[str] = None
    slot_label:   str
    scheduled_at: datetime
    waitlist_type: WaitlistType = WaitlistType.COURT


class TriggerAutoFillRequest(BaseModel):
    waitlist_type: WaitlistType
    resource_id:   Optional[str] = None
    slot_label:    str
    triggered_by:  str = "system"


class ScoreBreakdown(BaseModel):
    tier_weight:      float
    wait_time_bonus:  float
    fairness_penalty: float
    ai_random_factor: float


class WaitlistEntryOut(BaseModel):
    id:               str
    queue_ref:        str
    member_id:        str
    member_name:      str
    member_tier:      str
    waitlist_type:    str
    slot_label:       str
    priority_score:   float
    status:           str
    position:         Optional[int]
    joined_at:        datetime
    offered_at:       Optional[datetime]
    offer_expires_at: Optional[datetime]
    recent_wins:      int
    score_breakdown:  ScoreBreakdown

    class Config:
        from_attributes = True


class QueueSummaryOut(BaseModel):
    waitlist_type:     str
    total_waiting:     int
    total_offered:     int
    total_accepted:    int
    fill_rate_pct:     float
    avg_wait_minutes:  float
    queue:             List[WaitlistEntryOut]


# ─────────────────────────────────────────────
# Priority Engine
# ─────────────────────────────────────────────

TIER_WEIGHTS: dict[str, float] = {
    WaitlistMemberTier.CHARTER:  40.0,
    WaitlistMemberTier.VIP:      30.0,
    WaitlistMemberTier.ACTIVE:   20.0,
    WaitlistMemberTier.STANDARD: 10.0,
}

OFFER_WINDOWS = {
    WaitlistType.COURT:      15,     # 15 min
    WaitlistType.LEAGUE:     1440,   # 24 hr
    WaitlistType.TOURNAMENT: 720,    # 12 hr
    WaitlistType.MEMBERSHIP: 4320,   # 3 days
}


def compute_priority_score(
    member_tier: WaitlistMemberTier,
    joined_at:   datetime,
    recent_wins: int,
    config:      Optional[WaitlistConfig] = None,
) -> dict:
    tier_weight = TIER_WEIGHTS.get(member_tier, 10.0)
    hours_waited = (datetime.utcnow() - joined_at.replace(tzinfo=None)).total_seconds() / 3600
    bonus_per_hr = float(config.wait_time_bonus_per_hr) if config else 3.0
    penalty_per_win = float(config.fairness_penalty_per_win) if config else 8.0
    rand_max = float(config.ai_random_max) if config else 8.0

    wait_bonus       = min(25.0, hours_waited * bonus_per_hr)
    fairness_penalty = recent_wins * penalty_per_win
    ai_rand          = round(random.uniform(0, rand_max), 2)

    total = round(max(0.0, min(150.0, tier_weight + wait_bonus - fairness_penalty + ai_rand)), 2)
    return {
        "priority_score":   total,
        "tier_weight":      tier_weight,
        "wait_time_bonus":  round(wait_bonus, 2),
        "fairness_penalty": round(fairness_penalty, 2),
        "ai_random_factor": ai_rand,
    }


def generate_queue_ref(db: Session) -> str:
    count = db.query(func.count(WaitlistQueue.id)).scalar() or 0
    return f"W-{(count + 1):06d}"


def get_config(db: Session, wtype: WaitlistType) -> Optional[WaitlistConfig]:
    return db.query(WaitlistConfig).filter_by(waitlist_type=wtype.value).first()


def build_entry_out(entry: WaitlistQueue, position: int) -> WaitlistEntryOut:
    return WaitlistEntryOut(
        id=str(entry.id),
        queue_ref=entry.queue_ref,
        member_id=entry.member_id,
        member_name=entry.member_name,
        member_tier=entry.member_tier,
        waitlist_type=entry.waitlist_type,
        slot_label=entry.slot_label,
        priority_score=float(entry.priority_score or 0),
        status=entry.status,
        position=position,
        joined_at=entry.joined_at,
        offered_at=entry.offered_at,
        offer_expires_at=entry.offer_expires_at,
        recent_wins=entry.recent_wins or 0,
        score_breakdown=ScoreBreakdown(
            tier_weight=float(entry.tier_weight or 0),
            wait_time_bonus=float(entry.wait_time_bonus or 0),
            fairness_penalty=float(entry.fairness_penalty or 0),
            ai_random_factor=float(entry.ai_random_factor or 0),
        ),
    )


def log_event(db: Session, entry_id: str, event_type: str, detail: str, triggered_by: str):
    db.add(WaitlistEvent(
        queue_entry_id=entry_id,
        event_type=event_type,
        event_detail=detail,
        triggered_by=triggered_by,
    ))


# ─────────────────────────────────────────────
# Background: Notification Stub
# ─────────────────────────────────────────────

async def _send_offer_notification(member_name: str, member_id: str, slot_label: str, token: str, expires_at: datetime):
    logger.info(
        f"[OFFER] → {member_name} ({member_id}) | Slot: {slot_label} | "
        f"Token: {token[:12]}... | Expires: {expires_at.isoformat()}"
    )
    # Wire in: Twilio SMS, SendGrid, push notification


# ─────────────────────────────────────────────
# Auto-Fill Orchestrator
# ─────────────────────────────────────────────

async def orchestrate_auto_fill(
    db:            Session,
    waitlist_type: WaitlistType,
    slot_label:    str,
    resource_id:   Optional[str],
    triggered_by:  str,
    background:    BackgroundTasks,
):
    config = get_config(db, waitlist_type)
    offer_window = int(config.offer_window_minutes) if config else OFFER_WINDOWS.get(waitlist_type, 15)

    waiting = (
        db.query(WaitlistQueue)
        .filter(
            WaitlistQueue.waitlist_type == waitlist_type,
            WaitlistQueue.status == WaitlistStatus.WAITING,
        )
        .all()
    )
    if not waiting:
        return None

    # Recalculate live scores before selection
    for entry in waiting:
        scores = compute_priority_score(entry.member_tier, entry.joined_at, entry.recent_wins or 0, config)
        entry.priority_score   = scores["priority_score"]
        entry.tier_weight      = scores["tier_weight"]
        entry.wait_time_bonus  = scores["wait_time_bonus"]
        entry.fairness_penalty = scores["fairness_penalty"]
        entry.ai_random_factor = scores["ai_random_factor"]
    db.flush()
    waiting.sort(key=lambda e: float(e.priority_score or 0), reverse=True)

    # Expire stale offers
    now = datetime.utcnow()
    stale = db.query(WaitlistOffer).filter(
        WaitlistOffer.expires_at < now,
        WaitlistOffer.expired == False,
        WaitlistOffer.accepted == False,
    ).all()
    for s in stale:
        s.expired = True
        parent = db.query(WaitlistQueue).get(s.queue_entry_id)
        if parent and parent.status == WaitlistStatus.OFFERED:
            parent.status = WaitlistStatus.WAITING
            log_event(db, parent.id, "offer_expired", "Offer window elapsed — returned to queue", "system")

    top = waiting[0]
    expires_at = now + timedelta(minutes=offer_window)

    offer = WaitlistOffer(
        queue_entry_id=top.id,
        offer_token=secrets.token_urlsafe(40),
        slot_label=slot_label,
        resource_id=resource_id,
        offer_method=top.offer_method or "all",
        expires_at=expires_at,
    )
    db.add(offer)
    top.status          = WaitlistStatus.OFFERED
    top.offered_at      = now
    top.offer_expires_at = expires_at

    log_event(db, top.id, "offered", f"Auto-fill offer sent | triggered by {triggered_by}", triggered_by)
    db.commit()

    background.add_task(
        _send_offer_notification,
        top.member_name, top.member_id,
        slot_label, offer.offer_token, expires_at
    )
    logger.info(f"[AUTO-FILL] {top.member_name} → {slot_label}")
    return top


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@router.post("/join", response_model=WaitlistEntryOut)
async def join_waitlist(payload: JoinQueueRequest, db: Session = Depends(get_db)):
    existing = db.query(WaitlistQueue).filter(
        WaitlistQueue.member_id    == payload.member_id,
        WaitlistQueue.waitlist_type == payload.waitlist_type,
        WaitlistQueue.slot_label   == payload.slot_label,
        WaitlistQueue.status.in_([WaitlistStatus.WAITING, WaitlistStatus.OFFERED]),
    ).first()
    if existing:
        raise HTTPException(409, "Already in this queue for this slot")

    thirty_ago = datetime.utcnow() - timedelta(days=30)
    recent_wins = db.query(func.count(WaitlistQueue.id)).filter(
        WaitlistQueue.member_id  == payload.member_id,
        WaitlistQueue.status     == WaitlistStatus.ACCEPTED,
        WaitlistQueue.resolved_at >= thirty_ago,
    ).scalar() or 0

    config = get_config(db, payload.waitlist_type)
    scores = compute_priority_score(payload.member_tier, datetime.utcnow(), recent_wins, config)

    entry = WaitlistQueue(
        queue_ref=generate_queue_ref(db),
        member_id=payload.member_id,
        member_name=payload.member_name,
        member_tier=payload.member_tier,
        waitlist_type=payload.waitlist_type,
        resource_id=payload.resource_id,
        slot_label=payload.slot_label,
        requested_date=payload.requested_date,
        offer_method=payload.offer_method,
        notes=payload.notes,
        recent_wins=recent_wins,
        priority_score=scores["priority_score"],
        tier_weight=scores["tier_weight"],
        wait_time_bonus=scores["wait_time_bonus"],
        fairness_penalty=scores["fairness_penalty"],
        ai_random_factor=scores["ai_random_factor"],
    )
    db.add(entry)
    db.flush()
    log_event(db, entry.id, "joined", f"Joined {payload.waitlist_type} queue | score={scores['priority_score']}", payload.member_id)
    db.commit()

    position = db.query(func.count(WaitlistQueue.id)).filter(
        WaitlistQueue.waitlist_type == payload.waitlist_type,
        WaitlistQueue.slot_label    == payload.slot_label,
        WaitlistQueue.status        == WaitlistStatus.WAITING,
        WaitlistQueue.priority_score > entry.priority_score,
    ).scalar() + 1

    return build_entry_out(entry, position)


@router.post("/trigger-auto-fill")
async def trigger_auto_fill(
    payload: TriggerAutoFillRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    top = await orchestrate_auto_fill(
        db, payload.waitlist_type, payload.slot_label,
        payload.resource_id, payload.triggered_by, background
    )
    if not top:
        return {"status": "no_queue", "message": "No one on the waitlist for this slot"}
    return {
        "status": "offered",
        "offered_to": top.member_name,
        "member_id": top.member_id,
        "priority_score": float(top.priority_score or 0),
        "offer_expires_at": top.offer_expires_at.isoformat(),
    }


@router.post("/respond-offer")
async def respond_to_offer(
    payload: OfferResponseRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    offer = db.query(WaitlistOffer).filter_by(offer_token=payload.offer_token).first()
    if not offer:
        raise HTTPException(404, "Offer not found")
    if offer.expired or offer.accepted or offer.declined_at:
        raise HTTPException(409, "Offer already resolved")
    if offer.expires_at.replace(tzinfo=None) < datetime.utcnow():
        offer.expired = True
        offer.queue_entry.status = WaitlistStatus.EXPIRED
        log_event(db, offer.queue_entry_id, "offer_expired", "Responded after window closed", "system")
        db.commit()
        raise HTTPException(410, "Offer window has elapsed")

    entry = offer.queue_entry
    now   = datetime.utcnow()

    if payload.accepted:
        offer.accepted    = True
        offer.accepted_at = now
        offer.booking_id  = f"BKG-{secrets.token_hex(4).upper()}"
        entry.status      = WaitlistStatus.ACCEPTED
        entry.resolved_at = now
        entry.recent_wins = (entry.recent_wins or 0) + 1
        log_event(db, entry.id, "accepted", f"Accepted | booking={offer.booking_id}", entry.member_id)
        db.commit()
        return {"status": "accepted", "booking_ref": offer.booking_id, "slot": entry.slot_label}
    else:
        offer.declined_at = now
        entry.status      = WaitlistStatus.DECLINED
        entry.resolved_at = now
        log_event(db, entry.id, "declined", "Member declined offer", entry.member_id)
        db.commit()
        await orchestrate_auto_fill(db, entry.waitlist_type, entry.slot_label, entry.resource_id, "cascade", background)
        return {"status": "declined", "message": "Offer declined — passing to next in queue"}


@router.post("/no-show")
async def record_no_show(
    payload: NoShowRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    record = NoShowRecord(
        member_id=payload.member_id,
        booking_ref=payload.booking_ref,
        resource_id=payload.resource_id,
        slot_label=payload.slot_label,
        scheduled_at=payload.scheduled_at,
        auto_released=True,
        penalty_applied=True,
        penalty_points=5,
    )
    db.add(record)
    db.commit()
    top = await orchestrate_auto_fill(
        db, payload.waitlist_type, payload.slot_label,
        payload.resource_id, "no_show_release", background
    )
    return {
        "status": "slot_released",
        "penalty_applied": True,
        "next_offered_to": top.member_name if top else None,
    }


@router.get("/queue/{waitlist_type}", response_model=QueueSummaryOut)
async def get_queue(
    waitlist_type: WaitlistType,
    slot_label: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(WaitlistQueue).filter(WaitlistQueue.waitlist_type == waitlist_type)
    if slot_label:
        q = q.filter(WaitlistQueue.slot_label == slot_label)
    all_entries = q.all()

    waiting  = sorted([e for e in all_entries if e.status == WaitlistStatus.WAITING],  key=lambda x: float(x.priority_score or 0), reverse=True)
    offered  = [e for e in all_entries if e.status == WaitlistStatus.OFFERED]
    accepted = [e for e in all_entries if e.status == WaitlistStatus.ACCEPTED]
    expired  = [e for e in all_entries if e.status in [WaitlistStatus.EXPIRED, WaitlistStatus.DECLINED]]

    fill_rate = len(accepted) / max(1, len(accepted) + len(expired)) * 100

    wait_times = [
        (e.resolved_at.replace(tzinfo=None) - e.joined_at.replace(tzinfo=None)).total_seconds() / 60
        for e in accepted if e.resolved_at and e.joined_at
    ]
    avg_wait = sum(wait_times) / max(1, len(wait_times))

    return QueueSummaryOut(
        waitlist_type=waitlist_type,
        total_waiting=len(waiting),
        total_offered=len(offered),
        total_accepted=len(accepted),
        fill_rate_pct=round(fill_rate, 1),
        avg_wait_minutes=round(avg_wait, 1),
        queue=[build_entry_out(e, i + 1) for i, e in enumerate(waiting)],
    )


@router.get("/member/{member_id}")
async def get_member_queues(member_id: str, db: Session = Depends(get_db)):
    entries = db.query(WaitlistQueue).filter(
        WaitlistQueue.member_id == member_id,
        WaitlistQueue.status.in_([WaitlistStatus.WAITING, WaitlistStatus.OFFERED]),
    ).order_by(desc(WaitlistQueue.joined_at)).all()

    result = []
    for entry in entries:
        pos = db.query(func.count(WaitlistQueue.id)).filter(
            WaitlistQueue.waitlist_type  == entry.waitlist_type,
            WaitlistQueue.slot_label     == entry.slot_label,
            WaitlistQueue.status         == WaitlistStatus.WAITING,
            WaitlistQueue.priority_score > entry.priority_score,
        ).scalar() + 1
        result.append(build_entry_out(entry, pos))

    return {"member_id": member_id, "active_queues": len(result), "entries": result}


@router.delete("/leave/{queue_ref}")
async def leave_waitlist(queue_ref: str, db: Session = Depends(get_db)):
    entry = db.query(WaitlistQueue).filter_by(queue_ref=queue_ref).first()
    if not entry:
        raise HTTPException(404, "Queue entry not found")
    if entry.status not in [WaitlistStatus.WAITING, WaitlistStatus.OFFERED]:
        raise HTTPException(409, "Entry already resolved")
    entry.status      = WaitlistStatus.CANCELLED
    entry.resolved_at = datetime.utcnow()
    log_event(db, entry.id, "cancelled", "Member left queue voluntarily", entry.member_id)
    db.commit()
    return {"status": "removed", "queue_ref": queue_ref}


@router.get("/analytics/fill-rate")
async def fill_rate_analytics(db: Session = Depends(get_db)):
    result = {}
    for wtype in WaitlistType:
        accepted = db.query(func.count(WaitlistQueue.id)).filter(
            WaitlistQueue.waitlist_type == wtype,
            WaitlistQueue.status        == WaitlistStatus.ACCEPTED,
        ).scalar() or 0
        total = db.query(func.count(WaitlistQueue.id)).filter(
            WaitlistQueue.waitlist_type == wtype,
            WaitlistQueue.status.in_([WaitlistStatus.ACCEPTED, WaitlistStatus.EXPIRED, WaitlistStatus.DECLINED]),
        ).scalar() or 0
        result[wtype] = {
            "accepted":       accepted,
            "total_resolved": total,
            "fill_rate_pct":  round(accepted / max(1, total) * 100, 1),
        }
    return result


@router.post("/seed-config", include_in_schema=False)
async def seed_config(db: Session = Depends(get_db)):
    defaults = [
        {"waitlist_type": "court",      "offer_window_minutes": 15,   "checkin_window_minutes": 15},
        {"waitlist_type": "league",     "offer_window_minutes": 1440, "checkin_window_minutes": 60},
        {"waitlist_type": "tournament", "offer_window_minutes": 720,  "checkin_window_minutes": 30},
        {"waitlist_type": "membership", "offer_window_minutes": 4320, "checkin_window_minutes": 0},
    ]
    created = []
    for d in defaults:
        if not db.query(WaitlistConfig).filter_by(waitlist_type=d["waitlist_type"]).first():
            db.add(WaitlistConfig(**d))
            created.append(d["waitlist_type"])
    db.commit()
    return {"seeded": created, "total": len(created)}
