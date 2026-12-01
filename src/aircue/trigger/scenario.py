"""Composite Scenario and ScenarioMonitor combining AQI, Heat, and Cold monitors.

Inherits confirmation and hysteresis from the component monitors without introducing
any new flapping. Emits a ScenarioEvent only when composite advice changes or a
component reminder is due.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from aircue.trigger.advice import get_scenario_advice, normalize_slot
from aircue.trigger.engine import AQIMonitor
from aircue.trigger.heat import ColdMonitor, HeatMonitor

ScenarioEventKind = Literal["escalate", "reminder", "improving", "recovered", "change"]

AQI_CATEGORY_BY_LEVEL: dict[int, str] = {
    0: "Normal",
    1: "Moderate",
    2: "Poor",
    3: "Very Poor",
    4: "Severe",
}

HEAT_CATEGORY_BY_LEVEL: dict[int, str] = {
    0: "Comfortable",
    1: "Caution",
    2: "High",
    3: "Extreme",
}

COLD_CATEGORY_BY_LEVEL: dict[int, str] = {
    0: "Normal",
    1: "Cool",
}


@dataclass(frozen=True)
class Scenario:
    """Immutable snapshot of composite environmental state and raw facts."""

    aqi_level: int
    heat_level: int
    cold_level: int
    slot: str
    time_of_day: str
    site: str
    aqi: float | None
    pm2_5: float | None
    pm10: float | None
    temperature_c: float | None
    apparent_temp_c: float | None
    humidity_pct: float | None
    required_advice: frozenset[str]
    forbidden_advice: frozenset[str]

    @property
    def aqi_category(self) -> str:
        return AQI_CATEGORY_BY_LEVEL.get(self.aqi_level, "Normal")

    @property
    def heat_category(self) -> str:
        return HEAT_CATEGORY_BY_LEVEL.get(self.heat_level, "Comfortable")

    @property
    def cold_category(self) -> str:
        return COLD_CATEGORY_BY_LEVEL.get(self.cold_level, "Normal")


@dataclass(frozen=True)
class ScenarioEvent:
    """Immutable composite event emitted when speech announcement is warranted."""

    kind: ScenarioEventKind
    timestamp: float
    scenario: Scenario
    previous_aqi_level: int = 0
    previous_heat_level: int = 0
    previous_cold_level: int = 0


class ScenarioMonitor:
    """Composes AQIMonitor, HeatMonitor, and ColdMonitor without introducing flapping."""

    def __init__(
        self,
        aqi_monitor: AQIMonitor | None = None,
        heat_monitor: HeatMonitor | None = None,
        cold_monitor: ColdMonitor | None = None,
        site: str = "Indore",
    ) -> None:
        self.aqi_monitor = aqi_monitor or AQIMonitor()
        self.heat_monitor = heat_monitor or HeatMonitor()
        self.cold_monitor = cold_monitor or ColdMonitor(enabled=False)
        self.site = site

        self._last_emitted_advice: frozenset[str] | None = None
        self._last_levels: tuple[int, int, int] = (0, 0, 0)

    def update(
        self,
        *,
        aqi: float | None,
        heat_metric_c: float | None,
        temperature_c: float | None,
        now: float,
        slot: str = "other",
        time_of_day: str = "09:00",
        pm2_5: float | None = None,
        pm10: float | None = None,
        apparent_temp_c: float | None = None,
        humidity_pct: float | None = None,
    ) -> ScenarioEvent | None:
        """Advance component monitors and emit ScenarioEvent if advice changes or reminder due."""
        prev_aqi, prev_heat, prev_cold = (
            self.aqi_monitor.current_level,
            self.heat_monitor.current_level,
            self.cold_monitor.current_level,
        )

        aqi_evt = self.aqi_monitor.update(aqi, now=now)
        heat_evt = self.heat_monitor.update(heat_metric_c, now=now)
        cold_evt = self.cold_monitor.update(temperature_c, now=now)

        cur_aqi = self.aqi_monitor.current_level
        cur_heat = self.heat_monitor.current_level
        cur_cold = self.cold_monitor.current_level

        norm_slot = normalize_slot(slot)
        advice = get_scenario_advice(cur_aqi, cur_heat, cur_cold, norm_slot)

        scenario = Scenario(
            aqi_level=cur_aqi,
            heat_level=cur_heat,
            cold_level=cur_cold,
            slot=norm_slot,
            time_of_day=time_of_day,
            site=self.site,
            aqi=aqi,
            pm2_5=pm2_5,
            pm10=pm10,
            temperature_c=temperature_c,
            apparent_temp_c=apparent_temp_c,
            humidity_pct=humidity_pct,
            required_advice=advice.required,
            forbidden_advice=advice.forbidden,
        )

        levels_changed = (cur_aqi, cur_heat, cur_cold) != (prev_aqi, prev_heat, prev_cold)
        advice_changed = (
            self._last_emitted_advice is not None and advice.required != self._last_emitted_advice
        )
        has_reminder = any(
            e is not None and e.kind == "reminder" for e in (aqi_evt, heat_evt, cold_evt)
        )

        # Emit only on initial non-normal escalation, advice change, or component reminder
        if levels_changed and (self._last_emitted_advice is None or advice_changed):
            if cur_aqi == 0 and cur_heat == 0 and cur_cold == 0:
                kind: ScenarioEventKind = "recovered"
            elif (cur_aqi > prev_aqi) or (cur_heat > prev_heat) or (cur_cold > prev_cold):
                kind = "escalate"
            elif (cur_aqi < prev_aqi) or (cur_heat < prev_heat) or (cur_cold < prev_cold):
                kind = "improving"
            else:
                kind = "change"

            self._last_emitted_advice = advice.required
            self._last_levels = (cur_aqi, cur_heat, cur_cold)
            return ScenarioEvent(
                kind=kind,
                timestamp=now,
                scenario=scenario,
                previous_aqi_level=prev_aqi,
                previous_heat_level=prev_heat,
                previous_cold_level=prev_cold,
            )

        # If a component transitioned into a different level and advice changed (e.g. slot changed)
        if advice_changed and (cur_aqi > 0 or cur_heat > 0 or cur_cold > 0):
            self._last_emitted_advice = advice.required
            self._last_levels = (cur_aqi, cur_heat, cur_cold)
            return ScenarioEvent(
                kind="change",
                timestamp=now,
                scenario=scenario,
                previous_aqi_level=prev_aqi,
                previous_heat_level=prev_heat,
                previous_cold_level=prev_cold,
            )

        if has_reminder and (cur_aqi > 0 or cur_heat > 0 or cur_cold > 0):
            self._last_emitted_advice = advice.required
            return ScenarioEvent(
                kind="reminder",
                timestamp=now,
                scenario=scenario,
                previous_aqi_level=prev_aqi,
                previous_heat_level=prev_heat,
                previous_cold_level=prev_cold,
            )

        return None
