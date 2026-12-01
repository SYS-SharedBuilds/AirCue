"""Tests for aircue.agent: validators (en/hi), templates, retry/timeout/fallback, and bank round-trip."""
from __future__ import annotations

import asyncio
import csv
from pathlib import Path

from aircue.agent.bank import (
    MessageBank,
    bank_key_for_scenario,
    build_message_bank,
    export_bank_for_review,
    ingest_reviewed_bank,
)
from aircue.agent.generator import ScenarioAgent
from aircue.agent.templates import render_scenario_template
from aircue.agent.validate import validate_scenario_message
from aircue.llm.base import CompletionResult, LLMClient
from aircue.llm.cache import WordingCache
from aircue.trigger.advice import (
    AQI_LEVELS,
    COLD_LEVELS,
    HEAT_LEVELS,
    SLOTS,
    get_scenario_advice,
)
from aircue.trigger.scenario import Scenario


class _ScriptedLLMClient(LLMClient):
    """Test double returning scripted responses or sleeping past timeout."""

    def __init__(self, responses: list[str], delay_seconds: float = 0.0) -> None:
        self.responses = list(responses)
        self.delay_seconds = delay_seconds
        self.calls = 0

    @property
    def model_name(self) -> str:
        return "test/scripted-model"

    async def complete(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 150,
    ) -> CompletionResult:
        if self.delay_seconds > 0:
            await asyncio.sleep(self.delay_seconds)
        idx = min(self.calls, len(self.responses) - 1)
        self.calls += 1
        return CompletionResult(
            text=self.responses[idx],
            model="test/scripted-model",
            latency_s=0.01,
            input_tokens=50,
            output_tokens=20,
        )


def _sample_scenario(aqi_level: int = 2, heat_level: int = 2, cold_level: int = 0, slot: str = "sports_pt") -> Scenario:
    spec = get_scenario_advice(aqi_level, heat_level, cold_level, slot)
    return Scenario(
        aqi_level=aqi_level,
        heat_level=heat_level,
        cold_level=cold_level,
        slot=slot,
        time_of_day="09:30",
        site="Indore",
        aqi=230.0,
        pm2_5=100.0,
        pm10=160.0,
        temperature_c=36.0,
        apparent_temp_c=39.5,
        humidity_pct=45.0,
        required_advice=spec.required,
        forbidden_advice=spec.forbidden,
    )


def test_all_scenario_templates_pass_validation_en_and_hi() -> None:
    """Every reachable scenario in both languages and tones produces a valid template."""
    for aqi_lvl in AQI_LEVELS:
        for heat_lvl in HEAT_LEVELS:
            for cold_lvl in COLD_LEVELS:
                for slot in SLOTS:
                    spec = get_scenario_advice(aqi_lvl, heat_lvl, cold_lvl, slot)
                    sc = Scenario(
                        aqi_level=aqi_lvl,
                        heat_level=heat_lvl,
                        cold_level=cold_lvl,
                        slot=slot,
                        time_of_day="09:30",
                        site="Indore",
                        aqi=None,
                        pm2_5=None,
                        pm10=None,
                        temperature_c=None,
                        apparent_temp_c=None,
                        humidity_pct=None,
                        required_advice=spec.required,
                        forbidden_advice=spec.forbidden,
                    )
                    for lang in ("en", "hi"):
                        for tone in ("neutral", "young"):
                            txt = render_scenario_template(sc, language=lang, tone=tone)
                            res = validate_scenario_message(
                                txt,
                                expected_lang=lang,
                                input_facts={},
                                required_codes=spec.required,
                                forbidden_codes=spec.forbidden,
                            )
                            assert res.passed, f"Failed {(aqi_lvl, heat_lvl, cold_lvl, slot, lang, tone)}: {txt} -> {res.failure_reasons}"


def test_adversarial_advice_coverage_en_and_hi() -> None:
    """Adversarial outputs omitting required codes or including forbidden codes must fail."""
    spec = get_scenario_advice(2, 2, 0, "sports_pt")  # MOVE_ACTIVITY_INDOORS, REDUCE_OUTDOOR_ACTIVITY, DRINK_WATER; forbids SEEK_SHADE
    facts = {"aqi": 230, "temperature_c": 36.0}

    # Missing DRINK_WATER in English
    bad_en_missing = "Air quality is poor. Reduce outdoor time and move sports indoors."
    res1 = validate_scenario_message(bad_en_missing, "en", facts, spec.required, spec.forbidden)
    assert not res1.passed
    assert "DRINK_WATER" in res1.missing_required

    # Includes forbidden SEEK_SHADE in English
    bad_en_forbidden = "Air quality is poor. Reduce outdoor play, move sports indoors, seek shade, and drink water."
    res2 = validate_scenario_message(bad_en_forbidden, "en", facts, spec.required, spec.forbidden)
    assert not res2.passed
    assert "SEEK_SHADE" in res2.violated_forbidden

    # Missing DRINK_WATER in Hindi
    bad_hi_missing = "वायु खराब है। बाहरी समय कम करें और खेल भीतर स्थानांतरित करें।"
    res3 = validate_scenario_message(bad_hi_missing, "hi", facts, spec.required, spec.forbidden)
    assert not res3.passed
    assert "DRINK_WATER" in res3.missing_required

    # Includes forbidden SEEK_SHADE in Hindi
    bad_hi_forbidden = "वायु खराब है। बाहरी समय कम करें, खेल भीतर स्थानांतरित करें, छाया में रहें और पानी पिएं।"
    res4 = validate_scenario_message(bad_hi_forbidden, "hi", facts, spec.required, spec.forbidden)
    assert not res4.passed
    assert "SEEK_SHADE" in res4.violated_forbidden


def test_agent_retry_and_timeout_fallback(tmp_path: Path) -> None:
    """Agent retries once on rule violation, and falls back to template on timeout or repeated failure."""
    sc = _sample_scenario(2, 2, 0, "sports_pt")
    cache = WordingCache(tmp_path / "cache.json")

    # 1. First attempt misses DRINK_WATER, second attempt succeeds
    client_retry = _ScriptedLLMClient([
        "Air quality is poor. Reduce outdoor time and move sports indoors.",
        "Air quality is poor. Reduce outdoor time, move sports indoors, and drink water.",
    ])
    agent = ScenarioAgent(mode="live", llm_client=client_retry, cache=cache, timeout_seconds=2.0)
    dec = agent.generate(sc, language="en", tone="neutral")
    assert dec.source == "live"
    assert dec.validation.passed
    assert client_retry.calls == 2

    # 2. Timeout -> falls back to template
    client_slow = _ScriptedLLMClient(["Valid text"], delay_seconds=0.5)
    agent_slow = ScenarioAgent(
        mode="live",
        llm_client=client_slow,
        cache=WordingCache(tmp_path / "cache2.json"),
        timeout_seconds=0.05,
    )
    dec_to = agent_slow.generate(sc, language="en", tone="neutral")
    assert dec_to.source == "template"
    assert dec_to.validation.passed


def test_bank_build_review_export_round_trip(tmp_path: Path) -> None:
    """Bank build -> export blinded CSV -> approve/edit -> ingest -> bank lookup with require_reviewed."""
    bank_path = tmp_path / "bank.jsonl"
    bank = build_message_bank(bank_path, include_cold=False)
    # 5 AQI * 4 Heat * 1 Cold * 5 Slots * 2 Langs * 2 Tones = 400 entries
    assert len(bank.all_entries()) == 400

    # Unreviewed entry must be ignored when require_reviewed=True
    key = bank_key_for_scenario(2, 2, 0, "sports_pt", "en", "neutral")
    assert bank.get(key, require_reviewed=True) is None

    # Export blinded CSVs
    csvs = export_bank_for_review(bank_path, tmp_path / "review")
    assert len(csvs) == 2

    # Approve one English row in the CSV
    en_csv = tmp_path / "review" / "bank_review_en.csv"
    rows = list(csv.DictReader(en_csv.open("r", encoding="utf-8")))
    for r in rows:
        if r["bank_key"] == key:
            r["approved"] = "yes"
            r["reviewer"] = "Teacher-A"
    with open(en_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    updated, rejected = ingest_reviewed_bank(en_csv, bank_path)
    assert updated == 1
    assert rejected == 0

    reloaded = MessageBank(bank_path)
    entry = reloaded.get(key, require_reviewed=True)
    assert entry is not None
    assert entry["reviewer"] == "Teacher-A"

    # ScenarioAgent in bank mode uses the reviewed entry
    agent = ScenarioAgent(mode="bank", require_reviewed=True, bank=reloaded)
    dec = agent.generate(_sample_scenario(2, 2, 0, "sports_pt"), language="en", tone="neutral")
    assert dec.source == "bank"
    assert dec.validation.passed
