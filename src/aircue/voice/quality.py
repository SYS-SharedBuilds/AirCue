"""Audio conversion (ffmpeg -> mono WAV) and automatic clip quality gates."""
from __future__ import annotations

import shutil
import subprocess
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class ClipQualityReport:
    """Quality gate metrics and human-readable remediation advice for a recorded clip."""

    duration_s: float
    sample_rate: int
    clipping_pct: float
    noise_floor_dbfs: float
    snr_db: float
    silence_ratio: float
    rms_dbfs: float
    single_speaker_ok: bool
    passed: bool
    issues: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def convert_to_mono_wav(
    input_path: str | Path,
    output_path: str | Path,
    sample_rate: int = 22050,
) -> Path:
    """Convert any WAV/MP3/M4A/WebM audio file to mono 16-bit PCM WAV at fixed sample_rate."""
    src = Path(input_path)
    dst = Path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(src),
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            "-sample_fmt",
            "s16",
            str(dst),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0 and dst.exists():
            return dst
        if src.suffix.lower() != ".wav":
            raise RuntimeError(f"ffmpeg conversion failed: {proc.stderr[-300:]}")

    # Pure-Python fallback when input is already a WAV file
    if src.suffix.lower() == ".wav":
        with wave.open(str(src), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sr = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
        if sampwidth != 2:
            raise RuntimeError("Only 16-bit PCM WAV supported without ffmpeg.")
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
        if n_channels > 1:
            samples = samples.reshape(-1, n_channels).mean(axis=1)
        if sr != sample_rate and len(samples) > 0:
            new_len = max(1, int(round(len(samples) * (sample_rate / sr))))
            old_idx = np.linspace(0, len(samples) - 1, num=len(samples))
            new_idx = np.linspace(0, len(samples) - 1, num=new_len)
            samples = np.interp(new_idx, old_idx, samples)
        pcm = np.clip(samples, -32768, 32767).astype(np.int16)
        with wave.open(str(dst), "wb") as out_wf:
            out_wf.setnchannels(1)
            out_wf.setsampwidth(2)
            out_wf.setframerate(sample_rate)
            out_wf.writeframes(pcm.tobytes())
        return dst

    raise RuntimeError("ffmpeg is required to convert non-WAV audio files.")


def analyze_clip_quality(
    wav_path: str | Path,
    *,
    min_duration_s: float = 3.0,
    max_duration_s: float = 20.0,
    min_sample_rate: int = 16000,
    max_clipping_pct: float = 1.0,
    min_snr_db: float = 10.0,
    max_silence_ratio: float = 0.65,
    min_rms_dbfs: float = -40.0,
) -> ClipQualityReport:
    """Evaluate duration, sample rate, clipping, noise floor, SNR, silence, loudness, and speaker consistency."""
    path = Path(wav_path)
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth != 2 or n_frames == 0:
        return ClipQualityReport(
            duration_s=0.0,
            sample_rate=sr,
            clipping_pct=0.0,
            noise_floor_dbfs=-96.0,
            snr_db=0.0,
            silence_ratio=1.0,
            rms_dbfs=-96.0,
            single_speaker_ok=False,
            passed=False,
            issues=["Audio file is empty or unreadable. Please record again."],
        )

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    duration_s = round(len(samples) / sr, 2)
    clipping_pct = round(float(np.mean(np.abs(samples) >= 0.99) * 100.0), 3)

    overall_rms = float(np.sqrt(np.mean(samples**2) + 1e-12))
    rms_dbfs = round(float(20.0 * np.log10(overall_rms)), 2)

    # Frame-level analysis (50 ms frames)
    frame_len = max(1, int(sr * 0.05))
    n_blocks = max(1, len(samples) // frame_len)
    blocks = samples[: n_blocks * frame_len].reshape(n_blocks, frame_len)
    frame_rms = np.sqrt(np.mean(blocks**2, axis=1) + 1e-12)
    frame_db = 20.0 * np.log10(frame_rms)

    noise_floor_dbfs = round(float(np.percentile(frame_db, 10)), 2)
    speech_level_dbfs = float(np.percentile(frame_db, 90))
    snr_db = round(max(0.0, speech_level_dbfs - noise_floor_dbfs), 2)

    silence_thresh_db = max(-55.0, noise_floor_dbfs + 6.0)
    silence_ratio = round(float(np.mean(frame_db < silence_thresh_db)), 3)

    # Rough single-speaker check: voiced frames should not show extreme bimodal pitch/spectral centroid jumps
    voiced_blocks = blocks[frame_db >= silence_thresh_db]
    single_speaker_ok = True
    if len(voiced_blocks) >= 6:
        zcr = np.mean(np.abs(np.diff(np.signbit(voiced_blocks), axis=1)), axis=1)
        if float(np.std(zcr)) > 0.18:
            single_speaker_ok = False

    issues: list[str] = []
    if duration_s < min_duration_s:
        issues.append(
            f"Recording too short ({duration_s:.1f}s). Speak for at least {min_duration_s:.0f}s (target 5–15s)."
        )
    if duration_s > max_duration_s:
        issues.append(
            f"Recording too long ({duration_s:.1f}s). Keep clip under {max_duration_s:.0f}s."
        )
    if sr < min_sample_rate:
        issues.append(
            f"Sample rate too low ({sr} Hz). Use at least {min_sample_rate} Hz."
        )
    if clipping_pct > max_clipping_pct:
        issues.append(
            f"Audio clipping detected ({clipping_pct:.1f}%). Move microphone slightly farther away (15–20 cm)."
        )
    if rms_dbfs < min_rms_dbfs:
        issues.append(
            f"Recording too quiet ({rms_dbfs:.1f} dBFS). Speak closer to the microphone."
        )
    if snr_db < min_snr_db:
        issues.append(
            f"Background noise too high (SNR {snr_db:.1f} dB). Move to a quieter room away from fans/AC."
        )
    if silence_ratio > max_silence_ratio:
        issues.append(
            f"Too much silence ({silence_ratio * 100:.0f}%). Read the prompt continuously without long pauses."
        )
    if not single_speaker_ok:
        issues.append(
            "Detected inconsistent vocal characteristics (possible background speaker). Record alone in a quiet room."
        )

    return ClipQualityReport(
        duration_s=duration_s,
        sample_rate=sr,
        clipping_pct=clipping_pct,
        noise_floor_dbfs=noise_floor_dbfs,
        snr_db=snr_db,
        silence_ratio=silence_ratio,
        rms_dbfs=rms_dbfs,
        single_speaker_ok=single_speaker_ok,
        passed=len(issues) == 0,
        issues=issues,
    )
