"""AirCue system configuration loader and models."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class OutdoorSlot(BaseModel):
    start: str
    end: str
    name: str


class ScheduleConfig(BaseModel):
    school_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    start_time: str = "08:00"
    end_time: str = "15:00"
    holidays: list[str] = Field(default_factory=list)
    outdoor_slots: dict[str, OutdoorSlot] = Field(default_factory=dict)


class LevelConfig(BaseModel):
    name: str
    enter_aqi: int
    exit_aqi: int
    reminder_seconds: int = 0


class HumidityCorrectionConfig(BaseModel):
    enabled: bool = False
    factor: float = 0.25
    rh_threshold: float = 65.0


class ThermalLevelConfig(BaseModel):
    code: str
    name: str
    enter_c: float
    exit_c: float
    reminder_seconds: int = 0


class HeatTriggerConfig(BaseModel):
    enabled: bool = True
    metric: str = "apparent_temperature"
    confirm_seconds: int = 3600
    min_confirm_samples: int = 2
    max_gap_seconds: int = 10800
    levels: dict[int, ThermalLevelConfig] = Field(default_factory=dict)


class ColdTriggerConfig(BaseModel):
    enabled: bool = False
    confirm_seconds: int = 3600
    min_confirm_samples: int = 2
    max_gap_seconds: int = 10800
    levels: dict[int, ThermalLevelConfig] = Field(default_factory=dict)


class TriggerConfig(BaseModel):
    aqi_source: str = "cpcb_computed"
    profile: str = "api_hourly"
    confirm_seconds: int = 3600
    min_confirm_samples: int = 2
    max_gap_seconds: int = 10800
    levels: dict[int, LevelConfig] = Field(default_factory=dict)
    humidity_correction: HumidityCorrectionConfig = Field(default_factory=HumidityCorrectionConfig)
    heat: HeatTriggerConfig = Field(default_factory=HeatTriggerConfig)
    cold: ColdTriggerConfig = Field(default_factory=ColdTriggerConfig)


class AgentLLMConfig(BaseModel):
    provider: str = "openrouter"
    model: str = "google/gemma-4-31b-it:free"


class AgentConfig(BaseModel):
    mode: str = "bank"
    require_reviewed: bool = True
    timeout_seconds: float = 8.0
    bank_path: str = "data/message_bank.jsonl"
    cache_dir: str = "results/llm_cache"
    llm: AgentLLMConfig = Field(default_factory=AgentLLMConfig)


class VoiceStudioConfig(BaseModel):
    base_url: str = "http://127.0.0.1:3900"
    model: str = "omnivoice"
    voice: str = "default"
    language_map: dict[str, str] = Field(default_factory=lambda: {"en": "en", "hi": "hi"})
    timeout: float = 30.0


class AudioPostprocessConfig(BaseModel):
    sample_rate: int = 22050
    target_lufs: float = -16.0
    peak_limit_db: float = -1.0
    chime_enabled: bool = True
    tail_seconds: float = 0.25


class TTSConfig(BaseModel):
    fallback_chain: list[str] = Field(default_factory=lambda: ["voicestudio", "piper", "gtts", "beep"])
    voicestudio: VoiceStudioConfig = Field(default_factory=VoiceStudioConfig)
    postprocess: AudioPostprocessConfig = Field(default_factory=AudioPostprocessConfig)


class MessagesConfig(BaseModel):
    default_language: str = "en"
    default_tone: str = "neutral"
    allow_masks_recommendation: bool = False


class AudioConfig(BaseModel):
    backend: str = "beep"
    clips_dir: str = "clips"
    volume_gain: float = 1.0


class MqttConfig(BaseModel):
    broker: str = "localhost"
    port: int = 1883
    keepalive: int = 60
    topics: dict[str, str] = Field(default_factory=dict)


class SiteConfig(BaseModel):
    id: str = "indore_school_01"
    name: str = "PIEMR Campus Grounds, Indore"
    timezone: str = "Asia/Kolkata"


class AirCueConfig(BaseModel):
    site: SiteConfig = Field(default_factory=SiteConfig)
    trigger: TriggerConfig = Field(default_factory=TriggerConfig)
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)
    messages: MessagesConfig = Field(default_factory=MessagesConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    audio: AudioConfig = Field(default_factory=AudioConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    mqtt: MqttConfig = Field(default_factory=MqttConfig)


def load_config(config_path: str | Path | None = None) -> AirCueConfig:
    """Load configuration from a YAML file, falling back to configs/aircue.yaml."""
    if config_path is None:
        config_path = Path("configs/aircue.yaml")
    else:
        config_path = Path(config_path)

    if not config_path.exists():
        return AirCueConfig()

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    return AirCueConfig.model_validate(data)


def load_yaml(path: str | Path) -> dict[str, Any]:
    """Helper to safely read an arbitrary YAML file."""
    p = Path(path)
    if not p.exists():
        return {}
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
