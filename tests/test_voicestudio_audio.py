"""Tests for VoiceStudio HTTP client (via respx mocks) and outdoor PA post-processing."""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

import httpx
import respx

from aircue.audio.postprocess import postprocess_wav_for_pa
from aircue.audio.tts import synthesize_beep_wav, synthesize_with_fallback
from aircue.audio.voicestudio import VoiceStudioClient, VoiceStudioUnavailableError


def _make_dummy_wav_bytes(sr: int = 16000, duration_s: float = 0.25) -> bytes:
    """Create a valid in-memory 16-bit mono WAV for respx fixture responses."""
    import io

    buf = io.BytesIO()
    n = int(sr * duration_s)
    with wave.open(buf, "wb") as wf:
        wf.setparams((1, 2, sr, n, "NONE", "not compressed"))
        pcm = bytearray()
        for i in range(n):
            val = int(8000 * math.sin(2.0 * math.pi * 440.0 * (i / sr)))
            pcm.extend(struct.pack("<h", val))
        wf.writeframes(pcm)
    return buf.getvalue()


@respx.mock
def test_voicestudio_client_health_and_synthesize(tmp_path: Path) -> None:
    """VoiceStudioClient parses discovery, models, voices, and saves WAV from /v1/audio/speech."""
    base = "http://127.0.0.1:3900"
    respx.get(f"{base}/.well-known/voicestudio-speech").mock(
        return_value=httpx.Response(200, json={"service": "VoiceStudio", "service_version": "0.5.8"})
    )
    respx.get(f"{base}/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "omnivoice"}]})
    )
    respx.get(f"{base}/v1/audio/voices").mock(
        return_value=httpx.Response(200, json={"voices": [{"id": "default", "name": "Default"}]})
    )
    wav_bytes = _make_dummy_wav_bytes()
    respx.post(f"{base}/v1/audio/speech").mock(
        return_value=httpx.Response(200, content=wav_bytes, headers={"Content-Type": "audio/wav"})
    )

    client = VoiceStudioClient(base_url=base)
    status = client.check_health()
    assert status.reachable is True
    assert status.service_version == "0.5.8"
    assert "omnivoice" in status.models
    assert len(status.voices) == 1

    out_wav = tmp_path / "test.wav"
    res_path = client.synthesize_wav("Air quality is poor.", language="en", output_path=out_wav)
    assert res_path.exists()
    assert res_path.read_bytes() == wav_bytes


@respx.mock
def test_voicestudio_unavailable_and_fallback_chain(tmp_path: Path) -> None:
    """When VoiceStudio is unreachable, fallback chain produces valid beep WAV."""
    base = "http://127.0.0.1:3900"
    respx.post(f"{base}/v1/audio/speech").mock(side_effect=httpx.ConnectError("Connection refused"))

    client = VoiceStudioClient(base_url=base)
    try:
        client.synthesize_wav("Test", "en", tmp_path / "fail.wav")
        raise AssertionError("Expected VoiceStudioUnavailableError")
    except VoiceStudioUnavailableError:
        pass

    out_wav = tmp_path / "fallback.wav"
    _, engine_used = synthesize_with_fallback(
        "Test fallback",
        "en",
        out_wav,
        fallback_chain=("voicestudio", "beep"),
        voicestudio_client=client,
    )
    assert engine_used == "beep"
    assert out_wav.exists()


def test_postprocess_wav_for_pa_loudness_and_format(tmp_path: Path) -> None:
    """PA post-processing produces mono 22050 Hz WAV normalized and peak-limited <= -1.0 dBFS."""
    wav_path = tmp_path / "pa_test.wav"
    synthesize_beep_wav(wav_path, duration_s=0.4, freq_hz=440.0)

    metrics = postprocess_wav_for_pa(
        wav_path,
        text="Attention please: move sports indoors.",
        target_sr=22050,
        target_dbfs=-16.0,
        peak_limit_db=-1.0,
        chime_enabled=True,
        tail_seconds=0.25,
    )
    assert metrics.sample_rate == 22050
    assert metrics.channels == 1
    assert metrics.peak_dbfs <= -0.95  # -1.0 dBFS ceiling (within rounding)
    assert metrics.duration_s > 0.6  # chime + speech + tail
    assert len(metrics.text_hash) == 16

    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getframerate() == 22050
        assert wf.getsampwidth() == 2
