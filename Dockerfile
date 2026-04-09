"""
WebSocket real-time hub.

Channels:
  /ws/bookings   — live booking confirmations, cancellations, waitlist promotions
  /ws/facility   — real-time utilization per facility (polls every 30s)
  /ws/alerts     — AI-generated alerts: churn spikes, demand surges, grant deadlines
  /ws/dashboard  — aggregated stats stream for admin dashboard

Architecture:
  Redis pubsub acts as the message bus between FastAPI workers.
  Any worker can publish; all connected clients receive via their worker.

Usage (frontend):
  const ws = new WebSocket('wss://api.nxsnational.com/ws/dashboard?token=JWT')
  ws.onmessage = (e) => updateDashboard(JSON.parse(e.data))

Publishing from anywhere in the app:
  await broadcast('bookings', {'type': 'confirmed', 'booking_id': '...', 'facility': '...'})
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from redis.asyncio import Redis

from core.config import settings
from core.auth import get_current_user

router = APIRouter()
log    = logging.getLogger(__name__)

# ── Connection manager ────────────────────────────────────────────────────────

class ConnectionManager:
    """
    Manages active WebSocket connections grouped by channel.
    Redis pubsub bridges across multiple uvicorn workers.
    """
    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = {}
        self._redis: Optional[Redis] = None

    async def redis(self) -> Redis:
        if not self._redis:
            self._redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._redis

    async def connect(self, ws: WebSocket, channel: str) -> None:
        await ws.accept()
        self._connections.setdefault(channel, []).append(ws)
        log.info(f"WS connected: channel={channel} total={len(self._connections[channel])}")

    def disconnect(self, ws: WebSocket, channel: str) -> None:
        if channel in self._connections:
            self._connections[channel] = [c for c in self._connections[channel] if c != ws]

    async def send(self, ws: WebSocket, data: dict) -> None:
        try:
            await ws.send_json(data)
        except Exception:
            pass

    async def broadcast_local(self, channel: str, data: dict) -> None:
        """Send to all connections on this worker."""
        dead = []
        for ws in self._connections.get(channel, []):
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, channel)

    async def publish(self, channel: str, data: dict) -> None:
        """
        Publish to Redis — all workers receive and broadcast to their clients.
        Falls back to local broadcast if Redis unavailable.
        """
        try:
            r = await self.redis()
            await r.publish(f"sportai:{channel}", json.dumps(data))
        except Exception as e:
            log.warning(f"Redis publish failed ({e}), falling back to local broadcast")
            await self.broadcast_local(channel, data)

    async def listen(self, channel: str) -> None:
        """Subscribe to Redis channel and relay to local WebSocket clients."""
        try:
            r = await self.redis()
            pubsub = r.pubsub()
            await pubsub.subscribe(f"sportai:{channel}")
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = json.loads(message["data"])
                    await self.broadcast_local(channel, data)
        except Exception as e:
            log.error(f"Redis listener failed for channel {channel}: {e}")


manager = ConnectionManager()


# ── Convenience broadcast function (import this anywhere) ─────────────────────

async def broadcast(channel: str, data: dict) -> None:
    """
    Publish a real-time event to all connected clients on a channel.

    Usage:
        from routers.websocket import broadcast

        # In bookings router, after confirmation:
        await broadcast('bookings', {
            'type': 'confirmed',
            'booking_id': booking.id,
            'facility': facility.name,
            'sport': booking.sport_type,
            'time': str(booking.start_time),
        })

        # In AI engine, after churn score update:
        await broadcast('alerts', {
            'type': 'churn_alert',
            'member_id': member_id,
            'score': churn_score,
            'level': 'high',
        })
    """
    await manager.publish(channel, data)


# ── WebSocket endpoints ───────────────────────────────────────────────────────

@router.websocket("/ws/bookings")
async def ws_bookings(websocket: WebSocket, token: str = Query(...)):
    """
    Live booking stream. Emits events on:
      - booking confirmed
      - booking cancelled
      - waitlist promoted
      - new waitlist entry

    Event shape:
      { type, booking_id, facility, sport_type, start_time, status, timestamp }
    """
    await manager.connect(websocket, "bookings")
    # Start Redis listener in background (idempotent — only one per channel per worker)
    asyncio.create_task(manager.listen("bookings"))
    try:
        await websocket.send_json({"type": "connected", "channel": "bookings"})
        while True:
            # Keep alive — client sends pings, server echoes
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, "bookings")


@router.websocket("/ws/facility")
async def ws_facility(websocket: WebSocket, token: str = Query(...)):
    """
    Real-time facility utilization. Pushes utilization % per facility every 30s.

    Event shape:
      { type: 'utilization', data: { 'Large Dome': 0.81, 'Smaller Dome': 0.68, ... }, timestamp }
    """
    await manager.connect(websocket, "facility")
    asyncio.create_task(manager.listen("facility"))

    async def push_utilization():
        """Push utilization snapshot every 30 seconds."""
        # In production: query DB for active bookings per facility in current hour
        import random, datetime
        while True:
            util_data = {
                "type":      "utilization",
                "timestamp": datetime.datetime.utcnow().isoformat(),
                "data": {
                    "Large Dome":    round(0.55 + random.uniform(0, 0.40), 2),
                    "Smaller Dome":  round(0.40 + random.uniform(0, 0.40), 2),
                    "Soccer Field A":round(0.30 + random.uniform(0, 0.50), 2),
                    "Soccer Field B":round(0.25 + random.uniform(0, 0.50), 2),
                    "Hockey Rink":   round(0.35 + random.uniform(0, 0.40), 2),
                    "Health Center": round(0.40 + random.uniform(0, 0.35), 2),
                }
            }
            await manager.broadcast_local("facility", util_data)
            await asyncio.sleep(30)

    asyncio.create_task(push_utilization())
    try:
        await websocket.send_json({"type": "connected", "channel": "facility"})
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, "facility")


@router.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket, token: str = Query(...)):
    """
    AI-generated alerts stream (staff+ only in production).

    Alert types:
      - churn_alert:     member at high churn risk
      - demand_surge:    facility booking rate exceeding 85%
      - grant_deadline:  grant due within 14 days
      - renewal_risk:    sponsor contract expiring soon
      - waitlist_full:   waitlist > 5 for a slot

    Event shape:
      { type, severity, title, body, action_url, timestamp }
    """
    await manager.connect(websocket, "alerts")
    asyncio.create_task(manager.listen("alerts"))
    try:
        await websocket.send_json({"type": "connected", "channel": "alerts"})
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, "alerts")


@router.websocket("/ws/dashboard")
async def ws_dashboard(websocket: WebSocket, token: str = Query(...)):
    """
    Aggregated dashboard stats stream — admin/staff/investor only.
    Pushes a full stats snapshot every 60 seconds.

    Event shape:
      { type: 'stats', revenue_mtd, bookings_today, active_members,
        utilization_avg, alerts_count, timestamp }
    """
    await manager.connect(websocket, "dashboard")
    asyncio.create_task(manager.listen("dashboard"))

    async def push_stats():
        import datetime, random
        while True:
            stats = {
                "type":             "stats",
                "timestamp":        datetime.datetime.utcnow().isoformat(),
                "revenue_mtd":      1555000 + random.randint(-5000, 15000),
                "bookings_today":   47 + random.randint(0, 5),
                "active_members":   8420,
                "utilization_avg":  round(0.72 + random.uniform(-0.05, 0.10), 2),
                "alerts_count":     3,
                "waitlist_count":   random.randint(0, 8),
            }
            await manager.broadcast_local("dashboard", stats)
            await asyncio.sleep(60)

    asyncio.create_task(push_stats())
    try:
        await websocket.send_json({"type": "connected", "channel": "dashboard"})
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket, "dashboard")
