"""Fixture-based tests for setup wizard, PIN auth, voice enrollment, quality gates, and clips sync."""
from __future__ import annotations

import json
import wave
from pathlib import Path

import httpx
import numpy as np
import pytest
import respx
from fastapi.testclient import TestClient

from aircue.audio.clips import plan_voice_rerender, sync_clips_to_device
from aircue.audio.tts import synthesize_with_fallback
from aircue.audio.voicestudio import VoiceStudioClient, voicestudio_doctor_instructions
from aircue.setup.state import PinLockedOutError, SetupStore
from aircue.setup.web_api import create_app
from aircue.voice import (
    CONSENT_SENTENCE_EN,
    ConsentValidationError,
    VoiceEnrollmentError,
    VoiceRegistry,
    analyze_clip_quality,
    compute_wer,
    create_consent_record,
    intelligibility_score,
    normalize_text,
    verify_consent_phrase,
)


def _write_synthetic_wav(
    path: Path,
    *,
    duration_s: float = 4.0,
    sample_rate: int = 22050,
    amp: float = 0.25,
    noise_amp: float = 0.002,
    freq_hz: float = 220.0,
    silence_frac: float = 0.2,
) -> Path:
    n = int(duration_s * sample_rate)
    t = np.linspace(0, duration_s, n, endpoint=False)
    sig = amp * np.sin(2 * np.pi * freq_hz * t)
    # Add short silence prefix/suffix to simulate natural speech with quiet baseline
    sil_n = int(n * silence_frac)
    if sil_n > 0:
        sig[:sil_n] = 0.0
    rng = np.random.default_rng(42)
    sig = sig + noise_amp * rng.standard_normal(n)
    pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return path


def test_consent_gating_rules() -> None:
    rec = create_consent_record(
        speaker_name="Aarav Mehta",
        device_id="hub-01",
        explicit_checkbox=True,
        adult_own_voice_confirmed=True,
    )
    assert rec.consent_text_hash
    assert rec.record_hash

    with pytest.raises(ConsentValidationError, match="minor"):
        create_consent_record(
            speaker_name="Student",
            device_id="hub-01",
            explicit_checkbox=True,
            adult_own_voice_confirmed=True,
            is_minor=True,
        )

    with pytest.raises(ConsentValidationError, match="third-party"):
        create_consent_record(
            speaker_name="Other",
            device_id="hub-01",
            explicit_checkbox=True,
            adult_own_voice_confirmed=True,
            is_third_party=True,
        )

    with pytest.raises(ConsentValidationError, match="checkbox"):
        create_consent_record(
            speaker_name="Aarav Mehta",
            device_id="hub-01",
            explicit_checkbox=False,
            adult_own_voice_confirmed=True,
        )

    with pytest.raises(ConsentValidationError, match="adult"):
        create_consent_record(
            speaker_name="Aarav Mehta",
            device_id="hub-01",
            explicit_checkbox=True,
            adult_own_voice_confirmed=False,
        )


def test_clip_quality_gates_good_and_bad(tmp_path: Path) -> None:
    good = _write_synthetic_wav(tmp_path / "good.wav", duration_s=5.0, amp=0.25, noise_amp=0.001)
    rep_good = analyze_clip_quality(good)
    assert rep_good.passed, rep_good.issues
    assert rep_good.duration_s == pytest.approx(5.0, abs=0.1)

    short = _write_synthetic_wav(tmp_path / "short.wav", duration_s=1.2)
    rep_short = analyze_clip_quality(short)
    assert not rep_short.passed
    assert any("too short" in i.lower() for i in rep_short.issues)

    clipped = _write_synthetic_wav(tmp_path / "clipped.wav", duration_s=4.0, amp=1.5)
    rep_clip = analyze_clip_quality(clipped)
    assert not rep_clip.passed
    assert any("clipping" in i.lower() for i in rep_clip.issues)

    quiet = _write_synthetic_wav(tmp_path / "quiet.wav", duration_s=4.0, amp=0.001, noise_amp=0.0005)
    rep_quiet = analyze_clip_quality(quiet)
    assert not rep_quiet.passed
    assert any("quiet" in i.lower() for i in rep_quiet.issues)


def test_consent_phrase_verification() -> None:
    ok, score = verify_consent_phrase(
        "I am an adult and I authorize AirCue to use my own recorded voice for school outdoor advisories"
    )
    assert ok and score >= 0.85

    bad, low_score = verify_consent_phrase("Hello testing one two three completely unrelated")
    assert not bad and low_score < 0.65


def test_intelligibility_scoring_english_and_hindi() -> None:
    assert normalize_text("कृपया ध्यान दें।", language="hi") == "कृपया ध्यान दें"
    assert compute_wer("Please move indoors.", "please move indoors", language="en") == 0.0
    assert intelligibility_score("कृपया ध्यान दें।", "कृपया ध्यान दें", language="hi") == 1.0
    score_partial = intelligibility_score(
        "Air quality is poor today", "Air quality is good today", language="en"
    )
    assert 0.7 <= score_partial <= 0.9


@respx.mock
def test_enroll_test_activate_delete_and_audit(tmp_path: Path) -> None:
    base = "http://127.0.0.1:3900"
    clip1 = _write_synthetic_wav(tmp_path / "c1.wav", duration_s=4.5)
    clip2 = _write_synthetic_wav(tmp_path / "c2.wav", duration_s=5.0)
    clip3 = _write_synthetic_wav(tmp_path / "c3.wav", duration_s=5.0)
    wav_bytes = clip1.read_bytes()

    # Mock VoiceStudio OpenAPI v0.5.8 routes
    respx.post(f"{base}/v1/audio/transcriptions").mock(
        side_effect=[
            httpx.Response(200, json={"text": CONSENT_SENTENCE_EN}),
            httpx.Response(200, json={"text": "Air quality is poor. Please move outdoor sports indoors and drink water."}),
            httpx.Response(200, json={"text": "वायु गुणवत्ता खराब है। कृपया खेलकूद की गतिविधियाँ भीतर आयोजित करें।"}),
        ]
    )
    respx.post(f"{base}/profiles").mock(
        return_value=httpx.Response(201, json={"id": "prof_abc123", "name": "AirCue - Test"})
    )
    respx.post(f"{base}/profiles/prof_abc123/consent").mock(
        return_value=httpx.Response(200, json={"id": "prof_abc123", "verified_own_voice": True})
    )
    respx.post(f"{base}/profiles/prof_abc123/attestation").mock(
        return_value=httpx.Response(200, json={"id": "prof_abc123", "consent_basis": "own_voice"})
    )
    respx.post(f"{base}/v1/audio/speech").mock(
        return_value=httpx.Response(200, content=wav_bytes)
    )
    respx.delete(f"{base}/profiles/prof_abc123").mock(
        return_value=httpx.Response(200, json={"deleted": True})
    )
    respx.get(f"{base}/profiles/prof_abc123").mock(return_value=httpx.Response(404))

    client = VoiceStudioClient(base_url=base)
    reg = VoiceRegistry(voices_dir=tmp_path / "voices", clips_dir=tmp_path / "clips")
    consent = create_consent_record(
        speaker_name="Yusuf Test",
        device_id="hub-01",
        explicit_checkbox=True,
        adult_own_voice_confirmed=True,
    )

    entry = reg.enroll_voice(
        consent=consent,
        clip1_consent_path=clip1,
        clip2_en_path=clip2,
        clip3_hi_path=clip3,
        client=client,
    )
    assert entry.profile_id == "prof_abc123"
    assert (tmp_path / "voices" / entry.voice_id / "consent.json").exists()

    test_res = reg.test_voice(entry.voice_id, client=client)
    assert test_res["all_passed"] is True

    act = reg.activate_voice(entry.voice_id)
    assert act["active_voice_id"] == entry.voice_id

    del_res = reg.delete_voice(entry.voice_id, client=client)
    assert del_res["deleted"] is True
    assert del_res["voicestudio_deleted"] is True
    assert not (tmp_path / "voices" / entry.voice_id).exists()

    audit = reg.read_audit_log()
    actions = [a["action"] for a in audit]
    assert set(actions) >= {"enroll", "test", "activate", "delete"}


@respx.mock
def test_consent_phrase_mismatch_rejected(tmp_path: Path) -> None:
    base = "http://127.0.0.1:3900"
    clip1 = _write_synthetic_wav(tmp_path / "c1.wav", duration_s=4.5)
    clip2 = _write_synthetic_wav(tmp_path / "c2.wav", duration_s=5.0)
    respx.post(f"{base}/v1/audio/transcriptions").mock(
        return_value=httpx.Response(200, json={"text": "completely wrong words"})
    )
    client = VoiceStudioClient(base_url=base)
    reg = VoiceRegistry(voices_dir=tmp_path / "voices", clips_dir=tmp_path / "clips")
    consent = create_consent_record(
        speaker_name="Yusuf Test",
        device_id="hub-01",
        explicit_checkbox=True,
        adult_own_voice_confirmed=True,
    )
    with pytest.raises(VoiceEnrollmentError, match="did not match"):
        reg.enroll_voice(consent=consent, clip1_consent_path=clip1, clip2_en_path=clip2, client=client)


def test_fallback_when_voicestudio_is_down(tmp_path: Path) -> None:
    client = VoiceStudioClient(base_url="http://127.0.0.1:59999", timeout=0.5)
    status = client.check_health()
    assert status.reachable is False
    doc = voicestudio_doctor_instructions(client.base_url)
    assert "OMNIVOICE_PORT" in doc

    out, engine = synthesize_with_fallback(
        text="Air quality is poor.",
        language="en",
        output_path=tmp_path / "fallback.wav",
        fallback_chain=["voicestudio", "beep"],
        voicestudio_client=client,
    )
    assert Path(out).exists()
    assert engine == "beep"


def test_setup_wizard_pin_protection_and_lockout(tmp_path: Path) -> None:
    store = SetupStore(tmp_path / "state.json")
    reg = VoiceRegistry(voices_dir=tmp_path / "voices", clips_dir=tmp_path / "clips")
    app = create_app(setup_store=store, voice_registry=reg)
    client = TestClient(app)

    assert client.get("/api/setup/state").json()["wizard_open"] is True
    assert client.post("/api/setup/step", json={"step": "device"}).status_code == 200
    assert client.post("/api/setup/step", json={"step": "site"}).status_code == 200
    assert client.post("/api/setup/pin", json={"pin": "2468"}).status_code == 200
    assert client.post("/api/setup/step", json={"step": "voice_choice", "data": {"voice_choice": "builtin"}}).status_code == 200
    assert client.post("/api/setup/step", json={"step": "voice_test"}).status_code == 200
    done = client.post("/api/setup/step", json={"step": "done"})
    assert done.status_code == 200
    assert done.json()["wizard_open"] is False

    # Setup endpoints now locked
    assert client.post("/api/setup/step", json={"step": "device"}).status_code == 403
    # Voice endpoints now require X-AirCue-Pin
    assert client.get("/api/voice/list").status_code == 401
    assert client.get("/api/voice/list", headers={"X-AirCue-Pin": "2468"}).status_code == 200

    # Lockout after 5 failed attempts
    for _ in range(4):
        r = client.post("/api/setup/verify-pin", json={"pin": "0000"})
        assert r.status_code == 401
    r5 = client.post("/api/setup/verify-pin", json={"pin": "0000"})
    assert r5.status_code == 429
    with pytest.raises(PinLockedOutError):
        store.verify_pin("2468")


def test_rerender_plan_and_clips_sync_dry_run(tmp_path: Path) -> None:
    bank_file = tmp_path / "bank.jsonl"
    bank_file.write_text(
        json.dumps({"bank_key": "k1", "reviewed": True}) + "\n"
        + json.dumps({"bank_key": "k2", "reviewed": False}) + "\n",
        encoding="utf-8",
    )
    plan = plan_voice_rerender(bank_file, require_reviewed=True)
    assert plan["clip_count"] == 1
    assert plan["bank_keys"] == ["k1"]

    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    (clips_dir / "k1.wav").write_bytes(b"RIFF")
    (clips_dir / "manifest.json").write_text("{}", encoding="utf-8")

    sync_res = sync_clips_to_device(
        clips_dir, target="pi@aircue.local:/opt/aircue/clips/", method="rsync", dry_run=True
    )
    assert sync_res["dry_run"] is True
    assert sync_res["file_count"] == 2
    assert "--dry-run" in sync_res["command"]
