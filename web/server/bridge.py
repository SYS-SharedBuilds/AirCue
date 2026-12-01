"""Bridge script providing JSON API support to Node.js backend."""
from __future__ import annotations

import asyncio
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from dotenv import load_dotenv
from gtts import gTTS

from aircue.data.store import load_latest_snapshot
from aircue.llm.dataset_agent import answer_dataset_chat
from aircue.llm.openrouter import OpenRouterClient
from aircue.llm.parsing import parse_json_robust
from aircue.llm.prompts import (
    SYSTEM_PROMPT_ANNOUNCEMENT,
    SYSTEM_PROMPT_DECISION,
    build_announcement_user_prompt,
    build_decision_user_prompt,
)
from aircue.llm.validators import validate_announcement
from aircue.messages.builder import build_message
from aircue.trigger.aqi import aqi_to_category_cpcb
from aircue.trigger.engine import Event

load_dotenv()


def handle_locations() -> dict[str, Any]:
    df = load_latest_snapshot()
    locs = []
    grouped = df.groupby("location").first().reset_index()
    for _, row in grouped.iterrows():
        locs.append({
            "name": row["location"],
            "lat": row.get("lat"),
            "lon": row.get("lon"),
            "dataset_kind": row.get("dataset_kind", "model_cams"),
            "provider": row.get("provider", "open_meteo"),
        })
    return {"locations": sorted(locs, key=lambda x: x["name"])}


def handle_telemetry(location: str, limit: int = 150) -> dict[str, Any]:
    df = load_latest_snapshot()
    subset = df[df["location"] == location].copy()
    if subset.empty:
        return {"error": f"Location {location} not found", "records": []}
    subset["dt"] = pd.to_datetime(subset["timestamp"])
    subset = subset.sort_values(by="dt")
    records = []
    for _, r in subset.tail(limit).iterrows():
        records.append({
            "timestamp": str(r["timestamp"]),
            "dt": r["dt"].strftime("%Y-%m-%d %H:%M"),
            "pm2_5": float(r["pm2_5"]) if pd.notna(r.get("pm2_5")) else None,
            "pm10": float(r["pm10"]) if pd.notna(r.get("pm10")) else None,
            "cpcb_aqi": float(r["cpcb_aqi"]) if pd.notna(r.get("cpcb_aqi")) else None,
            "cpcb_category": str(r.get("cpcb_category", "")),
        })
    stats = {
        "mean_pm25": round(float(subset["pm2_5"].mean()), 1) if not subset["pm2_5"].isna().all() else None,
        "mean_aqi": round(float(subset["cpcb_aqi"].mean()), 1) if not subset["cpcb_aqi"].isna().all() else None,
        "max_aqi": round(float(subset["cpcb_aqi"].max()), 1) if not subset["cpcb_aqi"].isna().all() else None,
        "total_rows": len(subset),
        "dataset_kind": subset["dataset_kind"].iloc[0] if "dataset_kind" in subset.columns else "model_cams",
    }
    return {"location": location, "stats": stats, "records": records}


async def handle_generate_announcement(data: dict[str, Any]) -> dict[str, Any]:
    model = data.get("model", "deepseek/deepseek-chat")
    api_key = data.get("api_key") or os.environ.get("OPENROUTER_API_KEY", "")
    level = int(data.get("level", 2))
    aqi_val = float(data.get("aqi", 220))
    pm25_val = float(data.get("pm25", 95.0))
    slot = data.get("slot", "Sports PT")
    language = data.get("language", "hi")
    site = data.get("site", "School Campus Ground, Indore")
    temperature = float(data.get("temperature", 0.7))

    facts = {
        "level": level,
        "category": aqi_to_category_cpcb(aqi_val),
        "aqi": aqi_val,
        "pm25": pm25_val,
        "site": site,
        "activity_slot": slot,
        "language": language,
        "tone": "authoritative and polite",
    }

    client = OpenRouterClient(model=model, api_key=api_key)
    prompt = build_announcement_user_prompt(facts)
    res = await client.complete(
        prompt,
        system_prompt=SYSTEM_PROMPT_ANNOUNCEMENT,
        temperature=temperature,
        max_tokens=250,
    )

    if res.raw_error:
        return {"error": res.raw_error, "model": model}

    val = validate_announcement(res.text, expected_lang=language, input_facts=facts)
    clean_text = res.text.strip()

    # Generate audio base64 using gTTS for playback in web app
    audio_base64 = None
    try:
        import base64
        tts = gTTS(text=clean_text, lang=language)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        audio_base64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        audio_base64 = None

    return {
        "model": model,
        "latency_s": round(res.latency_s, 2),
        "raw_text": res.text,
        "clean_text": clean_text,
        "facts": facts,
        "validation": {
            "passed": val.passed,
            "rules": val.rule_results,
            "failures": val.failure_reasons,
        },
        "audio_base64": audio_base64,
    }


async def handle_generate_decision(data: dict[str, Any]) -> dict[str, Any]:
    model = data.get("model", "deepseek/deepseek-chat")
    api_key = data.get("api_key") or os.environ.get("OPENROUTER_API_KEY", "")
    history = data.get("history", [])
    current_state = data.get("current_state", {"level": 0, "minutes_since_last": 120})

    client = OpenRouterClient(model=model, api_key=api_key)
    prompt = build_decision_user_prompt(history, current_state)
    res = await client.complete(
        prompt,
        system_prompt=SYSTEM_PROMPT_DECISION,
        temperature=0.0,
        max_tokens=200,
    )

    if res.raw_error:
        return {"error": res.raw_error, "model": model}

    parsed = parse_json_robust(res.text)
    return {
        "model": model,
        "latency_s": round(res.latency_s, 2),
        "raw_text": res.text,
        "parsed": parsed,
    }


async def handle_chat_conversational(data: dict[str, Any]) -> dict[str, Any]:
    messages = data.get("messages", [])
    model = data.get("model", "deepseek/deepseek-chat")
    api_key = data.get("api_key") or os.environ.get("OPENROUTER_API_KEY", "")
    temperature = float(data.get("temperature", 0.5))

    return await answer_dataset_chat(
        messages=messages,
        model=model,
        api_key=api_key,
        temperature=temperature,
    )


def handle_clip_preview(data: dict[str, Any]) -> dict[str, Any]:
    level = int(data.get("level", 2))
    kind = data.get("kind", "escalate")
    language = data.get("language", "hi")
    slot = data.get("slot")
    aqi_val = float(data.get("aqi", 220))

    ev = Event(kind=kind, level=level, timestamp=0.0, aqi=aqi_val)
    msg = build_message(ev, language=language, slot=slot if slot != "general" else None)

    clip_file = Path("clips") / f"{msg.clip_id}.wav"
    exists = clip_file.exists()

    return {
        "clip_id": msg.clip_id,
        "text": msg.text,
        "language": language,
        "level": level,
        "kind": kind,
        "slot": slot,
        "exists": exists,
        "clip_url": f"/clips/{msg.clip_id}.wav" if exists else None,
    }


def _config_path() -> Path:
    return Path("configs/aircue.yaml")


def handle_get_config() -> dict[str, Any]:
    path = _config_path()
    if not path.exists():
        return {"error": "configs/aircue.yaml not found"}
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    return {"config": cfg}


def handle_save_config(data: dict[str, Any]) -> dict[str, Any]:
    path = _config_path()
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    def deep_merge(dst: dict[str, Any], src: dict[str, Any]) -> dict[str, Any]:
        for k, v in src.items():
            if isinstance(v, dict) and isinstance(dst.get(k), dict):
                deep_merge(dst[k], v)
            else:
                dst[k] = v
        return dst

    updates = data.get("config", data)
    if isinstance(updates, dict):
        deep_merge(cfg, updates)
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True)
    return {"ok": True, "config": cfg}


def handle_get_bank(data: dict[str, Any]) -> dict[str, Any]:
    bank_path = Path("data/message_bank.jsonl")
    if not bank_path.exists():
        return {"items": [], "summary": {"total": 0, "reviewed": 0, "pending": 0}}

    items: list[dict[str, Any]] = []
    reviewed_count = 0
    with open(bank_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("reviewed"):
                reviewed_count += 1
            clip_file = Path("clips") / f"{row.get('bank_key', '')}.wav"
            row["clip_exists"] = clip_file.exists()
            row["clip_url"] = f"/clips/{row['bank_key']}.wav" if clip_file.exists() else None
            items.append(row)

    total = len(items)
    summary = {"total": total, "reviewed": reviewed_count, "pending": total - reviewed_count}

    filt = data.get("filter", "all")
    slot_f = data.get("slot")
    lang_f = data.get("language")
    limit = int(data.get("limit", 40))

    filtered = []
    for row in items:
        if filt == "pending" and row.get("reviewed"):
            continue
        if filt == "reviewed" and not row.get("reviewed"):
            continue
        if slot_f and row.get("slot") != slot_f:
            continue
        if lang_f and row.get("language") != lang_f:
            continue
        filtered.append(row)

    return {"items": filtered[:limit], "total_matching": len(filtered), "summary": summary}


def handle_review_bank(data: dict[str, Any]) -> dict[str, Any]:
    bank_path = Path("data/message_bank.jsonl")
    bank_key = data.get("bank_key")
    reviewed = bool(data.get("reviewed", True))
    reviewer = data.get("reviewer", "school_staff")
    new_text = data.get("text")

    if not bank_key or not bank_path.exists():
        return {"error": "Missing bank_key or bank file"}

    rows: list[dict[str, Any]] = []
    updated = None
    with open(bank_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("bank_key") == bank_key:
                row["reviewed"] = reviewed
                row["reviewer"] = reviewer if reviewed else None
                if isinstance(new_text, str) and new_text.strip():
                    row["text"] = new_text.strip()
                updated = row
            rows.append(row)

    if updated is None:
        return {"error": f"bank_key {bank_key} not found"}

    with open(bank_path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {"ok": True, "item": updated}


def handle_get_timeline(data: dict[str, Any]) -> dict[str, Any]:
    ann_path = Path("results/announcements.jsonl")
    if not ann_path.exists():
        return {"events": [], "stats": {"total": 0, "spoken": 0, "suppressed": 0, "max_aqi": 0}}

    events: list[dict[str, Any]] = []
    spoken_count = 0
    suppressed_count = 0
    max_aqi = 0.0

    with open(ann_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("spoken"):
                spoken_count += 1
            if row.get("suppressed"):
                suppressed_count += 1
            aqi_val = float(row.get("aqi") or 0.0)
            if aqi_val > max_aqi:
                max_aqi = aqi_val
            clip_id = row.get("clip_id")
            clip_file = Path("clips") / f"{clip_id}.wav" if clip_id else None
            row["clip_exists"] = bool(clip_file and clip_file.exists())
            row["clip_url"] = f"/clips/{clip_id}.wav" if row["clip_exists"] else None
            events.append(row)

    # Newest first
    events.reverse()
    limit = int(data.get("limit", 100))
    return {
        "events": events[:limit],
        "stats": {
            "total": len(events),
            "spoken": spoken_count,
            "suppressed": suppressed_count,
            "max_aqi": round(max_aqi, 1),
        },
    }


def handle_get_benchmark() -> dict[str, Any]:
    raw_path = Path("results/raw/latest_run.jsonl")
    quota_path = Path("results/quota.json")
    summary_path = Path("results/report/summary.md")

    quota = {}
    if quota_path.exists():
        with open(quota_path, encoding="utf-8") as f:
            quota = json.load(f)

    summary_md = summary_path.read_text(encoding="utf-8") if summary_path.exists() else ""

    rows: list[dict[str, Any]] = []
    if raw_path.exists():
        with open(raw_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))

    by_model: dict[str, dict[str, Any]] = {}
    for r in rows:
        m = r.get("model", "unknown")
        entry = by_model.setdefault(
            m,
            {
                "model": m,
                "t1_total": 0,
                "t1_passed": 0,
                "t2_total": 0,
                "t2_speak_ok": 0,
                "t2_level_ok": 0,
                "latencies": [],
                "errors": 0,
            },
        )
        task = r.get("task", "")
        if r.get("raw_error"):
            entry["errors"] += 1
        if r.get("latency_s") is not None:
            entry["latencies"].append(float(r["latency_s"]))
        if task == "task1_generation":
            entry["t1_total"] += 1
            if r.get("passed_all_rules"):
                entry["t1_passed"] += 1
        elif task == "task2_decision":
            entry["t2_total"] += 1
            if r.get("speak_correct"):
                entry["t2_speak_ok"] += 1
            if r.get("level_correct"):
                entry["t2_level_ok"] += 1

    leaderboard = []
    for m, e in by_model.items():
        lats = sorted(e["latencies"])
        p50 = round(lats[len(lats) // 2], 2) if lats else 0.0
        p95 = round(lats[min(len(lats) - 1, int(len(lats) * 0.95))], 2) if lats else 0.0
        blocking = round(sum(1 for x in lats if x > 2.0) / len(lats) * 100.0, 1) if lats else 0.0
        leaderboard.append({
            "model": m,
            "t1_pass_rate": round(e["t1_passed"] / e["t1_total"] * 100.0, 1) if e["t1_total"] else 0.0,
            "t2_speak_acc": round(e["t2_speak_ok"] / e["t2_total"] * 100.0, 1) if e["t2_total"] else 0.0,
            "t2_level_acc": round(e["t2_level_ok"] / e["t2_total"] * 100.0, 1) if e["t2_total"] else 0.0,
            "p50_latency_s": p50,
            "p95_latency_s": p95,
            "blocking_risk_pct": blocking,
            "total_runs": e["t1_total"] + e["t2_total"],
            "errors": e["errors"],
        })

    return {
        "leaderboard": leaderboard,
        "total_records": len(rows),
        "samples": rows[:10],
        "quota": quota,
        "summary_md": summary_md,
    }


def handle_run_benchmark(data: dict[str, Any]) -> dict[str, Any]:
    use_mock = bool(data.get("mock", True))
    cmd = [sys.executable, "-m", "aircue.cli", "benchmark"]
    if use_mock:
        cmd.append("--mock")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    res = handle_get_benchmark()
    res["run_exit_code"] = proc.returncode
    res["run_stdout"] = proc.stdout[-500:] if proc.stdout else ""
    return res


def handle_get_diagnostics() -> dict[str, Any]:
    from aircue.audio.voicestudio import VoiceStudioClient

    cfg_res = handle_get_config().get("config", {})
    vs_cfg = cfg_res.get("tts", {}).get("voicestudio", {})
    vs_client = VoiceStudioClient(
        base_url=vs_cfg.get("base_url", "http://127.0.0.1:3900"),
        model=vs_cfg.get("model", "omnivoice"),
        voice=vs_cfg.get("voice", "default"),
    )
    vs_status = vs_client.check_health()

    snap_meta_path = Path("data/snapshots/aqi_snapshot_2026-11-30.json")
    snap_meta = {}
    if snap_meta_path.exists():
        with open(snap_meta_path, encoding="utf-8") as f:
            snap_meta = json.load(f)

    manifest_path = Path("clips/manifest.json")
    manifest_info = {}
    if manifest_path.exists():
        with open(manifest_path, encoding="utf-8") as f:
            m = json.load(f)
            manifest_info = {"backend": m.get("backend"), "total_clips": m.get("total_clips", 0)}

    bank_summary = handle_get_bank({"limit": 1}).get("summary", {})

    return {
        "site": cfg_res.get("site", {}),
        "audio_backend": cfg_res.get("audio", {}).get("backend", "beep"),
        "agent_mode": cfg_res.get("agent", {}).get("mode", "bank"),
        "has_openrouter_key": bool(os.environ.get("OPENROUTER_API_KEY")),
        "has_openaq_key": bool(os.environ.get("OPENAQ_API_KEY")),
        "voicestudio": {
            "reachable": vs_status.reachable,
            "base_url": vs_status.base_url,
            "service_version": vs_status.service_version,
            "models": vs_status.models,
            "voices": vs_status.voices,
            "error": vs_status.error,
        },
        "snapshot": {
            "filename": snap_meta.get("csv_filename"),
            "row_count": snap_meta.get("row_count", 0),
            "min_timestamp": snap_meta.get("min_timestamp"),
            "max_timestamp": snap_meta.get("max_timestamp"),
            "locations_count": len(snap_meta.get("locations", [])),
        },
        "clips": manifest_info,
        "message_bank": bank_summary,
    }


def main() -> None:
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No action specified"}))
        return

    action = sys.argv[1]
    raw_payload = sys.argv[2] if len(sys.argv) > 2 else "{}"
    try:
        payload = json.loads(raw_payload)
    except Exception:
        payload = {}

    if action == "locations":
        print(json.dumps(handle_locations()))
    elif action == "telemetry":
        loc = payload.get("location", "Indore")
        limit = int(payload.get("limit", 150))
        print(json.dumps(handle_telemetry(loc, limit)))
    elif action == "generate_announcement":
        res = asyncio.run(handle_generate_announcement(payload))
        print(json.dumps(res))
    elif action == "chat_conversational":
        res = asyncio.run(handle_chat_conversational(payload))
        print(json.dumps(res))
    elif action == "generate_decision":
        res = asyncio.run(handle_generate_decision(payload))
        print(json.dumps(res))
    elif action == "clip_preview":
        print(json.dumps(handle_clip_preview(payload)))
    elif action == "get_config":
        print(json.dumps(handle_get_config()))
    elif action == "save_config":
        print(json.dumps(handle_save_config(payload)))
    elif action == "get_bank":
        print(json.dumps(handle_get_bank(payload)))
    elif action == "review_bank":
        print(json.dumps(handle_review_bank(payload)))
    elif action == "get_timeline":
        print(json.dumps(handle_get_timeline(payload)))
    elif action == "get_benchmark":
        print(json.dumps(handle_get_benchmark()))
    elif action == "run_benchmark":
        print(json.dumps(handle_run_benchmark(payload)))
    elif action == "get_diagnostics":
        print(json.dumps(handle_get_diagnostics()))
    elif action == "status":
        quota_path = Path("results/quota.json")
        quota = {}
        if quota_path.exists():
            with open(quota_path) as f:
                quota = json.load(f)
        print(json.dumps({
            "status": "online",
            "has_openrouter_key": bool(os.environ.get("OPENROUTER_API_KEY")),
            "has_openaq_key": bool(os.environ.get("OPENAQ_API_KEY")),
            "quota": quota,
        }))
    else:
        print(json.dumps({"error": f"Unknown action: {action}"}))


if __name__ == "__main__":
    main()
