"""Pre-rendered audio clip generation, PA post-processing, and manifest management."""
from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from aircue.agent.bank import MessageBank
from aircue.audio.postprocess import postprocess_wav_for_pa
from aircue.audio.tts import synthesize_with_fallback
from aircue.audio.voicestudio import VoiceStudioClient
from aircue.messages.builder import build_message
from aircue.trigger.engine import Event


def plan_voice_rerender(
    bank_path: str | Path = "data/message_bank.jsonl",
    require_reviewed: bool = True,
    est_seconds_per_clip: float = 1.5,
) -> dict[str, Any]:
    """Compute the re-render plan (clip count and estimated duration) for a voice switch."""
    p = Path(bank_path)
    if not p.exists():
        return {"clip_count": 0, "estimated_seconds": 0.0, "bank_keys": []}
    bank = MessageBank(p)
    keys = [
        e["bank_key"]
        for e in bank.all_entries()
        if not require_reviewed or e.get("reviewed", False)
    ]
    return {
        "clip_count": len(keys),
        "estimated_seconds": round(len(keys) * est_seconds_per_clip, 1),
        "bank_keys": keys,
    }


def sync_clips_to_device(
    clips_dir: str | Path,
    target: str,
    method: str = "rsync",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Push pre-rendered WAV clips and manifest.json to an edge device via rsync or HTTP."""
    src_dir = Path(clips_dir)
    if not src_dir.exists():
        raise FileNotFoundError(f"Clips directory not found: {src_dir}")
    files = sorted([p.name for p in src_dir.iterdir() if p.suffix == ".wav" or p.name == "manifest.json"])

    if method == "rsync":
        cmd = ["rsync", "-avz", "--delete"]
        if dry_run:
            cmd.append("--dry-run")
        cmd.extend([f"{src_dir}/", target])
        if dry_run:
            return {
                "method": "rsync",
                "dry_run": True,
                "target": target,
                "file_count": len(files),
                "command": " ".join(cmd),
            }
        proc = subprocess.run(cmd, capture_output=True, text=True)
        return {
            "method": "rsync",
            "dry_run": False,
            "target": target,
            "file_count": len(files),
            "returncode": proc.returncode,
            "stdout": proc.stdout[-500:],
            "stderr": proc.stderr[-500:],
        }

    if method == "http":
        url = target.rstrip("/") + "/api/clips/sync"
        if dry_run:
            return {
                "method": "http",
                "dry_run": True,
                "target": url,
                "file_count": len(files),
                "files": files[:20],
            }
        uploaded = 0
        with httpx.Client(timeout=30.0) as client:
            for fname in files:
                fpath = src_dir / fname
                with open(fpath, "rb") as f:
                    resp = client.post(url, files={"file": (fname, f, "application/octet-stream")})
                if resp.status_code not in (200, 201):
                    raise RuntimeError(f"HTTP sync failed for {fname}: HTTP {resp.status_code}")
                uploaded += 1
        return {"method": "http", "dry_run": False, "target": url, "uploaded": uploaded}

    raise ValueError(f"Unsupported sync method: {method}. Use 'rsync' or 'http'.")


def build_all_clips(
    output_dir: str | Path = "clips",
    backend: str = "beep",
    force: bool = False,
    bank_path: str | Path | None = None,
    require_reviewed: bool = False,
    voicestudio_client: VoiceStudioClient | None = None,
    fallback_chain: list[str] | None = None,
    per_language_voice: dict[str, str] | None = None,
    progress_callback: Callable[[int, int, str, float], None] | None = None,
) -> dict[str, Any]:
    """Pregenerate PA-processed audio clips and write clips/manifest.json."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"

    manifest: dict[str, Any] = {}
    if manifest_path.exists() and not force:
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except Exception:
            manifest = {}

    clips_info: dict[str, Any] = manifest.get("clips", {})
    chain = fallback_chain or ([backend] + [b for b in ("piper", "gtts", "beep") if b != backend])

    # 1. If bank_path is provided and exists, render the reviewed (or all) message bank
    if bank_path is not None and Path(bank_path).exists():
        bank = MessageBank(bank_path)
        entries = [
            e
            for e in bank.all_entries()
            if not require_reviewed or e.get("reviewed", False)
        ]
        t_start = time.monotonic()
        total_entries = len(entries)
        for idx, entry in enumerate(entries, start=1):
            clip_id = entry["bank_key"]
            clip_file = f"{clip_id}.wav"
            clip_path = out_dir / clip_file

            lang_voice = (per_language_voice or {}).get(entry["language"])
            client_for_entry = voicestudio_client
            if voicestudio_client and lang_voice and lang_voice != voicestudio_client.voice:
                client_for_entry = VoiceStudioClient(
                    base_url=voicestudio_client.base_url,
                    model=voicestudio_client.model,
                    voice=lang_voice,
                    language_map=voicestudio_client.language_map,
                    timeout=voicestudio_client.timeout,
                )

            engine_used = clips_info.get(clip_id, {}).get("engine", backend)
            if not clip_path.exists() or force:
                _, engine_used = synthesize_with_fallback(
                    text=entry["text"],
                    language=entry["language"],
                    output_path=clip_path,
                    fallback_chain=chain,
                    voicestudio_client=client_for_entry,
                )
                metrics = postprocess_wav_for_pa(clip_path, text=entry["text"])
            else:
                metrics = None

            if progress_callback:
                elapsed = time.monotonic() - t_start
                eta = (elapsed / idx) * (total_entries - idx) if idx > 0 else 0.0
                progress_callback(idx, total_entries, clip_id, round(eta, 1))

            clips_info[clip_id] = {
                "text": entry["text"],
                "language": entry["language"],
                "tone": entry["tone"],
                "slot": entry["slot"],
                "file": clip_file,
                "engine": engine_used,
                "voice": voicestudio_client.voice if voicestudio_client and engine_used == "voicestudio" else engine_used,
                "text_hash": metrics.text_hash if metrics else clips_info.get(clip_id, {}).get("text_hash"),
                "sample_rate": metrics.sample_rate if metrics else clips_info.get(clip_id, {}).get("sample_rate", 22050),
                "rms_dbfs": metrics.rms_dbfs if metrics else clips_info.get(clip_id, {}).get("rms_dbfs"),
                "peak_dbfs": metrics.peak_dbfs if metrics else clips_info.get(clip_id, {}).get("peak_dbfs"),
            }

    # 2. Legacy Phase 1 template clips (keeps Phase 1 tests & offline build green)
    languages = ["en", "hi"]
    tones = ["neutral", "young"]
    slots = [None, "assembly", "sports_pt", "recess", "dismissal"]
    events = [
        Event(kind="escalate", level=1, timestamp=0.0, aqi=150.0),
        Event(kind="escalate", level=2, timestamp=0.0, aqi=250.0),
        Event(kind="escalate", level=3, timestamp=0.0, aqi=350.0),
        Event(kind="escalate", level=4, timestamp=0.0, aqi=450.0),
        Event(kind="reminder", level=1, timestamp=0.0, aqi=150.0),
        Event(kind="reminder", level=2, timestamp=0.0, aqi=250.0),
        Event(kind="reminder", level=3, timestamp=0.0, aqi=350.0),
        Event(kind="reminder", level=4, timestamp=0.0, aqi=450.0),
        Event(kind="improving", level=1, timestamp=0.0, aqi=150.0),
        Event(kind="recovered", level=0, timestamp=0.0, aqi=40.0),
    ]

    for ev in events:
        for lang in languages:
            for tone in tones:
                for slot in slots:
                    msg = build_message(ev, language=lang, tone=tone, slot=slot)
                    clip_file = f"{msg.clip_id}.wav"
                    clip_path = out_dir / clip_file

                    engine_used = clips_info.get(msg.clip_id, {}).get("engine", backend)
                    if not clip_path.exists() or force:
                        _, engine_used = synthesize_with_fallback(
                            text=msg.text,
                            language=lang,
                            output_path=clip_path,
                            fallback_chain=chain,
                            voicestudio_client=voicestudio_client,
                        )
                        metrics = postprocess_wav_for_pa(clip_path, text=msg.text)
                    else:
                        metrics = None

                    clips_info[msg.clip_id] = {
                        "text": msg.text,
                        "language": lang,
                        "tone": tone,
                        "slot": slot,
                        "event_key": msg.event_key,
                        "file": clip_file,
                        "engine": engine_used,
                        "voice": voicestudio_client.voice if voicestudio_client and engine_used == "voicestudio" else engine_used,
                        "text_hash": metrics.text_hash if metrics else clips_info.get(msg.clip_id, {}).get("text_hash"),
                        "sample_rate": metrics.sample_rate if metrics else clips_info.get(msg.clip_id, {}).get("sample_rate", 22050),
                        "rms_dbfs": metrics.rms_dbfs if metrics else clips_info.get(msg.clip_id, {}).get("rms_dbfs"),
                        "peak_dbfs": metrics.peak_dbfs if metrics else clips_info.get(msg.clip_id, {}).get("peak_dbfs"),
                    }

    manifest["backend"] = backend
    manifest["total_clips"] = len(clips_info)
    manifest["clips"] = clips_info

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    return manifest
