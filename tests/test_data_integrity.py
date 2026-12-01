"""Regression tests for dataset timestamp integrity and forecast-row filtering."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from aircue.data.providers.open_meteo import parse_open_meteo_aq_response
from aircue.data.providers.open_meteo_weather import (
    attach_weather_to_dataframe,
    parse_open_meteo_weather_response,
)
from aircue.data.store import filter_future_rows, save_snapshot


def test_open_meteo_drops_future_forecast_rows() -> None:
    """Fixture response containing future forecast rows must be filtered to <= fetched_at."""
    tz = "Asia/Kolkata"
    fetched_at = datetime(2026, 11, 20, 12, 0, 0, tzinfo=ZoneInfo(tz))

    fixture_payload = {
        "hourly": {
            "time": [
                "2026-11-20T10:00",
                "2026-11-20T11:00",
                "2026-11-20T12:00",  # boundary: equal to fetched_at -> keep
                "2026-11-20T13:00",  # future -> drop
                "2026-11-24T23:00",  # +5 day forecast -> drop
            ],
            "pm2_5": [50.0, 60.0, 70.0, 80.0, 90.0],
            "pm10": [80.0, 90.0, 100.0, 110.0, 120.0],
            "us_aqi": [100, 110, 120, 130, 140],
            "european_aqi": [40, 45, 50, 55, 60],
            "ozone": [30.0, 31.0, 32.0, 33.0, 34.0],
            "nitrogen_dioxide": [20.0, 21.0, 22.0, 23.0, 24.0],
            "sulphur_dioxide": [5.0, 5.0, 5.0, 5.0, 5.0],
            "carbon_monoxide": [400.0, 410.0, 420.0, 430.0, 440.0],
        }
    }

    rows = parse_open_meteo_aq_response(
        fixture_payload,
        lat=22.7196,
        lon=75.8577,
        location_name="Indore",
        tz=tz,
        fetched_at=fetched_at,
    )

    assert len(rows) == 3
    timestamps = [r["timestamp"] for r in rows]
    assert timestamps == [
        "2026-11-20T10:00:00+05:30",
        "2026-11-20T11:00:00+05:30",
        "2026-11-20T12:00:00+05:30",
    ]


def test_store_save_snapshot_enforces_future_row_guard(tmp_path: Path) -> None:
    """save_snapshot must drop any rows with timestamp > fetched_at."""
    df = pd.DataFrame([
        {
            "timestamp": "2026-11-20T11:00:00+05:30",
            "location": "Indore",
            "lat": 22.7196,
            "lon": 75.8577,
            "pm2_5": 55.0,
            "pm10": 90.0,
            "cpcb_aqi": 92.0,
            "cpcb_category": "Satisfactory",
            "provider": "open_meteo",
            "dataset_kind": "model_cams",
            "fetched_at": "2026-11-20T12:00:00+05:30",
        },
        {
            "timestamp": "2026-11-21T11:00:00+05:30",
            "location": "Indore",
            "lat": 22.7196,
            "lon": 75.8577,
            "pm2_5": 99.0,
            "pm10": 150.0,
            "cpcb_aqi": 230.0,
            "cpcb_category": "Poor",
            "provider": "open_meteo",
            "dataset_kind": "model_cams",
            "fetched_at": "2026-11-20T12:00:00+05:30",
        },
    ])

    filtered = filter_future_rows(df)
    assert len(filtered) == 1
    assert filtered.iloc[0]["timestamp"] == "2026-11-20T11:00:00+05:30"

    csv_path, manifest_path = save_snapshot(df, snapshots_dir=tmp_path, date_str="2026-11-20")
    saved_df = pd.read_csv(csv_path)
    assert len(saved_df) == 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["row_count"] == 1
    assert manifest["max_timestamp"] == "2026-11-20T11:00:00+05:30"


def test_weather_parse_and_attach_columns() -> None:
    """Weather parser drops future rows and attach_weather_to_dataframe populates all 7 columns."""
    tz = "Asia/Kolkata"
    fetched_at = datetime(2026, 11, 20, 12, 0, 0, tzinfo=ZoneInfo(tz))
    weather_payload = {
        "hourly": {
            "time": ["2026-11-20T10:00", "2026-11-20T13:00"],
            "temperature_2m": [34.0, 36.0],
            "relative_humidity_2m": [55.0, 50.0],
            "apparent_temperature": [38.5, 40.0],
            "wind_speed_10m": [6.2, 7.0],
        }
    }
    parsed = parse_open_meteo_weather_response(
        weather_payload, weather_source="open_meteo_archive", tz=tz, fetched_at=fetched_at
    )
    assert len(parsed) == 1

    df = pd.DataFrame([
        {
            "timestamp": "2026-11-20T10:00:00+05:30",
            "location": "Indore",
            "lat": 22.7196,
            "lon": 75.8577,
            "pm2_5": 65.0,
            "pm10": 110.0,
            "cpcb_aqi": 117.0,
            "cpcb_category": "Moderate",
            "provider": "open_meteo",
            "dataset_kind": "model_cams",
            "fetched_at": "2026-11-20T12:00:00+05:30",
        }
    ])
    joined = attach_weather_to_dataframe(df, {"Indore": parsed})
    for col in (
        "temperature_c",
        "humidity_pct",
        "apparent_temp_c",
        "heat_metric_c",
        "heat_level",
        "cold_level",
        "weather_source",
    ):
        assert col in joined.columns

    assert joined.iloc[0]["temperature_c"] == 34.0
    assert joined.iloc[0]["humidity_pct"] == 55.0
    assert joined.iloc[0]["apparent_temp_c"] == 38.5
    assert joined.iloc[0]["heat_metric_c"] == 38.5
    assert joined.iloc[0]["heat_level"] == 2  # H2 High (>= 38.0)
    assert joined.iloc[0]["cold_level"] == 0
    assert joined.iloc[0]["weather_source"] == "open_meteo_archive"

