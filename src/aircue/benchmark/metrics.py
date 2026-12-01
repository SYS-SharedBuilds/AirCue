"""Statistical metrics, confusion matrix, and performance aggregation."""
from __future__ import annotations

from typing import Any

import numpy as np


def compute_metrics(raw_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute aggregate statistical performance metrics per model and task."""
    models = sorted(list({r["model"] for r in raw_results}))
    summary: dict[str, Any] = {}

    for m in models:
        m_results = [r for r in raw_results if r["model"] == m]
        t1_rows = [r for r in m_results if r.get("task") == "task1_generation"]
        t2_rows = [r for r in m_results if r.get("task") == "task2_decision"]

        m_summary: dict[str, Any] = {}

        # Task 1 Metrics
        if t1_rows:
            n_t1 = len(t1_rows)
            pass_count = sum(1 for r in t1_rows if r.get("passed_all_rules"))
            latencies = [r.get("latency_s", 0.0) for r in t1_rows]

            # Rule violation breakdown
            violations: dict[str, int] = {}
            for r in t1_rows:
                for reason in r.get("failure_reasons", []):
                    violations[reason] = violations.get(reason, 0) + 1

            m_summary["task1"] = {
                "total": n_t1,
                "overall_pass_rate": pass_count / n_t1 if n_t1 > 0 else 0.0,
                "p50_latency_s": float(np.percentile(latencies, 50)) if latencies else 0.0,
                "p95_latency_s": float(np.percentile(latencies, 95)) if latencies else 0.0,
                "violations": violations,
            }

        # Task 2 Metrics
        if t2_rows:
            n_t2 = len(t2_rows)
            parse_count = sum(1 for r in t2_rows if r.get("is_parseable"))
            speak_correct = sum(1 for r in t2_rows if r.get("correct_speak"))
            level_correct = sum(1 for r in t2_rows if r.get("correct_level"))
            latencies2 = [r.get("latency_s", 0.0) for r in t2_rows]

            m_summary["task2"] = {
                "total": n_t2,
                "json_parse_rate": parse_count / n_t2 if n_t2 > 0 else 0.0,
                "speak_accuracy": speak_correct / n_t2 if n_t2 > 0 else 0.0,
                "level_accuracy": level_correct / n_t2 if n_t2 > 0 else 0.0,
                "p50_latency_s": float(np.percentile(latencies2, 50)) if latencies2 else 0.0,
                "p95_latency_s": float(np.percentile(latencies2, 95)) if latencies2 else 0.0,
            }

        # Task 3: Latency & Speaker Blocking Risk (< 2.0s budget)
        all_lats = [r.get("latency_s", 0.0) for r in m_results]
        blocking_risk = (
            sum(1 for lat_val in all_lats if lat_val > 2.0) / len(all_lats) if all_lats else 0.0
        )
        m_summary["task3_reliability"] = {
            "total_calls": len(m_results),
            "speaker_blocking_risk_pct": blocking_risk * 100.0,
            "overall_p95_latency_s": float(np.percentile(all_lats, 95)) if all_lats else 0.0,
            "total_cost_usd": sum(r.get("cost_usd", 0.0) for r in m_results),
        }

        summary[m] = m_summary

    return summary


def bootstrap_ci(values: list[float], n_boot: int = 500, seed: int = 42) -> tuple[float, float]:
    """Compute 95% bootstrap confidence interval for the mean of `values`."""
    if not values:
        return (0.0, 0.0)
    if len(values) == 1:
        return (float(values[0]), float(values[0]))
    rng = np.random.default_rng(seed)
    arr = np.asarray(values, dtype=float)
    means = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        sample = rng.choice(arr, size=len(arr), replace=True)
        means[i] = float(np.mean(sample))
    return (round(float(np.percentile(means, 2.5)), 4), round(float(np.percentile(means, 97.5)), 4))


def _summarize_v2_t1(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {}
    pass_flags = [1.0 if r.get("passed_all_rules") else 0.0 for r in rows]
    recalls = [float(r.get("advice_recall", 0.0)) for r in rows]
    latencies = [float(r.get("latency_s", 0.0)) for r in rows]
    word_counts = [int(r.get("word_count", 0)) for r in rows]
    texts = [str(r.get("generated_text", "")).strip() for r in rows]
    crit_rows = [r for r in rows if r.get("is_critical_stratum")]

    return {
        "total": n,
        "overall_pass_rate": round(sum(pass_flags) / n, 4),
        "pass_rate_ci95": bootstrap_ci(pass_flags),
        "advice_coverage_recall": round(sum(recalls) / n, 4),
        "forbidden_violation_rate": round(sum(1 for r in rows if r.get("forbidden_violation")) / n, 4),
        "critical_miss_rate": round(
            sum(1 for r in crit_rows if r.get("critical_miss")) / len(crit_rows), 4
        ) if crit_rows else 0.0,
        "invented_number_rate": round(sum(1 for r in rows if r.get("invented_number")) / n, 4),
        "language_compliance_rate": round(sum(1 for r in rows if r.get("language_compliant")) / n, 4),
        "template_fallback_rate": round(sum(1 for r in rows if r.get("template_fallback_needed")) / n, 4),
        "distinct_output_ratio": round(len(set(texts)) / n, 4),
        "word_count_mean": round(float(np.mean(word_counts)), 2),
        "word_count_p95": round(float(np.percentile(word_counts, 95)), 2),
        "p50_latency_s": round(float(np.percentile(latencies, 50)), 4),
        "p95_latency_s": round(float(np.percentile(latencies, 95)), 4),
        "total_tokens": sum(int(r.get("input_tokens", 0)) + int(r.get("output_tokens", 0)) for r in rows),
        "total_cost_usd": round(sum(float(r.get("cost_usd", 0.0)) for r in rows), 6),
    }


def _summarize_v2_t2(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {}
    crit_rows = [r for r in rows if r.get("is_critical_stratum")]
    latencies = [float(r.get("latency_s", 0.0)) for r in rows]
    return {
        "total": n,
        "json_parse_rate": round(sum(1 for r in rows if r.get("is_parseable")) / n, 4),
        "precision": round(sum(float(r.get("precision", 0.0)) for r in rows) / n, 4),
        "recall": round(sum(float(r.get("recall", 0.0)) for r in rows) / n, 4),
        "f1": round(sum(float(r.get("f1", 0.0)) for r in rows) / n, 4),
        "exact_match_rate": round(sum(1 for r in rows if r.get("exact_match")) / n, 4),
        "critical_miss_rate": round(
            sum(1 for r in crit_rows if r.get("critical_miss")) / len(crit_rows), 4
        ) if crit_rows else 0.0,
        "p50_latency_s": round(float(np.percentile(latencies, 50)), 4),
        "p95_latency_s": round(float(np.percentile(latencies, 95)), 4),
    }


def compute_v2_metrics(raw_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Benchmark V2 metrics per model, stratified by dataset_kind (measured_station vs model_cams)."""
    models = sorted({r["model"] for r in raw_results})
    summary: dict[str, Any] = {}

    for m in models:
        m_rows = [r for r in raw_results if r["model"] == m]
        t1_rows = [r for r in m_rows if r.get("task") == "v2_t1_advisory"]
        t2_rows = [r for r in m_rows if r.get("task") == "v2_t2_reasoning"]
        all_lats = [float(r.get("latency_s", 0.0)) for r in m_rows]
        errors = sum(1 for r in m_rows if r.get("raw_error"))

        strata_t1: dict[str, Any] = {}
        for kind in ("measured_station", "model_cams"):
            sub = [r for r in t1_rows if r.get("dataset_kind") == kind]
            if sub:
                strata_t1[kind] = _summarize_v2_t1(sub)

        summary[m] = {
            "t1_advisory": _summarize_v2_t1(t1_rows),
            "t1_by_dataset_kind": strata_t1,
            "t2_reasoning": _summarize_v2_t2(t2_rows),
            "t3_reliability": {
                "total_calls": len(m_rows),
                "error_rate": round(errors / len(m_rows), 4) if m_rows else 0.0,
                "p50_latency_s": round(float(np.percentile(all_lats, 50)), 4) if all_lats else 0.0,
                "p95_latency_s": round(float(np.percentile(all_lats, 95)), 4) if all_lats else 0.0,
                "speaker_blocking_risk_pct": round(
                    (sum(1 for x in all_lats if x > 2.0) / len(all_lats)) * 100.0, 2
                ) if all_lats else 0.0,
                "total_cost_usd": round(sum(float(r.get("cost_usd", 0.0)) for r in m_rows), 6),
            },
        }
    return summary


def select_winner(v2_metrics: dict[str, Any], latency_budget_s: float = 2.0) -> dict[str, Any] | None:
    """Select the best model by T1 advice-coverage pass rate under the latency budget."""
    candidates: list[tuple[str, float, float, float]] = []
    for model, m_data in v2_metrics.items():
        t1 = m_data.get("t1_advisory", {})
        t3 = m_data.get("t3_reliability", {})
        if not t1:
            continue
        p95 = float(t3.get("p95_latency_s", 999.0))
        pass_rate = float(t1.get("overall_pass_rate", 0.0))
        cov = float(t1.get("advice_coverage_recall", 0.0))
        if p95 <= latency_budget_s:
            candidates.append((model, pass_rate, cov, -p95))

    if not candidates:
        # Fallback: pick highest pass rate overall if none meet strict budget
        for model, m_data in v2_metrics.items():
            t1 = m_data.get("t1_advisory", {})
            t3 = m_data.get("t3_reliability", {})
            if t1:
                candidates.append((
                    model,
                    float(t1.get("overall_pass_rate", 0.0)),
                    float(t1.get("advice_coverage_recall", 0.0)),
                    -float(t3.get("p95_latency_s", 999.0)),
                ))
        within_budget = False
    else:
        within_budget = True

    if not candidates:
        return None

    candidates.sort(key=lambda x: (x[1], x[2], x[3]), reverse=True)
    best_model, best_pass, best_cov, neg_p95 = candidates[0]
    return {
        "model": best_model,
        "overall_pass_rate": best_pass,
        "advice_coverage_recall": best_cov,
        "p95_latency_s": -neg_p95,
        "within_latency_budget": within_budget,
        "latency_budget_s": latency_budget_s,
    }
