"""Stratified benchmark scenarios generated from real snapshot data."""
from __future__ import annotations

import random
from typing import Any

import pandas as pd

from aircue.trigger.advice import SLOTS, get_scenario_advice
from aircue.trigger.scenario import Scenario


def generate_task1_scenarios(snapshot_df: pd.DataFrame, n_samples: int = 160, seed: int = 42) -> list[dict[str, Any]]:
    """Generate balanced announcement generation scenarios stratified across levels, languages, tones, slots."""
    rng = random.Random(seed)
    languages = ["en", "hi"]
    tones = ["neutral", "young"]
    slots = ["assembly", "sports_pt", "recess", "dismissal", "general"]
    levels = [1, 2, 3, 4]

    # Sample realistic PM and AQI values from snapshot for each level
    level_pools: dict[int, list[dict[str, Any]]] = {lvl: [] for lvl in levels}
    for _, row in snapshot_df.dropna(subset=["pm2_5", "cpcb_aqi"]).iterrows():
        aqi = float(row["cpcb_aqi"])
        lvl = 0
        if aqi >= 401:
            lvl = 4
        elif aqi >= 301:
            lvl = 3
        elif aqi >= 201:
            lvl = 2
        elif aqi >= 101:
            lvl = 1

        if lvl in level_pools:
            level_pools[lvl].append({
                "pm25": round(float(row["pm2_5"]), 1),
                "aqi": int(aqi),
                "category": row.get("cpcb_category", "Moderate"),
                "site": row.get("location", "Indore"),
            })

    scenarios = []
    for i in range(n_samples):
        lvl = levels[i % len(levels)]
        pool = level_pools.get(lvl)
        data_point = rng.choice(pool) if pool else {"pm25": 85.0, "aqi": 180, "category": "Moderate", "site": "Indore"}

        scenarios.append({
            "scenario_id": f"s1_{i:04d}",
            "level": lvl,
            "category": data_point["category"],
            "aqi": data_point["aqi"],
            "pm25": data_point["pm25"],
            "site": data_point["site"],
            "language": languages[i % len(languages)],
            "tone": tones[(i // len(languages)) % len(tones)],
            "activity_slot": slots[(i // (len(languages) * len(tones))) % len(slots)],
        })

    return scenarios


def generate_task2_scenarios(snapshot_df: pd.DataFrame, n_samples: int = 100, window_hours: int = 6, seed: int = 42) -> list[dict[str, Any]]:
    """Generate sequence windows of readings for ground truth trigger decision evaluation."""
    rng = random.Random(seed)
    df = snapshot_df.dropna(subset=["cpcb_aqi", "pm2_5"]).copy()
    df["dt"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(by=["location", "dt"]).reset_index(drop=True)

    locations = df["location"].unique()
    scenarios = []

    for i in range(n_samples):
        loc = rng.choice(locations)
        loc_df = df[df["location"] == loc].reset_index(drop=True)
        if len(loc_df) <= window_hours + 1:
            continue

        start_idx = rng.randint(0, len(loc_df) - window_hours - 1)
        window = loc_df.iloc[start_idx : start_idx + window_hours]
        latest_row = window.iloc[-1]

        latest_aqi = float(latest_row["cpcb_aqi"])
        # Ground truth deterministic logic
        ground_truth_speak = latest_aqi >= 101.0
        ground_truth_level = 0
        if latest_aqi >= 401:
            ground_truth_level = 4
        elif latest_aqi >= 301:
            ground_truth_level = 3
        elif latest_aqi >= 201:
            ground_truth_level = 2
        elif latest_aqi >= 101:
            ground_truth_level = 1

        window_data = [
            {
                "timestamp": str(r["timestamp"]),
                "pm2_5": round(float(r["pm2_5"]), 1),
                "cpcb_aqi": int(r["cpcb_aqi"]),
            }
            for _, r in window.iterrows()
        ]

        scenarios.append({
            "scenario_id": f"s2_{i:04d}",
            "location": loc,
            "window": window_data,
            "ground_truth": {
                "speak": ground_truth_speak,
                "level": ground_truth_level,
                "event": "escalate" if ground_truth_speak else "none",
            },
        })

    return scenarios


def _aqi_to_alert_level(aqi: float) -> int:
    if aqi >= 401:
        return 4
    if aqi >= 301:
        return 3
    if aqi >= 201:
        return 2
    if aqi >= 101:
        return 1
    return 0


def generate_v2_scenarios(
    snapshot_df: pd.DataFrame,
    n_samples: int = 160,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Generate Benchmark V2 scenarios stratified by dataset_kind and observed (aqi, heat, cold) levels."""
    rng = random.Random(seed)
    languages = ["en", "hi"]
    tones = ["neutral", "young"]
    slots = list(SLOTS)

    df = snapshot_df.dropna(subset=["cpcb_aqi", "pm2_5"]).copy()
    if "dataset_kind" not in df.columns:
        df["dataset_kind"] = "model_cams"
    if "heat_level" not in df.columns:
        df["heat_level"] = 0
    if "cold_level" not in df.columns:
        df["cold_level"] = 0

    df["aqi_level"] = df["cpcb_aqi"].apply(lambda x: _aqi_to_alert_level(float(x)))

    # Group pools by (dataset_kind, aqi_level, heat_level, cold_level)
    pools: dict[tuple[str, int, int, int], list[dict[str, Any]]] = {}
    for _, row in df.iterrows():
        key = (
            str(row["dataset_kind"]),
            int(row["aqi_level"]),
            int(row.get("heat_level", 0) or 0),
            int(row.get("cold_level", 0) or 0),
        )
        pools.setdefault(key, []).append({
            "site": str(row.get("location", "Indore")),
            "aqi": round(float(row["cpcb_aqi"]), 1),
            "pm2_5": round(float(row["pm2_5"]), 1),
            "pm10": round(float(row["pm10"]), 1) if pd.notna(row.get("pm10")) else None,
            "temperature_c": round(float(row["temperature_c"]), 1) if pd.notna(row.get("temperature_c")) else None,
            "apparent_temp_c": round(float(row["apparent_temp_c"]), 1) if pd.notna(row.get("apparent_temp_c")) else None,
            "humidity_pct": round(float(row["humidity_pct"]), 1) if pd.notna(row.get("humidity_pct")) else None,
            "time_of_day": str(row.get("timestamp", "09:30"))[11:16] or "09:30",
        })

    # Prioritize non-zero hazard strata while keeping balanced dataset_kind representation
    non_normal_keys = sorted([k for k in pools if (k[1] > 0 or k[2] > 0 or k[3] > 0)])
    normal_keys = sorted([k for k in pools if k[1] == 0 and k[2] == 0 and k[3] == 0])
    ordered_keys = non_normal_keys + normal_keys
    if not ordered_keys:
        ordered_keys = [("model_cams", 2, 0, 0)]

    scenarios: list[dict[str, Any]] = []
    for i in range(n_samples):
        kind, aqi_lvl, heat_lvl, cold_lvl = ordered_keys[i % len(ordered_keys)]
        pool = pools.get((kind, aqi_lvl, heat_lvl, cold_lvl), [])
        dp = rng.choice(pool) if pool else {
            "site": "Indore",
            "aqi": 225.0,
            "pm2_5": 98.0,
            "pm10": 160.0,
            "temperature_c": 34.0,
            "apparent_temp_c": 36.0,
            "humidity_pct": 50.0,
            "time_of_day": "09:30",
        }
        slot = slots[(i // (len(languages) * len(tones))) % len(slots)]
        lang = languages[i % len(languages)]
        tone = tones[(i // len(languages)) % len(tones)]
        spec = get_scenario_advice(aqi_lvl, heat_lvl, cold_lvl, slot)

        sc_obj = Scenario(
            aqi_level=aqi_lvl,
            heat_level=heat_lvl,
            cold_level=cold_lvl,
            slot=slot,
            time_of_day=dp["time_of_day"],
            site=dp["site"],
            aqi=dp["aqi"],
            pm2_5=dp["pm2_5"],
            pm10=dp["pm10"],
            temperature_c=dp["temperature_c"],
            apparent_temp_c=dp["apparent_temp_c"],
            humidity_pct=dp["humidity_pct"],
            required_advice=spec.required,
            forbidden_advice=spec.forbidden,
        )
        scenarios.append({
            "scenario_id": f"v2_{i:04d}",
            "dataset_kind": kind,
            "language": lang,
            "tone": tone,
            "scenario": sc_obj,
        })

    return scenarios
