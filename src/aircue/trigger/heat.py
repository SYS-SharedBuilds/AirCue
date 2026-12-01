"""Deterministic, side-effect-free outdoor heat and cold monitors.

Mirrors AQIMonitor's design: injected time, sustained confirmation with >= 2 samples,
hysteresis, per-level reminders, stale-data suppression, bounded levels, strict typing.
All default thresholds are defaults to confirm with school and health guidance (ADR-008).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

HeatEventKind = Literal["escalate", "reminder", "improving", "recovered"]


@dataclass(frozen=True)
class ThermalLevelSpec:
    """Threshold and reminder specification for a heat or cold level."""

    level: int
    code: str
    name: str
    enter_c: float
    exit_c: float
    reminder_seconds: float


# Default heat levels (defaults to confirm with school and health guidance; ADR-008)
DEFAULT_HEAT_LEVELS: dict[int, ThermalLevelSpec] = {
    0: ThermalLevelSpec(0, "H0", "Comfortable", 0.0, 0.0, 0.0),
    1: ThermalLevelSpec(1, "H1", "Caution", 32.0, 30.5, 10800.0),
    2: ThermalLevelSpec(2, "H2", "High", 38.0, 36.5, 5400.0),
    3: ThermalLevelSpec(3, "H3", "Extreme", 43.0, 41.0, 1800.0),
}

# Default cold levels (disabled by default; defaults to confirm with school and health guidance)
DEFAULT_COLD_LEVELS: dict[int, ThermalLevelSpec] = {
    0: ThermalLevelSpec(0, "C0", "Normal", 100.0, 100.0, 0.0),
    1: ThermalLevelSpec(1, "C1", "Cool", 10.0, 12.0, 10800.0),
}


def compute_heat_index_c(temp_c: float, humidity_pct: float) -> float:
    """Compute NOAA/NWS Rothfusz Heat Index in Celsius inside its validity range.

    Validity range: T >= 26.7 C (80 F) and RH >= 40%.
    Outside this range, falls back to ambient air temperature `temp_c`.
    """
    if math.isnan(temp_c) or math.isinf(temp_c) or math.isnan(humidity_pct) or math.isinf(humidity_pct):
        return temp_c

    rh = max(0.0, min(100.0, humidity_pct))
    t_f = temp_c * 9.0 / 5.0 + 32.0

    if t_f < 80.0 or rh < 40.0:
        return round(temp_c, 2)

    hi_f = (
        -42.379
        + 2.04901523 * t_f
        + 10.14333127 * rh
        - 0.22475541 * t_f * rh
        - 0.00683783 * (t_f ** 2)
        - 0.05481717 * (rh ** 2)
        + 0.00122874 * (t_f ** 2) * rh
        + 0.00085282 * t_f * (rh ** 2)
        - 0.00000199 * (t_f ** 2) * (rh ** 2)
    )

    if rh < 13.0 and 80.0 <= t_f <= 112.0:
        adj = ((13.0 - rh) / 4.0) * math.sqrt((17.0 - abs(t_f - 95.0)) / 17.0)
        hi_f -= adj
    elif rh > 85.0 and 80.0 <= t_f <= 87.0:
        adj = ((rh - 85.0) / 10.0) * ((87.0 - t_f) / 5.0)
        hi_f += adj

    hi_c = (hi_f - 32.0) * 5.0 / 9.0
    return round(hi_c, 2)


def compute_heat_metric_c(
    temp_c: float | None,
    humidity_pct: float | None,
    apparent_temp_c: float | None = None,
    metric: str = "apparent_temperature",
) -> float | None:
    """Compute configured heat_metric_c from temperature, humidity, and optional apparent_temp_c."""
    if temp_c is None or math.isnan(temp_c) or math.isinf(temp_c):
        return None
    if metric == "heat_index" and humidity_pct is not None:
        return compute_heat_index_c(temp_c, humidity_pct)
    if apparent_temp_c is not None and not math.isnan(apparent_temp_c) and not math.isinf(apparent_temp_c):
        return round(apparent_temp_c, 2)
    if humidity_pct is not None:
        return compute_heat_index_c(temp_c, humidity_pct)
    return round(temp_c, 2)


def determine_heat_level(
    heat_c: float,
    current_level: int,
    levels: dict[int, ThermalLevelSpec] = DEFAULT_HEAT_LEVELS,
) -> int:
    """Determine target heat level (0..3) with hysteresis."""
    if math.isnan(heat_c) or math.isinf(heat_c):
        return current_level

    for lvl in sorted(levels.keys(), reverse=True):
        if lvl > current_level and heat_c >= levels[lvl].enter_c:
            return lvl

    if current_level > 0:
        spec = levels[current_level]
        if heat_c < spec.exit_c:
            target = current_level - 1
            while target > 0 and heat_c < levels[target].exit_c:
                target -= 1
            return max(0, target)

    return current_level


def determine_cold_level(
    temp_c: float,
    current_level: int,
    levels: dict[int, ThermalLevelSpec] = DEFAULT_COLD_LEVELS,
) -> int:
    """Determine target cold level (0..1) with hysteresis (lower temp = higher level)."""
    if math.isnan(temp_c) or math.isinf(temp_c):
        return current_level

    for lvl in sorted(levels.keys(), reverse=True):
        if lvl > current_level and temp_c <= levels[lvl].enter_c:
            return lvl

    if current_level > 0:
        spec = levels[current_level]
        if temp_c > spec.exit_c:
            target = current_level - 1
            while target > 0 and temp_c > levels[target].exit_c:
                target -= 1
            return max(0, target)

    return current_level


@dataclass(frozen=True)
class ThermalEvent:
    """Immutable event emitted by HeatMonitor or ColdMonitor."""

    kind: HeatEventKind
    level: int
    code: str
    timestamp: float
    value_c: float
    previous_level: int = 0


class _BaseThermalMonitor:
    """Shared deterministic state machine for HeatMonitor and ColdMonitor."""

    def __init__(
        self,
        levels: dict[int, ThermalLevelSpec],
        confirm_seconds: float = 3600.0,
        min_confirm_samples: int = 2,
        max_gap_seconds: float = 10800.0,
        enabled: bool = True,
        min_valid_c: float = -40.0,
        max_valid_c: float = 70.0,
    ) -> None:
        self.levels = levels
        self.confirm_seconds = confirm_seconds
        self.min_confirm_samples = min_confirm_samples
        self.max_gap_seconds = max_gap_seconds
        self.enabled = enabled
        self.min_valid_c = min_valid_c
        self.max_valid_c = max_valid_c

        self.current_level: int = 0
        self.last_spoken_time: float | None = None
        self.last_valid_time: float | None = None
        self.last_valid_value_c: float | None = None
        self._pending_samples: list[tuple[float, float, int]] = []
        self._is_stale: bool = False

    @property
    def is_stale(self) -> bool:
        """True if time since last valid reading exceeded max_gap_seconds."""
        return self._is_stale

    def _determine_target(self, value_c: float) -> int:
        raise NotImplementedError

    def update(self, value_c: float | None, now: float) -> ThermalEvent | None:
        """Update monitor with a new temperature/heat-metric reading at time `now` (seconds)."""
        if not self.enabled:
            return None

        if (
            value_c is None
            or math.isnan(value_c)
            or math.isinf(value_c)
            or value_c < self.min_valid_c
            or value_c > self.max_valid_c
        ):
            if self.last_valid_time is not None and (now - self.last_valid_time) > self.max_gap_seconds:
                self._is_stale = True
                self._pending_samples.clear()
            return None

        if self.last_valid_time is not None and (now - self.last_valid_time) > self.max_gap_seconds:
            self._is_stale = True
            self._pending_samples.clear()
        else:
            self._is_stale = False

        self.last_valid_time = now
        self.last_valid_value_c = value_c

        target_level = self._determine_target(value_c)

        if target_level > self.current_level:
            self._pending_samples.append((now, value_c, target_level))
            if len(self._pending_samples) >= self.min_confirm_samples:
                earliest_ts = self._pending_samples[0][0]
                span = now - earliest_ts
                min_pending_lvl = min(s[2] for s in self._pending_samples)
                if span >= self.confirm_seconds and min_pending_lvl > self.current_level:
                    prev = self.current_level
                    self.current_level = min_pending_lvl
                    self.last_spoken_time = now
                    self._pending_samples.clear()
                    return ThermalEvent(
                        kind="escalate",
                        level=self.current_level,
                        code=self.levels[self.current_level].code,
                        timestamp=now,
                        value_c=value_c,
                        previous_level=prev,
                    )
            return None

        self._pending_samples.clear()

        if target_level < self.current_level:
            prev = self.current_level
            self.current_level = target_level
            self.last_spoken_time = now
            kind: HeatEventKind = "recovered" if self.current_level == 0 else "improving"
            return ThermalEvent(
                kind=kind,
                level=self.current_level,
                code=self.levels[self.current_level].code,
                timestamp=now,
                value_c=value_c,
                previous_level=prev,
            )

        if self.current_level > 0 and self.last_spoken_time is not None:
            spec = self.levels.get(self.current_level)
            if spec and spec.reminder_seconds > 0:
                if (now - self.last_spoken_time) >= spec.reminder_seconds:
                    self.last_spoken_time = now
                    return ThermalEvent(
                        kind="reminder",
                        level=self.current_level,
                        code=spec.code,
                        timestamp=now,
                        value_c=value_c,
                        previous_level=self.current_level,
                    )

        return None


class HeatMonitor(_BaseThermalMonitor):
    """Deterministic heat-stress monitor (levels H0..H3)."""

    def __init__(
        self,
        confirm_seconds: float = 3600.0,
        min_confirm_samples: int = 2,
        max_gap_seconds: float = 10800.0,
        levels: dict[int, ThermalLevelSpec] | None = None,
        enabled: bool = True,
    ) -> None:
        super().__init__(
            levels=levels or DEFAULT_HEAT_LEVELS,
            confirm_seconds=confirm_seconds,
            min_confirm_samples=min_confirm_samples,
            max_gap_seconds=max_gap_seconds,
            enabled=enabled,
        )

    def _determine_target(self, value_c: float) -> int:
        return determine_heat_level(value_c, self.current_level, self.levels)


class ColdMonitor(_BaseThermalMonitor):
    """Deterministic cold-morning monitor (levels C0..C1, disabled by default)."""

    def __init__(
        self,
        confirm_seconds: float = 3600.0,
        min_confirm_samples: int = 2,
        max_gap_seconds: float = 10800.0,
        levels: dict[int, ThermalLevelSpec] | None = None,
        enabled: bool = False,
    ) -> None:
        super().__init__(
            levels=levels or DEFAULT_COLD_LEVELS,
            confirm_seconds=confirm_seconds,
            min_confirm_samples=min_confirm_samples,
            max_gap_seconds=max_gap_seconds,
            enabled=enabled,
        )

    def _determine_target(self, value_c: float) -> int:
        return determine_cold_level(value_c, self.current_level, self.levels)
