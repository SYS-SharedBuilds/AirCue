"""Voice Agent generator: structured facts, versioned prompt, retry, timeout, cache, fallback."""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any, Literal

from aircue.agent.bank import MessageBank, bank_key_for_scenario
from aircue.agent.templates import render_scenario_template
from aircue.agent.validate import ScenarioValidationResult, validate_scenario_message
from aircue.llm.base import LLMClient
from aircue.llm.cache import WordingCache
from aircue.trigger.scenario import Scenario

PROMPT_VERSION = "v2.0"

MessageSource = Literal["bank", "live", "cache", "template"]


@dataclass(frozen=True)
class AgentDecision:
    """Result of the voice agent pipeline for a single scenario event."""

    text: str
    source: MessageSource
    validation: ScenarioValidationResult
    model: str | None
    prompt_version: str
    latency_ms: float


def build_scenario_facts(
    scenario: Scenario,
    language: str = "en",
    tone: str = "neutral",
) -> dict[str, Any]:
    """Build the structured facts JSON passed to the LLM and used for validation."""
    return {
        "site": scenario.site,
        "slot": scenario.slot,
        "time_of_day": scenario.time_of_day,
        "aqi_level": scenario.aqi_level,
        "aqi_category": scenario.aqi_category,
        "aqi": int(round(scenario.aqi)) if scenario.aqi is not None else None,
        "pm2_5": round(scenario.pm2_5, 1) if scenario.pm2_5 is not None else None,
        "pm10": round(scenario.pm10, 1) if scenario.pm10 is not None else None,
        "heat_level": scenario.heat_level,
        "heat_category": scenario.heat_category,
        "cold_level": scenario.cold_level,
        "cold_category": scenario.cold_category,
        "temperature_c": round(scenario.temperature_c, 1) if scenario.temperature_c is not None else None,
        "apparent_temp_c": round(scenario.apparent_temp_c, 1) if scenario.apparent_temp_c is not None else None,
        "humidity_pct": int(round(scenario.humidity_pct)) if scenario.humidity_pct is not None else None,
        "language": language,
        "tone": tone,
        "required_advice_codes": sorted(scenario.required_advice),
    }


def build_agent_prompt(facts: dict[str, Any], retry_feedback: list[str] | None = None) -> tuple[str, str]:
    """Build versioned (system_prompt, user_prompt) for scenario announcement generation."""
    lang_name = "Hindi (Devanagari script)" if facts["language"] == "hi" else "English"
    tone_desc = (
        "warm and simple for young students"
        if facts["tone"] == "young"
        else "polite, calm, and clear for a school PA announcement"
    )

    system_msg = (
        f"You are an outdoor school PA voice announcer (prompt {PROMPT_VERSION}). "
        "Write 1 to 2 short spoken sentences (at most 25 words total) in the requested language. "
        "Express EVERY code in required_advice_codes in plain words. "
        "Use ONLY numbers present in the input facts (or omit numbers). "
        "Never make medical or disease claims (no asthma, cancer, toxic, poison, hospital). "
        "Never mention indoor ventilation, opening windows, or opening doors. "
        "Return ONLY the announcement text with no quotes, labels, or markdown."
    )

    user_payload: dict[str, Any] = {
        "target_language": lang_name,
        "tone": tone_desc,
        "facts": facts,
    }
    if retry_feedback:
        user_payload["previous_attempt_violations"] = retry_feedback

    return system_msg, json.dumps(user_payload, ensure_ascii=False)


class ScenarioAgent:
    """Produces a validated spoken announcement for a Scenario under mode (bank|live|hybrid)."""

    def __init__(
        self,
        *,
        mode: str = "bank",
        require_reviewed: bool = True,
        timeout_seconds: float = 8.0,
        llm_client: LLMClient | None = None,
        cache: WordingCache | None = None,
        bank: MessageBank | None = None,
        model_name: str | None = None,
    ) -> None:
        self.mode = mode.lower()
        self.require_reviewed = require_reviewed
        self.timeout_seconds = timeout_seconds
        self.llm_client = llm_client
        self.cache = cache or WordingCache("results/llm_cache/wording_cache.json")
        self.bank = bank
        self.model_name = model_name or "template"

    async def generate_async(
        self,
        scenario: Scenario,
        language: str = "en",
        tone: str = "neutral",
    ) -> AgentDecision:
        """Run the agent pipeline for `scenario` with deterministic template fallback."""
        t0 = time.perf_counter()
        facts = build_scenario_facts(scenario, language=language, tone=tone)

        # 1. Bank lookup (for 'bank' and 'hybrid' modes)
        if self.mode in ("bank", "hybrid") and self.bank is not None:
            key = bank_key_for_scenario(
                aqi_level=scenario.aqi_level,
                heat_level=scenario.heat_level,
                cold_level=scenario.cold_level,
                slot=scenario.slot,
                language=language,
                tone=tone,
            )
            entry = self.bank.get(key, require_reviewed=self.require_reviewed)
            if entry is not None:
                val = validate_scenario_message(
                    entry["text"],
                    expected_lang=language,
                    input_facts=facts,
                    required_codes=scenario.required_advice,
                    forbidden_codes=scenario.forbidden_advice,
                )
                if val.passed:
                    return AgentDecision(
                        text=entry["text"],
                        source="bank",
                        validation=val,
                        model=entry.get("model_slug"),
                        prompt_version=entry.get("prompt_version", PROMPT_VERSION),
                        latency_ms=(time.perf_counter() - t0) * 1000.0,
                    )

        # In strict 'bank' mode, never call network -> immediate template fallback
        if self.mode == "bank" or self.llm_client is None:
            return self._template_fallback(scenario, facts, language, tone, t0)

        # 2. Cache lookup (keyed by model, prompt_version, normalized facts, language, tone)
        cached = self.cache.get(self.model_name, PROMPT_VERSION, facts, language, tone)
        if cached is not None:
            val = validate_scenario_message(
                cached,
                expected_lang=language,
                input_facts=facts,
                required_codes=scenario.required_advice,
                forbidden_codes=scenario.forbidden_advice,
            )
            if val.passed:
                return AgentDecision(
                    text=cached,
                    source="cache",
                    validation=val,
                    model=self.model_name,
                    prompt_version=PROMPT_VERSION,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                )

        # 3. Live LLM generation with timeout + 1 retry on rule violation
        retry_reasons: list[str] | None = None
        for _attempt in range(2):
            system_msg, user_msg = build_agent_prompt(facts, retry_feedback=retry_reasons)
            try:
                resp = await asyncio.wait_for(
                    self.llm_client.complete(
                        user_msg,
                        system_prompt=system_msg,
                        temperature=0.4,
                        max_tokens=120,
                    ),
                    timeout=self.timeout_seconds,
                )
                if resp.raw_error:
                    return self._template_fallback(scenario, facts, language, tone, t0)
                candidate = resp.text.strip().strip('"').strip("'")
            except Exception:
                return self._template_fallback(scenario, facts, language, tone, t0)

            val = validate_scenario_message(
                candidate,
                expected_lang=language,
                input_facts=facts,
                required_codes=scenario.required_advice,
                forbidden_codes=scenario.forbidden_advice,
            )
            if val.passed:
                self.cache.set(self.model_name, PROMPT_VERSION, facts, language, tone, candidate)
                return AgentDecision(
                    text=candidate,
                    source="live",
                    validation=val,
                    model=self.model_name,
                    prompt_version=PROMPT_VERSION,
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                )
            retry_reasons = val.failure_reasons

        return self._template_fallback(scenario, facts, language, tone, t0)

    def generate(
        self,
        scenario: Scenario,
        language: str = "en",
        tone: str = "neutral",
    ) -> AgentDecision:
        """Synchronous wrapper around generate_async."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is not None and loop.is_running():
            # Fallback safely if called inside an active event loop without await
            facts = build_scenario_facts(scenario, language=language, tone=tone)
            if self.mode in ("bank", "hybrid") and self.bank is not None:
                key = bank_key_for_scenario(
                    scenario.aqi_level,
                    scenario.heat_level,
                    scenario.cold_level,
                    scenario.slot,
                    language,
                    tone,
                )
                entry = self.bank.get(key, require_reviewed=self.require_reviewed)
                if entry is not None:
                    val = validate_scenario_message(
                        entry["text"],
                        expected_lang=language,
                        input_facts=facts,
                        required_codes=scenario.required_advice,
                        forbidden_codes=scenario.forbidden_advice,
                    )
                    if val.passed:
                        return AgentDecision(
                            text=entry["text"],
                            source="bank",
                            validation=val,
                            model=entry.get("model_slug"),
                            prompt_version=entry.get("prompt_version", PROMPT_VERSION),
                            latency_ms=0.0,
                        )
            return self._template_fallback(scenario, facts, language, tone, time.perf_counter())

        return asyncio.run(self.generate_async(scenario, language=language, tone=tone))

    def _template_fallback(
        self,
        scenario: Scenario,
        facts: dict[str, Any],
        language: str,
        tone: str,
        t0: float,
    ) -> AgentDecision:
        text = render_scenario_template(scenario, language=language, tone=tone)
        val = validate_scenario_message(
            text,
            expected_lang=language,
            input_facts=facts,
            required_codes=scenario.required_advice,
            forbidden_codes=scenario.forbidden_advice,
        )
        return AgentDecision(
            text=text,
            source="template",
            validation=val,
            model="template",
            prompt_version=PROMPT_VERSION,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )
