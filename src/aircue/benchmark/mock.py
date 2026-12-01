"""Deterministic MockClient for offline testing of benchmark pipelines."""
from __future__ import annotations

import json
import random

from aircue.agent.templates import render_scenario_template
from aircue.llm.base import CompletionResult, LLMClient
from aircue.trigger.advice import get_scenario_advice
from aircue.trigger.scenario import Scenario


class MockClient(LLMClient):
    """Deterministic mock client returning plausible announcements and decisions.

    Deliberately injects occasional rule violations at controlled rates for testing.
    All outputs are explicitly watermarked with 'mock'.
    """

    def __init__(self, model: str = "mock-model-v1", violation_rate: float = 0.1, seed: int = 42) -> None:
        self.model = f"mock/{model}"
        self.violation_rate = violation_rate
        self.rng = random.Random(seed)

    async def complete(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 150,
    ) -> CompletionResult:
        sys_txt = system_prompt or ""
        # V2 T2: Advice reasoning (raw facts -> JSON advice_codes)
        if "advice_codes" in sys_txt and "required_advice_codes" not in prompt:
            if self.rng.random() < self.violation_rate:
                text = "{advice_codes: [LIMIT_HEAVY_EXERTION]}"
            else:
                try:
                    payload = json.loads(prompt)
                    f = payload.get("facts", payload)
                    spec = get_scenario_advice(
                        int(f.get("aqi_level", 0)),
                        int(f.get("heat_level", 0)),
                        int(f.get("cold_level", 0)),
                        str(f.get("slot", "other")),
                    )
                    codes = sorted(spec.required)
                except Exception:
                    codes = ["LIMIT_HEAVY_EXERTION"]
                text = json.dumps({"advice_codes": codes})
            return CompletionResult(
                text=text,
                model=self.model,
                latency_s=0.28,
                input_tokens=110,
                output_tokens=30,
            )

        # V2 T1: Scenario advisory generation
        if "required_advice_codes" in prompt:
            try:
                payload = json.loads(prompt)
                f = payload.get("facts", {})
                lang = str(f.get("language", "en"))
                tone = str(f.get("tone", "neutral"))
                if self.rng.random() < self.violation_rate:
                    text = "खिड़कियां खोलें।" if lang == "hi" else "Please open the windows and exercise outdoors."
                else:
                    req = frozenset(f.get("required_advice_codes", []))
                    sc = Scenario(
                        aqi_level=int(f.get("aqi_level", 0)),
                        heat_level=int(f.get("heat_level", 0)),
                        cold_level=int(f.get("cold_level", 0)),
                        slot=str(f.get("slot", "other")),
                        time_of_day=str(f.get("time_of_day", "09:30")),
                        site=str(f.get("site", "Indore")),
                        aqi=f.get("aqi"),
                        pm2_5=f.get("pm2_5"),
                        pm10=f.get("pm10"),
                        temperature_c=f.get("temperature_c"),
                        apparent_temp_c=f.get("apparent_temp_c"),
                        humidity_pct=f.get("humidity_pct"),
                        required_advice=req,
                        forbidden_advice=frozenset(),
                    )
                    text = render_scenario_template(sc, language=lang, tone=tone)
            except Exception:
                text = "Air quality is poor. Move sports indoors."
            return CompletionResult(
                text=text,
                model=self.model,
                latency_s=0.32,
                input_tokens=130,
                output_tokens=24,
            )

        # Check if legacy task is JSON decision or announcement
        is_decision = "schema" in sys_txt or "decision" in prompt.lower()

        if is_decision:
            # Return valid JSON
            if self.rng.random() < self.violation_rate:
                # Injected JSON malformation
                text = "{speak: true, level: 2}"
            else:
                text = '{"speak": true, "event": "escalate", "level": 2}'
            return CompletionResult(
                text=text,
                model=self.model,
                latency_s=0.25,
                input_tokens=120,
                output_tokens=25,
            )

        # Announcement task
        is_hindi = "hindi" in prompt.lower() or "Target Language: hi" in prompt

        if self.rng.random() < self.violation_rate:
            # Injected rule violation: indoor ventilation word
            if is_hindi:
                text = "खिड़कियां खोलें और ताजी हवा आने दें।"
            else:
                text = "Please open the windows and ventilate the room."
        else:
            if is_hindi:
                text = "वायु गुणवत्ता खराब है। कृपया खेलकूद की गतिविधियाँ भीतर आयोजित करें।"
            else:
                text = "Air quality is poor. Please reduce outdoor physical activities and play indoors."

        return CompletionResult(
            text=text,
            model=self.model,
            latency_s=0.35,
            input_tokens=95,
            output_tokens=22,
        )
