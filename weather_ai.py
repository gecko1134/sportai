"""
Weather AI — NXS National Complex, Proctor MN

Real-time and 7-day weather intelligence from Open-Meteo (free, no key required).
Claude analyzes conditions to drive facility-specific decisions:
  - Outdoor field status (playable / caution / closed)
  - Indoor demand surge predictions
  - Tournament/event scheduling alerts
  - Dynamic pricing recommendations
  - Tourism economic impact adjustment
  - Grant reporting weather context (Iron Range / DEED)

Data source: Open-Meteo API — https://open-meteo.com
NXS coordinates: 46.7444°N, 92.2302°W (Proctor, MN)

Endpoints:
  GET /api/weather/current     → current conditions + field status
  GET /api/weather/forecast    → 7-day daily forecast
  GET /api/weather/hourly      → 48-hour hourly breakdown
  GET /api/weather/ai-brief    → Claude facility intelligence brief
  GET /api/weather/alerts      → active weather alerts for events/tournaments
  GET /api/weather/demand      → indoor demand surge forecast
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from pydantic import BaseModel
from datetime import date, datetime, timedelta
from typing import Optional
import anthropic
import httpx
import json
import asyncio

from core.database import get_db
from core.auth import require_role, get_current_user
from core.config import settings
from models.user import User, UserRole
from models.domain import Event, Tournament, TournamentStatus

router = APIRouter()
claude_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

# ── NXS Location ──────────────────────────────────────────────────────────────
NXS_LAT   = 46.7444
NXS_LON   = -92.2302
NXS_TZ    = "America/Chicago"
NXS_ELEV  = 1252  # FFE of large dome, ft above sea level

OPEN_METEO_BASE = "https://api.open-meteo.com/v1/forecast"

# ── WMO Weather Codes ─────────────────────────────────────────────────────────
WMO_CODES = {
    0:  ("Clear Sky",              "☀️",  "clear"),
    1:  ("Mainly Clear",           "🌤️",  "clear"),
    2:  ("Partly Cloudy",          "⛅",  "cloudy"),
    3:  ("Overcast",               "☁️",  "cloudy"),
    45: ("Fog",                    "🌫️",  "fog"),
    48: ("Icy Fog",                "🌫️",  "fog"),
    51: ("Light Drizzle",          "🌦️",  "rain"),
    53: ("Moderate Drizzle",       "🌦️",  "rain"),
    55: ("Dense Drizzle",          "🌧️",  "rain"),
    61: ("Light Rain",             "🌧️",  "rain"),
    63: ("Moderate Rain",          "🌧️",  "rain"),
    65: ("Heavy Rain",             "🌧️",  "rain"),
    71: ("Light Snow",             "🌨️",  "snow"),
    73: ("Moderate Snow",          "❄️",  "snow"),
    75: ("Heavy Snow",             "❄️",  "snow"),
    77: ("Snow Grains",            "🌨️",  "snow"),
    80: ("Light Showers",          "🌦️",  "rain"),
    81: ("Moderate Showers",       "🌧️",  "rain"),
    82: ("Violent Showers",        "⛈️",  "storm"),
    85: ("Light Snow Showers",     "🌨️",  "snow"),
    86: ("Heavy Snow Showers",     "❄️",  "snow"),
    95: ("Thunderstorm",           "⛈️",  "storm"),
    96: ("Thunderstorm + Hail",    "⛈️",  "storm"),
    99: ("Thunderstorm + Heavy Hail","⛈️", "storm"),
}

def _wmo(code: int) -> tuple[str, str, str]:
    return WMO_CODES.get(code, ("Unknown", "🌡️", "unknown"))

# ── Field condition logic ─────────────────────────────────────────────────────
def _field_status(condition: str, temp_f: float, wind_mph: float, precip_in: float) -> dict:
    """
    Determine outdoor field playability.
    Covers: outdoor soccer fields (195'×330'), campground, parking lot conditions.
    """
    if condition == "storm" or wind_mph > 40:
        return {"status": "closed", "color": "red",    "label": "Closed",  "reason": "Severe weather / dangerous conditions"}
    if temp_f < 20:
        return {"status": "closed", "color": "red",    "label": "Closed",  "reason": "Extreme cold (below 20°F)"}
    if condition == "snow" and precip_in > 0.5:
        return {"status": "closed", "color": "red",    "label": "Closed",  "reason": "Active snowfall — fields unplayable"}
    if condition in ("rain", "snow") or precip_in > 0.25:
        return {"status": "caution","color": "yellow", "label": "Caution", "reason": "Wet/slick conditions — monitor closely"}
    if temp_f < 32:
        return {"status": "caution","color": "yellow", "label": "Caution", "reason": "Below freezing — frost possible"}
    if wind_mph > 25:
        return {"status": "caution","color": "yellow", "label": "Caution", "reason": "High winds — outdoor activities affected"}
    return {"status": "open",   "color": "green",  "label": "Open",    "reason": "Good conditions"}

def _indoor_surge(condition: str, temp_f: float, precip_in: float) -> dict:
    """Estimate indoor booking demand surge based on outdoor conditions."""
    if condition == "storm":
        return {"multiplier": 1.45, "level": "high",   "label": "High Surge"}
    if condition in ("rain", "snow") or precip_in > 0.1:
        return {"multiplier": 1.28, "level": "medium", "label": "Moderate Surge"}
    if temp_f < 20 or temp_f > 95:
        return {"multiplier": 1.20, "level": "medium", "label": "Moderate Surge"}
    if condition == "fog":
        return {"multiplier": 1.08, "level": "low",    "label": "Slight Uptick"}
    return {"multiplier": 1.00, "level": "none",   "label": "Normal"}

# ── Schemas ───────────────────────────────────────────────────────────────────

class CurrentConditions(BaseModel):
    timestamp:         datetime
    temp_f:            float
    feels_like_f:      float
    condition:         str        # e.g. "Light Rain"
    condition_type:    str        # rain / snow / clear / storm / cloudy / fog
    emoji:             str
    wind_mph:          float
    wind_direction:    str
    humidity_pct:      Optional[float]
    precip_today_in:   float
    visibility_ok:     bool
    outdoor_status:    dict       # field_status object
    indoor_surge:      dict       # surge estimate

class DailyForecast(BaseModel):
    date:              str
    day_of_week:       str
    temp_high_f:       float
    temp_low_f:        float
    precip_in:         float
    condition:         str
    condition_type:    str
    emoji:             str
    outdoor_status:    dict
    indoor_surge:      dict
    event_risk:        str        # low / medium / high

class HourlySlot(BaseModel):
    hour:              str        # "2026-06-01T14:00"
    temp_f:            float
    precip_in:         float
    wind_mph:          float
    condition:         str
    condition_type:    str
    emoji:             str
    outdoor_playable:  bool

class WeatherBrief(BaseModel):
    generated_at:      datetime
    summary:           str
    outdoor_advisory:  str
    indoor_demand:     str
    event_alerts:      list[str]
    pricing_signal:    str
    tourism_note:      str
    7_day_outlook:     str

class EventWeatherAlert(BaseModel):
    event_id:          str
    event_name:        str
    event_date:        str
    event_type:        str        # tournament / event
    risk_level:        str        # low / medium / high / critical
    forecast_summary:  str
    recommended_action: str

class DemandForecast(BaseModel):
    date:              str
    day_of_week:       str
    indoor_surge_pct:  float      # % above baseline
    surge_level:       str
    prime_time_pressure: str      # expected booking pressure 5–9pm
    recommended_pricing_adj: float  # multiplier

# ── Weather fetch ─────────────────────────────────────────────────────────────

async def _fetch_open_meteo() -> dict:
    """Fetch 7-day forecast from Open-Meteo. Returns raw API response."""
    params = {
        "latitude":           NXS_LAT,
        "longitude":          NXS_LON,
        "timezone":           NXS_TZ,
        "temperature_unit":   "fahrenheit",
        "wind_speed_unit":    "mph",
        "precipitation_unit": "inch",
        "forecast_days":      7,
        "current":            "temperature_2m,apparent_temperature,precipitation,weathercode,windspeed_10m,winddirection_10m",
        "hourly":             "temperature_2m,precipitation,windspeed_10m,weathercode",
        "daily":              "weathercode,temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(OPEN_METEO_BASE, params=params)
        resp.raise_for_status()
        return resp.json()

def _wind_direction(degrees: float) -> str:
    dirs = ["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"]
    idx = round(degrees / 22.5) % 16
    return dirs[idx]

async def _claude_brief(conditions_summary: str, forecast_summary: str, upcoming_events: list[str]) -> dict:
    """Call Claude for a facility-specific weather intelligence brief."""
    system = (
        "You are the NXS National Complex Weather Intelligence AI in Proctor, MN. "
        "The campus has: Large Dome (171,700 sqft indoor turf), Smaller Dome (36,100 sqft hardcourt), "
        "Health Center (15,700 sqft), 2 outdoor soccer fields (195'×330'), tent/RV campground, "
        "nature trails connecting to Superior Hiking Trail and Willard Munger State Trail. "
        "Provide facility-specific actionable intelligence. "
        "Return ONLY valid JSON with these exact keys: "
        "summary (1 sentence), outdoor_advisory (1-2 sentences specific to soccer fields/campground/trails), "
        "indoor_demand (1 sentence about dome booking pressure), "
        "event_alerts (list of 0-3 short alert strings), "
        "pricing_signal (1 sentence — recommend dynamic pricing adjustment if warranted), "
        "tourism_note (1 sentence about visitor/overnight stay impact), "
        "seven_day_outlook (1-2 sentences). "
        "No preamble. No markdown."
    )
    prompt = (
        f"Current conditions: {conditions_summary}\n\n"
        f"7-day forecast: {forecast_summary}\n\n"
        f"Upcoming events/tournaments at NXS this week: {json.dumps(upcoming_events)}"
    )
    msg = claude_client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=800,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())

# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/current", response_model=CurrentConditions)
async def current_conditions(
    current_user: User = Depends(get_current_user),
):
    """Live current conditions at NXS campus (Proctor, MN)."""
    try:
        data = await _fetch_open_meteo()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather API unavailable: {e}")

    c = data["current"]
    temp      = c["temperature_2m"]
    feels     = c["apparent_temperature"]
    precip    = c["precipitation"]
    code      = c["weathercode"]
    wind      = c["windspeed_10m"]
    wind_dir  = c["winddirection_10m"]
    ts        = datetime.fromisoformat(c["time"])

    label, emoji, ctype = _wmo(code)
    field = _field_status(ctype, temp, wind, precip)
    surge = _indoor_surge(ctype, temp, precip)

    return CurrentConditions(
        timestamp=ts,
        temp_f=round(temp, 1),
        feels_like_f=round(feels, 1),
        condition=label,
        condition_type=ctype,
        emoji=emoji,
        wind_mph=round(wind, 1),
        wind_direction=_wind_direction(wind_dir),
        humidity_pct=None,  # not in free tier current
        precip_today_in=round(precip, 2),
        visibility_ok=(ctype not in ("fog", "storm")),
        outdoor_status=field,
        indoor_surge=surge,
    )


@router.get("/forecast", response_model=list[DailyForecast])
async def daily_forecast(
    current_user: User = Depends(get_current_user),
):
    """7-day daily forecast with field status and indoor surge estimates."""
    try:
        data = await _fetch_open_meteo()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather API unavailable: {e}")

    daily  = data["daily"]
    result = []

    for i, (d, code, hi, lo, precip, wind) in enumerate(zip(
        daily["time"],
        daily["weathercode"],
        daily["temperature_2m_max"],
        daily["temperature_2m_min"],
        daily["precipitation_sum"],
        daily["windspeed_10m_max"],
    )):
        label, emoji, ctype = _wmo(code)
        avg_temp  = (hi + lo) / 2
        field     = _field_status(ctype, avg_temp, wind, precip)
        surge     = _indoor_surge(ctype, avg_temp, precip)
        day_dt    = datetime.strptime(d, "%Y-%m-%d")

        # Event risk score
        if field["status"] == "closed" or ctype == "storm":
            event_risk = "critical"
        elif field["status"] == "caution" or precip > 0.3:
            event_risk = "high"
        elif precip > 0.1 or ctype in ("rain", "snow"):
            event_risk = "medium"
        else:
            event_risk = "low"

        result.append(DailyForecast(
            date=d,
            day_of_week=day_dt.strftime("%A"),
            temp_high_f=round(hi, 1),
            temp_low_f=round(lo, 1),
            precip_in=round(precip, 2),
            condition=label,
            condition_type=ctype,
            emoji=emoji,
            outdoor_status=field,
            indoor_surge=surge,
            event_risk=event_risk,
        ))

    return result


@router.get("/hourly", response_model=list[HourlySlot])
async def hourly_forecast(
    hours: int = Query(48, ge=12, le=168),
    current_user: User = Depends(get_current_user),
):
    """Hourly weather for the next N hours (default 48). Used for same-day scheduling."""
    try:
        data = await _fetch_open_meteo()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather API unavailable: {e}")

    hourly = data["hourly"]
    now    = datetime.now()
    result = []

    for t, temp, precip, wind, code in zip(
        hourly["time"],
        hourly["temperature_2m"],
        hourly["precipitation"],
        hourly["windspeed_10m"],
        hourly["weathercode"],
    ):
        slot_dt = datetime.fromisoformat(t)
        if slot_dt < now:
            continue
        if len(result) >= hours:
            break

        label, emoji, ctype = _wmo(code)
        field = _field_status(ctype, temp, wind, precip)

        result.append(HourlySlot(
            hour=t,
            temp_f=round(temp, 1),
            precip_in=round(precip, 3),
            wind_mph=round(wind, 1),
            condition=label,
            condition_type=ctype,
            emoji=emoji,
            outdoor_playable=(field["status"] == "open"),
        ))

    return result


@router.get("/ai-brief")
async def ai_weather_brief(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Claude AI facility intelligence brief.
    Synthesizes weather + upcoming events into actionable operator guidance.
    """
    # Fetch weather
    try:
        data = await _fetch_open_meteo()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather API unavailable: {e}")

    c     = data["current"]
    daily = data["daily"]

    curr_label, _, curr_type = _wmo(c["weathercode"])
    conditions_summary = (
        f"{curr_label}, {round(c['temperature_2m'], 0)}°F (feels {round(c['apparent_temperature'], 0)}°F), "
        f"wind {round(c['windspeed_10m'], 0)} mph, precip {round(c['precipitation'], 2)} in"
    )

    forecast_lines = []
    for d, code, hi, lo, precip in zip(
        daily["time"], daily["weathercode"],
        daily["temperature_2m_max"], daily["temperature_2m_min"],
        daily["precipitation_sum"],
    ):
        label, _, _ = _wmo(code)
        forecast_lines.append(f"{d}: {label}, H:{round(hi)}°F L:{round(lo)}°F, precip:{round(precip,2)}in")
    forecast_summary = "\n".join(forecast_lines)

    # Pull upcoming events / tournaments
    week_out = date.today() + timedelta(days=7)
    events_result = await db.execute(
        select(Event).where(
            and_(Event.start_date >= date.today(), Event.start_date <= week_out)
        )
    )
    tournaments_result = await db.execute(
        select(Tournament).where(
            and_(Tournament.start_date >= date.today(), Tournament.start_date <= week_out,
                 Tournament.status != TournamentStatus.CANCELLED)
        )
    )
    upcoming = (
        [f"{e.name} ({e.sport}) on {e.start_date}" for e in events_result.scalars().all()] +
        [f"{t.name} tournament ({t.sport}) {t.start_date}–{t.end_date}" for t in tournaments_result.scalars().all()]
    )

    try:
        brief_data = await _claude_brief(conditions_summary, forecast_summary, upcoming)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI brief error: {e}")

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "location":     "NXS National Complex, Proctor MN 55810",
        "coordinates":  {"lat": NXS_LAT, "lon": NXS_LON},
        "current":      conditions_summary,
        **brief_data,
    }


@router.get("/alerts", response_model=list[EventWeatherAlert])
async def event_weather_alerts(
    current_user: User = Depends(require_role(UserRole.STAFF)),
    db: AsyncSession = Depends(get_db),
):
    """
    Weather alerts for all upcoming events and tournaments.
    Cross-references 7-day forecast against the event calendar.
    """
    try:
        data = await _fetch_open_meteo()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather API unavailable: {e}")

    daily_map = {
        d: {"code": code, "hi": hi, "lo": lo, "precip": precip, "wind": wind}
        for d, code, hi, lo, precip, wind in zip(
            data["daily"]["time"],
            data["daily"]["weathercode"],
            data["daily"]["temperature_2m_max"],
            data["daily"]["temperature_2m_min"],
            data["daily"]["precipitation_sum"],
            data["daily"]["windspeed_10m_max"],
        )
    }

    week_out = date.today() + timedelta(days=7)

    events_result = await db.execute(
        select(Event).where(
            and_(Event.start_date >= date.today(), Event.start_date <= week_out)
        )
    )
    tournaments_result = await db.execute(
        select(Tournament).where(
            and_(Tournament.start_date >= date.today(), Tournament.start_date <= week_out,
                 Tournament.status != TournamentStatus.CANCELLED)
        )
    )

    alerts = []

    def _make_alert(entity_id, name, event_date, event_type):
        date_str = str(event_date)
        wx = daily_map.get(date_str)
        if not wx:
            return None
        label, emoji, ctype = _wmo(wx["code"])
        avg_temp = (wx["hi"] + wx["lo"]) / 2
        field = _field_status(ctype, avg_temp, wx["wind"], wx["precip"])

        if field["status"] == "closed" or ctype == "storm":
            risk = "critical"
            action = "Consider postponement or move to indoor facilities. Notify organizer immediately."
        elif field["status"] == "caution" or wx["precip"] > 0.25:
            risk = "high"
            action = "Prepare contingency plan. Alert organizer. Monitor conditions 24h out."
        elif wx["precip"] > 0.05 or ctype in ("rain", "snow"):
            risk = "medium"
            action = "Monitor forecast. Have indoor backup ready. Notify organizer 48h out."
        else:
            risk = "low"
            action = "No action needed. Conditions look favorable."

        return EventWeatherAlert(
            event_id=entity_id,
            event_name=name,
            event_date=date_str,
            event_type=event_type,
            risk_level=risk,
            forecast_summary=f"{emoji} {label} — H:{round(wx['hi'])}°F / L:{round(wx['lo'])}°F, {round(wx['precip'],2)}in precip",
            recommended_action=action,
        )

    for e in events_result.scalars().all():
        a = _make_alert(e.id, e.name, e.start_date, "event")
        if a:
            alerts.append(a)

    for t in tournaments_result.scalars().all():
        a = _make_alert(t.id, t.name, t.start_date, "tournament")
        if a:
            alerts.append(a)

    # Sort by risk: critical > high > medium > low
    risk_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return sorted(alerts, key=lambda a: risk_order.get(a.risk_level, 9))


@router.get("/demand", response_model=list[DemandForecast])
async def indoor_demand_forecast(
    current_user: User = Depends(require_role(UserRole.STAFF)),
):
    """
    7-day indoor demand surge forecast.
    Feeds into dynamic pricing recommendations for the booking engine.
    """
    try:
        data = await _fetch_open_meteo()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Weather API unavailable: {e}")

    daily  = data["daily"]
    result = []

    for d, code, hi, lo, precip, wind in zip(
        daily["time"],
        daily["weathercode"],
        daily["temperature_2m_max"],
        daily["temperature_2m_min"],
        daily["precipitation_sum"],
        daily["windspeed_10m_max"],
    ):
        label, _, ctype = _wmo(code)
        avg_temp = (hi + lo) / 2
        surge    = _indoor_surge(ctype, avg_temp, precip)
        mult     = surge["multiplier"]

        # Prime-time pressure (evening 5–9pm context)
        if mult >= 1.35:
            prime_pressure = "Very High — courts will fill fast. Advance booking recommended."
        elif mult >= 1.20:
            prime_pressure = "High — expect above-average evening utilization."
        elif mult >= 1.08:
            prime_pressure = "Moderate — slightly elevated vs. baseline."
        else:
            prime_pressure = "Normal"

        # Pricing recommendation
        pricing_adj = round(min(1.25, mult), 2)

        result.append(DemandForecast(
            date=d,
            day_of_week=datetime.strptime(d, "%Y-%m-%d").strftime("%A"),
            indoor_surge_pct=round((mult - 1.0) * 100, 1),
            surge_level=surge["level"],
            prime_time_pressure=prime_pressure,
            recommended_pricing_adj=pricing_adj,
        ))

    return result
