"""Blinded human evaluation rating sheet generator for Benchmark V2 T1 outputs."""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path
from typing import Any


def generate_t1_rating_sheets(
    raw_log_path: str | Path = "results/raw/latest_v2_run.jsonl",
    out_dir: str | Path = "results/human_eval",
    seed: int = 42,
) -> list[Path]:
    """Generate blinded English and Hindi rating sheets for T1 scenario advisories."""
    raw_path = Path(raw_log_path)
    if not raw_path.exists():
        raise FileNotFoundError(f"Benchmark V2 log not found: {raw_log_path}")

    rows: list[dict[str, Any]] = []
    with open(raw_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                if rec.get("task") == "v2_t1_advisory":
                    rows.append(rec)

    rng = random.Random(seed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for lang in ("en", "hi"):
        lang_rows = [r for r in rows if r.get("language") == lang]
        rng.shuffle(lang_rows)
        csv_path = out / f"t1_rating_sheet_{lang}.csv"
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "blind_id",
                    "aqi_level",
                    "heat_level",
                    "slot",
                    "required_advice",
                    "generated_text",
                    "clarity_1_to_5",
                    "politeness_1_to_5",
                    "actionability_1_to_5",
                    "correctness_of_advice_1_to_5",
                    "naturalness_1_to_5",
                    "age_appropriateness_1_to_5",
                    "reviewer_notes",
                ],
            )
            writer.writeheader()
            for idx, r in enumerate(lang_rows, 1):
                writer.writerow({
                    "blind_id": f"{lang}_{idx:04d}",
                    "aqi_level": r.get("aqi_level"),
                    "heat_level": r.get("heat_level"),
                    "slot": r.get("slot"),
                    "required_advice": ",".join(r.get("required_advice", [])),
                    "generated_text": r.get("generated_text", ""),
                    "clarity_1_to_5": "",
                    "politeness_1_to_5": "",
                    "actionability_1_to_5": "",
                    "correctness_of_advice_1_to_5": "",
                    "naturalness_1_to_5": "",
                    "age_appropriateness_1_to_5": "",
                    "reviewer_notes": "",
                })
        written.append(csv_path)

    return written
