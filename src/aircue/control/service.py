"""AirCue Runtime Orchestration Service.

Wires telemetry source -> ScenarioMonitor (AQI + Heat + Cold) -> ScenarioAgent -> audio player.
Maintains decision logging into results/announcements.jsonl.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from aircue.agent.bank import MessageBank, bank_key_for_scenario
from aircue.agent.generator import ScenarioAgent
from aircue.audio.player import AudioPlayer, NullPlayer
from aircue.config import AirCueConfig
from aircue.control.controls import SystemControls
from aircue.control.leds import get_led_state
from aircue.control.schedule import SchoolSchedule
from aircue.llm.cache import WordingCache
from aircue.transport.mqtt import MqttClient
from aircue.transport.sources import BaseTelemetrySource, TelemetryReading
from aircue.trigger.aqi import calculate_cpcb_aqi
from aircue.trigger.engine import AQIMonitor
from aircue.trigger.heat import (
    ColdMonitor,
    HeatMonitor,
    ThermalLevelSpec,
    compute_heat_metric_c,
)
from aircue.trigger.humidity import correct_pm_for_humidity
from aircue.trigger.levels import LevelSpec
from aircue.trigger.scenario import ScenarioEvent, ScenarioMonitor


class AirCueService:
    """Core runtime service."""

    def __init__(
        self,
        config: AirCueConfig,
        source: BaseTelemetrySource,
        log_file: str | Path = "results/announcements.jsonl",
        use_null_player: bool = False,
        agent: ScenarioAgent | None = None,
    ) -> None:
        self.config = config
        self.source = source
        self.log_path = Path(log_file)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert config levels to LevelSpec dict
        level_specs: dict[int, LevelSpec] = {}
        for lvl, c in self.config.trigger.levels.items():
            level_specs[lvl] = LevelSpec(
                level=lvl,
                name=c.name,
                enter_aqi=float(c.enter_aqi),
                exit_aqi=float(c.exit_aqi),
                reminder_seconds=float(c.reminder_seconds),
            )

        self.engine = AQIMonitor(
            confirm_seconds=float(self.config.trigger.confirm_seconds),
            min_confirm_samples=self.config.trigger.min_confirm_samples,
            max_gap_seconds=float(self.config.trigger.max_gap_seconds),
            levels=level_specs if level_specs else None,
        )

        heat_specs: dict[int, ThermalLevelSpec] = {
            lvl: ThermalLevelSpec(
                level=lvl,
                code=c.code,
                name=c.name,
                enter_c=float(c.enter_c),
                exit_c=float(c.exit_c),
                reminder_seconds=float(c.reminder_seconds),
            )
            for lvl, c in self.config.trigger.heat.levels.items()
        }
        self.heat_monitor = HeatMonitor(
            confirm_seconds=float(self.config.trigger.heat.confirm_seconds),
            min_confirm_samples=self.config.trigger.heat.min_confirm_samples,
            max_gap_seconds=float(self.config.trigger.heat.max_gap_seconds),
            levels=heat_specs if heat_specs else None,
            enabled=self.config.trigger.heat.enabled,
        )

        cold_specs: dict[int, ThermalLevelSpec] = {
            lvl: ThermalLevelSpec(
                level=lvl,
                code=c.code,
                name=c.name,
                enter_c=float(c.enter_c),
                exit_c=float(c.exit_c),
                reminder_seconds=float(c.reminder_seconds),
            )
            for lvl, c in self.config.trigger.cold.levels.items()
        }
        self.cold_monitor = ColdMonitor(
            confirm_seconds=float(self.config.trigger.cold.confirm_seconds),
            min_confirm_samples=self.config.trigger.cold.min_confirm_samples,
            max_gap_seconds=float(self.config.trigger.cold.max_gap_seconds),
            levels=cold_specs if cold_specs else None,
            enabled=self.config.trigger.cold.enabled,
        )

        self.scenario_monitor = ScenarioMonitor(
            aqi_monitor=self.engine,
            heat_monitor=self.heat_monitor,
            cold_monitor=self.cold_monitor,
            site=self.config.site.name,
        )

        self.agent = agent or ScenarioAgent(
            mode=self.config.agent.mode,
            require_reviewed=self.config.agent.require_reviewed,
            timeout_seconds=self.config.agent.timeout_seconds,
            cache=WordingCache(Path(self.config.agent.cache_dir) / "wording_cache.json"),
            bank=MessageBank(self.config.agent.bank_path),
            model_name=self.config.agent.llm.model,
        )

        self.schedule = SchoolSchedule(self.config.schedule, timezone=self.config.site.timezone)
        self.controls = SystemControls()
        self.player = NullPlayer() if use_null_player else AudioPlayer()
        self.mqtt_client = MqttClient(broker=self.config.mqtt.broker, port=self.config.mqtt.port)
        self.site_id = self.config.site.id

    def handle_telemetry(self, reading: TelemetryReading) -> ScenarioEvent | None:
        """Process an incoming telemetry reading through full scenario pipeline."""
        now_ts = reading.timestamp
        dt = datetime.fromtimestamp(now_ts, tz=UTC)

        # 1. Apply humidity correction if enabled
        pm25 = reading.pm2_5
        if self.config.trigger.humidity_correction.enabled and reading.humidity is not None:
            pm25 = correct_pm_for_humidity(
                pm25,
                reading.humidity,
                factor=self.config.trigger.humidity_correction.factor,
                rh_threshold=self.config.trigger.humidity_correction.rh_threshold,
            )

        # 2. Derive AQI and Heat Metric
        aqi = reading.aqi
        if aqi is None and pm25 is not None:
            aqi = calculate_cpcb_aqi(pm25, reading.pm10)

        heat_metric_c = compute_heat_metric_c(
            reading.temperature,
            reading.humidity,
            apparent_temp_c=reading.apparent_temp,
            metric=self.config.trigger.heat.metric,
        )

        slot = self.schedule.get_current_slot(dt)
        time_of_day = dt.strftime("%H:%M")

        # 3. Update composite ScenarioMonitor
        event = self.scenario_monitor.update(
            aqi=aqi,
            heat_metric_c=heat_metric_c,
            temperature_c=reading.temperature,
            now=now_ts,
            slot=slot,
            time_of_day=time_of_day,
            pm2_5=pm25,
            pm10=reading.pm10,
            apparent_temp_c=reading.apparent_temp,
            humidity_pct=reading.humidity,
        )

        # 4. Update LEDs regardless of speech suppression
        current_lvl = max(self.engine.current_level, self.heat_monitor.current_level)
        led = get_led_state(current_lvl)
        self.mqtt_client.publish(
            f"aircue/{self.site_id}/led",
            {"level": current_lvl, "color": led.color, "pattern": led.pattern, "hex": led.hex_rgb},
        )

        # 5. Check operational gating (schedule & controls)
        suppressed, reason = False, None
        if not self.schedule.is_school_hours(dt):
            suppressed, reason = True, "outside_school_hours"
        else:
            ctrl_suppressed, ctrl_reason = self.controls.is_speech_suppressed(now_ts)
            if ctrl_suppressed:
                suppressed, reason = True, ctrl_reason

        # 6. If scenario event occurred, generate/lookup message & play clip
        if event is not None:
            lang = self.config.messages.default_language
            tone = self.config.messages.default_tone
            decision = self.agent.generate(event.scenario, language=lang, tone=tone)
            clip_id = bank_key_for_scenario(
                event.scenario.aqi_level,
                event.scenario.heat_level,
                event.scenario.cold_level,
                event.scenario.slot,
                lang,
                tone,
            )

            spoken = False
            if not suppressed:
                clip_path = Path(self.config.audio.clips_dir) / f"{clip_id}.wav"
                spoken = self.player.play(clip_path)

            log_entry = {
                "timestamp": dt.isoformat(),
                "ts_epoch": now_ts,
                "event_kind": event.kind,
                "scenario": {
                    "aqi_level": event.scenario.aqi_level,
                    "heat_level": event.scenario.heat_level,
                    "cold_level": event.scenario.cold_level,
                    "slot": event.scenario.slot,
                    "aqi": event.scenario.aqi,
                    "temperature_c": event.scenario.temperature_c,
                    "apparent_temp_c": event.scenario.apparent_temp_c,
                    "humidity_pct": event.scenario.humidity_pct,
                },
                "required_advice": sorted(event.scenario.required_advice),
                "message_source": decision.source,
                "validation_passed": decision.validation.passed,
                "validation_rules": decision.validation.rule_results,
                "message_text": decision.text,
                "chosen_clip": f"{clip_id}.wav",
                "spoken": spoken,
                "suppressed": suppressed,
                "suppression_reason": reason,
            }
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

        return event

    def run(self) -> None:
        """Connect transport and start processing telemetry stream."""
        self.mqtt_client.connect()
        try:
            self.source.start(self.handle_telemetry)
        finally:
            self.mqtt_client.disconnect()
