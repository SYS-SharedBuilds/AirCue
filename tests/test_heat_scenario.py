"""Unit and property tests for heat/cold monitors, advice rule table, and ScenarioMonitor."""
from __future__ import annotations

import math

from aircue.trigger.advice import (
    ALL_ADVICE_CODES,
    AQI_LEVELS,
    COLD_LEVELS,
    HEAT_LEVELS,
    SCENARIO_ADVICE_TABLE,
    SLOTS,
    get_scenario_advice,
)
from aircue.trigger.engine import AQIMonitor
from aircue.trigger.heat import (
    ColdMonitor,
    HeatMonitor,
    compute_heat_index_c,
    compute_heat_metric_c,
)
from aircue.trigger.scenario import ScenarioMonitor


def test_rothfusz_heat_index_validity_and_fallback() -> None:
    """Rothfusz regression applies only for T >= 26.7C (80F) and RH >= 40%; else falls back to T."""
    # Below 26.7C -> fallback to temp_c
    assert compute_heat_index_c(22.0, 75.0) == 22.0
    # Below 40% RH -> fallback to temp_c
    assert compute_heat_index_c(35.0, 25.0) == 35.0
    # Valid range: 35C, 60% RH -> ~45C+
    hi = compute_heat_index_c(35.0, 60.0)
    assert hi > 42.0
    # Configured metric selection
    assert compute_heat_metric_c(34.0, 50.0, apparent_temp_c=37.2, metric="apparent_temperature") == 37.2
    assert compute_heat_metric_c(35.0, 60.0, apparent_temp_c=37.2, metric="heat_index") == hi


def test_heat_monitor_confirmation_and_hysteresis() -> None:
    """HeatMonitor requires sustained confirmation and applies hysteresis without flapping."""
    mon = HeatMonitor(confirm_seconds=3600.0, min_confirm_samples=2, max_gap_seconds=10800.0)
    # Single spike >= 32C should NOT escalate
    assert mon.update(33.0, now=0.0) is None
    assert mon.current_level == 0
    # Drop back before confirm_seconds -> resets pending
    assert mon.update(29.0, now=1800.0) is None
    # Two samples >= 32C spanning 3600s -> escalates to H1
    assert mon.update(33.0, now=3600.0) is None
    evt = mon.update(33.5, now=7200.0)
    assert evt is not None
    assert evt.kind == "escalate"
    assert evt.level == 1
    assert evt.code == "H1"

    # Hysteresis: 31.0C is below enter (32.0) but above exit (30.5) -> stays at H1 (no flap)
    assert mon.update(31.0, now=9000.0) is None
    assert mon.current_level == 1

    # Below exit (30.5) -> recovers to H0
    rec = mon.update(29.5, now=10800.0)
    assert rec is not None
    assert rec.kind == "recovered"
    assert rec.level == 0


def test_heat_monitor_stale_and_bounds() -> None:
    """HeatMonitor suppresses invalid/out-of-bounds readings and flags stale after max_gap."""
    mon = HeatMonitor(confirm_seconds=3600.0, min_confirm_samples=2, max_gap_seconds=7200.0)
    assert mon.update(34.0, now=0.0) is None
    assert mon.update(None, now=1000.0) is None
    assert mon.update(math.nan, now=2000.0) is None
    assert mon.update(120.0, now=3000.0) is None  # out of bounds (>70C)
    # Gap exceeded (>7200s) -> stale and pending cleared
    assert mon.update(34.0, now=10000.0) is None
    assert mon.is_stale is True
    assert mon.current_level == 0


def test_cold_monitor_disabled_by_default_and_enabled() -> None:
    """ColdMonitor emits nothing when disabled, and detects C1 when enabled."""
    disabled_mon = ColdMonitor(enabled=False)
    assert disabled_mon.update(5.0, now=0.0) is None
    assert disabled_mon.update(5.0, now=3600.0) is None
    assert disabled_mon.current_level == 0

    enabled_mon = ColdMonitor(enabled=True, confirm_seconds=3600.0, min_confirm_samples=2)
    assert enabled_mon.update(8.0, now=0.0) is None
    evt = enabled_mon.update(7.5, now=3600.0)
    assert evt is not None
    assert evt.kind == "escalate"
    assert evt.code == "C1"
    # Hysteresis: 11.0C is above enter (10.0) but below exit (12.0) -> stays at C1
    assert enabled_mon.update(11.0, now=5400.0) is None
    assert enabled_mon.current_level == 1
    # Above exit (12.0) -> recovers
    rec = enabled_mon.update(13.0, now=7200.0)
    assert rec is not None
    assert rec.kind == "recovered"


def test_advice_table_completeness_non_overlap_and_precedence() -> None:
    """Every reachable (aqi, heat, cold, slot) combination is covered with disjoint required/forbidden."""
    expected_keys = {
        (aqi, heat, cold, slot)
        for aqi in AQI_LEVELS
        for heat in HEAT_LEVELS
        for cold in COLD_LEVELS
        for slot in SLOTS
    }
    assert set(SCENARIO_ADVICE_TABLE.keys()) == expected_keys
    assert len(SCENARIO_ADVICE_TABLE) == 5 * 4 * 2 * 5

    valid_codes = set(ALL_ADVICE_CODES)
    for key, spec in SCENARIO_ADVICE_TABLE.items():
        assert len(spec.required) >= 1, f"Empty required set for {key}"
        assert spec.required.issubset(valid_codes), f"Unknown required code in {key}"
        assert spec.forbidden.issubset(valid_codes), f"Unknown forbidden code in {key}"
        assert spec.required.isdisjoint(spec.forbidden), f"Overlap in {key}: {spec.required & spec.forbidden}"

    # Precedence checks from spec:
    # 1. AQI Poor (2) + sports_pt -> MOVE_ACTIVITY_INDOORS
    poor_pt = get_scenario_advice(2, 0, 0, "sports_pt")
    assert "MOVE_ACTIVITY_INDOORS" in poor_pt.required

    # 2. AQI Severe (4) -> KEEP_STUDENTS_INDOORS + CANCEL_OUTDOOR_ACTIVITY
    severe = get_scenario_advice(4, 0, 0, "assembly")
    assert "KEEP_STUDENTS_INDOORS" in severe.required
    assert "CANCEL_OUTDOOR_ACTIVITY" in severe.required

    # 3. Heat High (2) with good AQI (0) -> SEEK_SHADE + DRINK_WATER + SHIFT_ACTIVITY_TIME
    hot_pt = get_scenario_advice(0, 2, 0, "sports_pt")
    assert {"SEEK_SHADE", "DRINK_WATER", "SHIFT_ACTIVITY_TIME"}.issubset(hot_pt.required)

    # 4. Poor AQI (2) + High Heat (2) -> MOVE_ACTIVITY_INDOORS + DRINK_WATER, NOT SEEK_SHADE
    poor_and_hot = get_scenario_advice(2, 2, 0, "sports_pt")
    assert "MOVE_ACTIVITY_INDOORS" in poor_and_hot.required
    assert "DRINK_WATER" in poor_and_hot.required
    assert "SEEK_SHADE" not in poor_and_hot.required
    assert "SEEK_SHADE" in poor_and_hot.forbidden


def test_scenario_monitor_no_flapping_and_composition() -> None:
    """ScenarioMonitor inherits confirmation/hysteresis and emits only when composite advice changes."""
    mon = ScenarioMonitor(
        aqi_monitor=AQIMonitor(confirm_seconds=3600.0, min_confirm_samples=2),
        heat_monitor=HeatMonitor(confirm_seconds=3600.0, min_confirm_samples=2),
        cold_monitor=ColdMonitor(enabled=False),
        site="Indore",
    )
    # Initial spike in both AQI and Heat -> unconfirmed
    assert mon.update(aqi=220.0, heat_metric_c=39.0, temperature_c=36.0, now=0.0, slot="sports_pt") is None
    # Confirm at t=3600s -> emits escalate with Poor AQI + High Heat -> MOVE_ACTIVITY_INDOORS + DRINK_WATER
    evt = mon.update(aqi=225.0, heat_metric_c=39.5, temperature_c=36.5, now=3600.0, slot="sports_pt")
    assert evt is not None
    assert evt.kind == "escalate"
    assert evt.scenario.aqi_level == 2
    assert evt.scenario.heat_level == 2
    assert "MOVE_ACTIVITY_INDOORS" in evt.scenario.required_advice
    assert "DRINK_WATER" in evt.scenario.required_advice

    # Steady state before reminder -> no duplicate event
    assert mon.update(aqi=225.0, heat_metric_c=39.5, temperature_c=36.5, now=4500.0, slot="sports_pt") is None
