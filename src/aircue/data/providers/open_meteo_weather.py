"""Open-Meteo Weather API client (Archive + Forecast stitching) for AirCue.

Uses keyless Open-Meteo endpoints:
- Historical Archive: https://archive-api.open-meteo.com/v1/archive
- Recent Forecast (past_days, forecast_days=0): https://api.open-meteo.com/v1/forecast

Weather data is gridded reanalysis/model output, NOT a school-ground thermometer (ADR-007).
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from aircue.trigger.heat import (
    compute_heat_metric_c,
    determine_cold_level,
    determine_heat_level,
)

logger = logging.getLogger("aircue.data.weather")

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "wind_speed_10m",
]


def _hour_key(dt: datetime) -> str:
    """Normalize a timezone-aware datetime to a UTC-aligned hourly key."""
    utc_dt = dt.astimezone(ZoneInfo("UTC")).replace(minute=0, second=0, microsecond=0)
    return utc_dt.isoformat()


def parse_open_meteo_weather_response(
    data: dict[str, Any],
    weather_source: str,
    tz: str = "Asia/Kolkata",
    fetched_at: datetime | None = None,
) -> dict[str, dict[str, Any]]:
    """Parse Open-Meteo weather JSON and drop any future rows (timestamp > fetched_at)."""
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    tz_info = ZoneInfo(tz)
    fetch_dt = fetched_at if fetched_at is not None else datetime.now(tz_info)
    if fetch_dt.tzinfo is None:
        fetch_dt = fetch_dt.replace(tzinfo=tz_info)

    temps = hourly.get("temperature_2m", [])
    hums = hourly.get("relative_humidity_2m", [])
    apps = hourly.get("apparent_temperature", [])
    winds = hourly.get("wind_speed_10m", [])

    result: dict[str, dict[str, Any]] = {}
    for i, t_str in enumerate(times):
        row_dt = datetime.fromisoformat(t_str)
        if row_dt.tzinfo is None:
            row_dt = row_dt.replace(tzinfo=tz_info)
        if row_dt > fetch_dt:
            continue

        temp_c = temps[i] if i < len(temps) else None
        hum_pct = hums[i] if i < len(hums) else None
        app_c = apps[i] if i < len(apps) else None
        wind = winds[i] if i < len(winds) else None

        if temp_c is None and hum_pct is None and app_c is None:
            continue

        result[_hour_key(row_dt)] = {
            "temperature_c": float(temp_c) if temp_c is not None else None,
            "humidity_pct": float(hum_pct) if hum_pct is not None else None,
            "apparent_temp_c": float(app_c) if app_c is not None else None,
            "wind_speed_10m": float(wind) if wind is not None else None,
            "weather_source": weather_source,
        }
    return result


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    headers = {"User-Agent": "AirCue/0.2.0 (B.Tech Major Project)"}
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        return resp.json()


def fetch_weather_for_range(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
    tz: str = "Asia/Kolkata",
    past_days_forecast: int = 10,
) -> dict[str, dict[str, Any]]:
    """Fetch hourly weather for (lat, lon) stitching Archive + recent Forecast (no future rows)."""
    tz_info = ZoneInfo(tz)
    now_local = datetime.now(tz_info)
    today_local = now_local.date()

    merged: dict[str, dict[str, Any]] = {}

    # 1. Historical Archive endpoint (lags by ~2-5 days)
    try:
        sd = date.fromisoformat(start_date[:10])
        ed = min(date.fromisoformat(end_date[:10]), today_local)
        if sd <= ed:
            archive_data = _get_json(
                OPEN_METEO_ARCHIVE_URL,
                {
                    "latitude": lat,
                    "longitude": lon,
                    "start_date": sd.isoformat(),
                    "end_date": ed.isoformat(),
                    "hourly": ",".join(WEATHER_HOURLY_VARS),
                    "timezone": tz,
                },
            )
            merged.update(
                parse_open_meteo_weather_response(
                    archive_data,
                    weather_source="open_meteo_archive",
                    tz=tz,
                    fetched_at=now_local,
                )
            )
    except Exception as exc:
        logger.warning(f"Archive weather fetch warning for ({lat}, {lon}) {start_date}..{end_date}: {exc}")

    # 2. Forecast endpoint with past_days for recent days where archive lags
    try:
        ed = date.fromisoformat(end_date[:10])
        if ed >= (today_local - timedelta(days=past_days_forecast)):
            fc_data = _get_json(
                OPEN_METEO_FORECAST_URL,
                {
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": ",".join(WEATHER_HOURLY_VARS),
                    "past_days": past_days_forecast,
                    "forecast_days": 0,
                    "timezone": tz,
                },
            )
            fc_parsed = parse_open_meteo_weather_response(
                fc_data,
                weather_source="open_meteo_forecast",
                tz=tz,
                fetched_at=now_local,
            )
            # Only fill hours missing or null in archive
            for hk, w in fc_parsed.items():
                if hk not in merged or merged[hk].get("temperature_c") is None:
                    merged[hk] = w
    except Exception as exc:
        logger.warning(f"Forecast weather fetch warning for ({lat}, {lon}): {exc}")

    return merged


def attach_weather_to_dataframe(
    df: pd.DataFrame,
    weather_by_location: dict[str, dict[str, dict[str, Any]]],
    heat_metric: str = "apparent_temperature",
    cold_enabled: bool = False,
) -> pd.DataFrame:
    """Attach weather columns and deterministic heat/cold levels to an AQI DataFrame."""
    if df.empty:
        return df

    out = df.copy()
    ts_utc = pd.to_datetime(out["timestamp"], utc=True, errors="coerce").dt.floor("h")

    temps: list[float | None] = []
    hums: list[float | None] = []
    apps: list[float | None] = []
    metrics: list[float | None] = []
    heat_lvls: list[int] = []
    cold_lvls: list[int] = []
    sources: list[str | None] = []

    for idx, row in out.iterrows():
        loc = str(row["location"])
        t_val = ts_utc.loc[idx]
        w: dict[str, Any] | None = None
        if pd.notna(t_val):
            hk = t_val.isoformat()
            loc_map = weather_by_location.get(loc, {})
            w = loc_map.get(hk)

        if w is None:
            temps.append(None)
            hums.append(None)
            apps.append(None)
            metrics.append(None)
            heat_lvls.append(0)
            cold_lvls.append(0)
            sources.append(None)
            continue

        tc = w.get("temperature_c")
        hp = w.get("humidity_pct")
        ac = w.get("apparent_temp_c")
        hm = compute_heat_metric_c(tc, hp, apparent_temp_c=ac, metric=heat_metric)

        hl = determine_heat_level(hm, current_level=0) if hm is not None else 0
        cl = determine_cold_level(tc, current_level=0) if (cold_enabled and tc is not None) else 0

        temps.append(tc)
        hums.append(hp)
        apps.append(ac)
        metrics.append(hm)
        heat_lvls.append(hl)
        cold_lvls.append(cl)
        sources.append(w.get("weather_source"))

    out["temperature_c"] = temps
    out["humidity_pct"] = hums
    out["apparent_temp_c"] = apps
    out["heat_metric_c"] = metrics
    out["heat_level"] = heat_lvls
    out["cold_level"] = cold_lvls
    out["weather_source"] = sources

    # Remove legacy empty OpenAQ placeholder columns if present
    for legacy_col in ("temperature_2m", "relative_humidity_2m"):
        if legacy_col in out.columns:
            out = out.drop(columns=[legacy_col])

    return out
