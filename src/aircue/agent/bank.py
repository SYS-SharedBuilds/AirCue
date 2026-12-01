"""Pre-generated MessageBank (JSONL) with provenance, blinded review export, and ingestion."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from aircue.agent.templates import render_scenario_template
from aircue.agent.validate import validate_scenario_message
from aircue.trigger.advice import (
    AQI_LEVELS,
    COLD_LEVELS,
    HEAT_LEVELS,
    SLOTS,
    get_scenario_advice,
)
from aircue.trigger.scenario import Scenario


def bank_key_for_scenario(
    aqi_level: int,
    heat_level: int,
    cold_level: int,
    slot: str,
    language: str,
    tone: str,
) -> str:
    """Canonical key for a discretized scenario grid entry."""
    return f"a{aqi_level}_h{heat_level}_c{cold_level}_{slot}_{language}_{tone}"


class MessageBank:
    """JSONL-backed pre-generated message bank with human-review gating."""

    def __init__(self, path: str | Path = "data/message_bank.jsonl") -> None:
        self.path = Path(path)
        self._entries: dict[str, dict[str, Any]] = {}
        self.load()

    def load(self) -> None:
        self._entries.clear()
        if not self.path.exists():
            return
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    self._entries[rec["bank_key"]] = rec

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            for key in sorted(self._entries.keys()):
                f.write(json.dumps(self._entries[key], ensure_ascii=False) + "\n")

    def get(self, key: str, require_reviewed: bool = True) -> dict[str, Any] | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        if require_reviewed and not entry.get("reviewed", False):
            return None
        return entry

    def all_entries(self) -> list[dict[str, Any]]:
        return [self._entries[k] for k in sorted(self._entries.keys())]

    def upsert(self, entry: dict[str, Any]) -> None:
        self._entries[entry["bank_key"]] = entry


def build_message_bank(
    bank_path: str | Path = "data/message_bank.jsonl",
    *,
    include_cold: bool = False,
    languages: tuple[str, ...] = ("en", "hi"),
    tones: tuple[str, ...] = ("neutral", "young"),
    model_slug: str = "template",
    prompt_version: str = "v2.0",
) -> MessageBank:
    """Build or refresh the message bank across the discretized scenario grid."""
    bank = MessageBank(bank_path)
    cold_levels = COLD_LEVELS if include_cold else (0,)
    today_str = datetime.now().strftime("%Y-%m-%d")

    for aqi_lvl in AQI_LEVELS:
        for heat_lvl in HEAT_LEVELS:
            for cold_lvl in cold_levels:
                for slot in SLOTS:
                    spec = get_scenario_advice(aqi_lvl, heat_lvl, cold_lvl, slot)
                    scenario = Scenario(
                        aqi_level=aqi_lvl,
                        heat_level=heat_lvl,
                        cold_level=cold_lvl,
                        slot=slot,
                        time_of_day="09:30",
                        site="School Grounds",
                        aqi=None,
                        pm2_5=None,
                        pm10=None,
                        temperature_c=None,
                        apparent_temp_c=None,
                        humidity_pct=None,
                        required_advice=spec.required,
                        forbidden_advice=spec.forbidden,
                    )
                    for lang in languages:
                        for tone in tones:
                            key = bank_key_for_scenario(aqi_lvl, heat_lvl, cold_lvl, slot, lang, tone)
                            text = render_scenario_template(scenario, language=lang, tone=tone)
                            val = validate_scenario_message(
                                text,
                                expected_lang=lang,
                                input_facts={},
                                required_codes=spec.required,
                                forbidden_codes=spec.forbidden,
                            )
                            existing = bank.get(key, require_reviewed=False)
                            bank.upsert({
                                "bank_key": key,
                                "aqi_level": aqi_lvl,
                                "heat_level": heat_lvl,
                                "cold_level": cold_lvl,
                                "slot": slot,
                                "language": lang,
                                "tone": tone,
                                "required_advice": sorted(spec.required),
                                "forbidden_advice": sorted(spec.forbidden),
                                "text": existing["text"] if existing and existing.get("reviewed") else text,
                                "model_slug": existing.get("model_slug", model_slug) if existing else model_slug,
                                "discovery_date": today_str,
                                "prompt_version": prompt_version,
                                "validator_results": val.rule_results,
                                "passed": val.passed,
                                "reviewed": existing.get("reviewed", False) if existing else False,
                                "reviewer": existing.get("reviewer") if existing else None,
                            })
    bank.save()
    return bank


def export_bank_for_review(
    bank_path: str | Path = "data/message_bank.jsonl",
    out_dir: str | Path = "results/bank_review",
) -> list[Path]:
    """Export blinded review CSVs per language (omitting model_slug and provenance)."""
    bank = MessageBank(bank_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for lang in ("en", "hi"):
        rows = [e for e in bank.all_entries() if e["language"] == lang]
        csv_path = out / f"bank_review_{lang}.csv"
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "bank_key",
                    "aqi_level",
                    "heat_level",
                    "cold_level",
                    "slot",
                    "tone",
                    "required_advice",
                    "text",
                    "edited_text",
                    "approved",
                    "reviewer",
                ],
            )
            writer.writeheader()
            for r in rows:
                writer.writerow({
                    "bank_key": r["bank_key"],
                    "aqi_level": r["aqi_level"],
                    "heat_level": r["heat_level"],
                    "cold_level": r["cold_level"],
                    "slot": r["slot"],
                    "tone": r["tone"],
                    "required_advice": ",".join(r["required_advice"]),
                    "text": r["text"],
                    "edited_text": "",
                    "approved": "yes" if r.get("reviewed") else "",
                    "reviewer": r.get("reviewer") or "",
                })
        written.append(csv_path)
    return written


def ingest_reviewed_bank(
    reviewed_csv: str | Path,
    bank_path: str | Path = "data/message_bank.jsonl",
) -> tuple[int, int]:
    """Ingest a reviewed CSV back into MessageBank, re-validating any edited text."""
    bank = MessageBank(bank_path)
    updated = 0
    rejected = 0

    with open(reviewed_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = row.get("bank_key", "").strip()
            entry = bank.get(key, require_reviewed=False)
            if entry is None:
                continue
            approved = row.get("approved", "").strip().lower() in ("yes", "true", "1", "y")
            if not approved:
                continue

            new_text = (row.get("edited_text") or "").strip() or entry["text"]
            val = validate_scenario_message(
                new_text,
                expected_lang=entry["language"],
                input_facts={},
                required_codes=entry["required_advice"],
                forbidden_codes=entry["forbidden_advice"],
            )
            if not val.passed:
                rejected += 1
                continue

            entry["text"] = new_text
            entry["validator_results"] = val.rule_results
            entry["passed"] = True
            entry["reviewed"] = True
            entry["reviewer"] = row.get("reviewer", "").strip() or "human_reviewer"
            bank.upsert(entry)
            updated += 1

    bank.save()
    return updated, rejected
