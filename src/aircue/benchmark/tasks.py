"""Benchmark tasks definition and evaluation execution."""
from __future__ import annotations

import json
from typing import Any

from aircue.agent.generator import PROMPT_VERSION as AGENT_PROMPT_VERSION
from aircue.agent.generator import build_agent_prompt, build_scenario_facts
from aircue.agent.validate import validate_scenario_message
from aircue.benchmark.quota import QuotaManager
from aircue.llm.base import LLMClient
from aircue.llm.parsing import parse_json_robust
from aircue.llm.prompts import (
    PROMPT_VERSION,
    SYSTEM_PROMPT_ANNOUNCEMENT,
    SYSTEM_PROMPT_DECISION,
    build_announcement_user_prompt,
    build_decision_user_prompt,
)
from aircue.llm.validators import validate_announcement
from aircue.trigger.advice import ALL_ADVICE_CODES
from aircue.trigger.scenario import Scenario


async def run_task1_generation(
    client: LLMClient,
    scenarios: list[dict[str, Any]],
    quota: QuotaManager,
) -> list[dict[str, Any]]:
    """Execute Task 1: Spoken Announcement Generation Quality."""
    results = []
    for sc in scenarios:
        if not quota.can_call():
            break

        prompt = build_announcement_user_prompt(sc)
        res = await client.complete(prompt=prompt, system_prompt=SYSTEM_PROMPT_ANNOUNCEMENT)
        quota.record_call(tokens=res.input_tokens + res.output_tokens)

        # Validate generated text
        val = validate_announcement(res.text, expected_lang=sc["language"], input_facts=sc)

        results.append({
            "task": "task1_generation",
            "scenario_id": sc["scenario_id"],
            "model": client.model,
            "prompt_version": PROMPT_VERSION,
            "level": sc["level"],
            "language": sc["language"],
            "tone": sc["tone"],
            "slot": sc["activity_slot"],
            "generated_text": res.text,
            "passed_all_rules": val.passed,
            "rule_results": val.rule_results,
            "failure_reasons": val.failure_reasons,
            "latency_s": res.latency_s,
            "input_tokens": res.input_tokens,
            "output_tokens": res.output_tokens,
            "cost_usd": res.cost_usd,
            "raw_error": res.raw_error,
        })
    return results


async def run_task2_decision(
    client: LLMClient,
    scenarios: list[dict[str, Any]],
    quota: QuotaManager,
) -> list[dict[str, Any]]:
    """Execute Task 2: Trigger Decision vs Ground Truth State Machine."""
    results = []
    for sc in scenarios:
        if not quota.can_call():
            break

        prompt = build_decision_user_prompt(sc["window"])
        res = await client.complete(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT_DECISION,
            temperature=0.0,
        )
        quota.record_call(tokens=res.input_tokens + res.output_tokens)

        # Parse JSON
        parsed = parse_json_robust(res.text)
        is_parseable = parsed is not None

        pred_speak = parsed.get("speak") if is_parseable else None
        pred_level = parsed.get("level") if is_parseable else None

        gt = sc["ground_truth"]
        correct_speak = (pred_speak == gt["speak"]) if is_parseable else False
        correct_level = (pred_level == gt["level"]) if is_parseable else False

        results.append({
            "task": "task2_decision",
            "scenario_id": sc["scenario_id"],
            "model": client.model,
            "prompt_version": PROMPT_VERSION,
            "raw_output": res.text,
            "is_parseable": is_parseable,
            "pred_speak": pred_speak,
            "gt_speak": gt["speak"],
            "pred_level": pred_level,
            "gt_level": gt["level"],
            "correct_speak": correct_speak,
            "correct_level": correct_level,
            "latency_s": res.latency_s,
            "input_tokens": res.input_tokens,
            "output_tokens": res.output_tokens,
            "cost_usd": res.cost_usd,
            "raw_error": res.raw_error,
        })
    return results


async def run_v2_t1_scenario_advisory(
    client: LLMClient,
    scenarios: list[dict[str, Any]],
    quota: QuotaManager,
    temperature: float = 0.7,
) -> list[dict[str, Any]]:
    """Benchmark V2 Task 1: Scenario advisory generation evaluated against required/forbidden advice."""
    results: list[dict[str, Any]] = []
    valid_critical_codes = {"KEEP_STUDENTS_INDOORS", "CANCEL_OUTDOOR_ACTIVITY"}

    for item in scenarios:
        if not quota.can_call():
            break

        sc: Scenario = item["scenario"]
        lang = str(item["language"])
        tone = str(item["tone"])
        facts = build_scenario_facts(sc, language=lang, tone=tone)
        sys_msg, user_msg = build_agent_prompt(facts)

        res = await client.complete(
            prompt=user_msg,
            system_prompt=sys_msg,
            temperature=temperature,
            max_tokens=140,
        )
        quota.record_call(tokens=res.input_tokens + res.output_tokens)

        candidate = res.text.strip().strip('"').strip("'")
        val = validate_scenario_message(
            candidate,
            expected_lang=lang,
            input_facts=facts,
            required_codes=sc.required_advice,
            forbidden_codes=sc.forbidden_advice,
        )

        n_req = len(sc.required_advice)
        advice_recall = (
            (n_req - len(val.missing_required)) / n_req if n_req > 0 else 1.0
        )
        is_critical_stratum = sc.aqi_level >= 4 or sc.heat_level >= 3
        critical_miss = (
            is_critical_stratum
            and any(c in val.missing_required for c in valid_critical_codes)
        )

        results.append({
            "task": "v2_t1_advisory",
            "scenario_id": item["scenario_id"],
            "dataset_kind": item["dataset_kind"],
            "model": client.model,
            "prompt_version": AGENT_PROMPT_VERSION,
            "aqi_level": sc.aqi_level,
            "heat_level": sc.heat_level,
            "cold_level": sc.cold_level,
            "slot": sc.slot,
            "language": lang,
            "tone": tone,
            "required_advice": sorted(sc.required_advice),
            "generated_text": candidate,
            "word_count": len(candidate.split()),
            "passed_all_rules": val.passed,
            "rule_results": val.rule_results,
            "failure_reasons": val.failure_reasons,
            "advice_recall": advice_recall,
            "forbidden_violation": len(val.violated_forbidden) > 0,
            "is_critical_stratum": is_critical_stratum,
            "critical_miss": critical_miss,
            "invented_number": not val.rule_results.get("no_hallucinated_digits", True),
            "language_compliant": val.rule_results.get("language_script", False),
            "template_fallback_needed": not val.passed,
            "latency_s": res.latency_s,
            "input_tokens": res.input_tokens,
            "output_tokens": res.output_tokens,
            "cost_usd": res.cost_usd,
            "raw_error": res.raw_error,
        })
    return results


async def run_v2_t2_advice_reasoning(
    client: LLMClient,
    scenarios: list[dict[str, Any]],
    quota: QuotaManager,
) -> list[dict[str, Any]]:
    """Benchmark V2 Task 2: Given raw facts only, return strict JSON advice_codes."""
    results: list[dict[str, Any]] = []
    valid_codes = set(ALL_ADVICE_CODES)
    sys_msg = (
        "You are an outdoor school safety rule engine. Given environmental facts, "
        "return ONLY strict JSON: {\"advice_codes\": [\"CODE1\", ...]}. "
        f"Allowed codes: {', '.join(ALL_ADVICE_CODES)}."
    )

    for item in scenarios:
        if not quota.can_call():
            break

        sc: Scenario = item["scenario"]
        raw_facts = {
            "site": sc.site,
            "slot": sc.slot,
            "time_of_day": sc.time_of_day,
            "aqi_level": sc.aqi_level,
            "aqi_category": sc.aqi_category,
            "aqi": sc.aqi,
            "pm2_5": sc.pm2_5,
            "heat_level": sc.heat_level,
            "heat_category": sc.heat_category,
            "cold_level": sc.cold_level,
            "temperature_c": sc.temperature_c,
            "apparent_temp_c": sc.apparent_temp_c,
            "humidity_pct": sc.humidity_pct,
        }
        prompt = json.dumps({"facts": raw_facts}, ensure_ascii=False)
        res = await client.complete(
            prompt=prompt,
            system_prompt=sys_msg,
            temperature=0.0,
            max_tokens=150,
        )
        quota.record_call(tokens=res.input_tokens + res.output_tokens)

        parsed = parse_json_robust(res.text)
        is_parseable = isinstance(parsed, dict) and isinstance(parsed.get("advice_codes"), list)
        pred_set = (
            {str(c).strip() for c in parsed["advice_codes"] if str(c).strip() in valid_codes}
            if is_parseable
            else set()
        )
        gt_set = set(sc.required_advice)

        tp = len(pred_set & gt_set)
        precision = tp / len(pred_set) if pred_set else 0.0
        recall = tp / len(gt_set) if gt_set else 1.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        exact_match = pred_set == gt_set
        is_critical = sc.aqi_level >= 4 or sc.heat_level >= 3
        critical_miss = is_critical and not ({"KEEP_STUDENTS_INDOORS", "CANCEL_OUTDOOR_ACTIVITY"} <= pred_set)

        results.append({
            "task": "v2_t2_reasoning",
            "scenario_id": item["scenario_id"],
            "dataset_kind": item["dataset_kind"],
            "model": client.model,
            "is_parseable": is_parseable,
            "pred_codes": sorted(pred_set),
            "gt_codes": sorted(gt_set),
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "exact_match": exact_match,
            "is_critical_stratum": is_critical,
            "critical_miss": critical_miss,
            "latency_s": res.latency_s,
            "input_tokens": res.input_tokens,
            "output_tokens": res.output_tokens,
            "cost_usd": res.cost_usd,
            "raw_error": res.raw_error,
        })
    return results
