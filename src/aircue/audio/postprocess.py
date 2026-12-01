"""Outdoor PA audio post-processing: mono resample, trim, normalize, limit, chime + tail."""
from __future__ import annotations

import hashlib
import math
import struct
import wave
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AudioMetrics:
    """Measured acoustic metadata stored in clip manifest."""

    sample_rate: int
    channels: int
    duration_s: float
    rms_dbfs: float
    peak_dbfs: float
    text_hash: str


def _read_wav_mono_float(path: Path) -> tuple[list[float], int]:
    """Read a PCM WAV file and downmix to mono float [-1.0, 1.0]."""
    with wave.open(str(path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth != 2:
        raise ValueError(f"Unsupported sample width {sampwidth}; expected 16-bit PCM WAV")

    total_samples = len(raw) // 2
    ints = struct.unpack(f"<{total_samples}h", raw)
    if n_channels == 1:
        return [s / 32768.0 for s in ints], sr

    mono: list[float] = []
    for i in range(0, len(ints), n_channels):
        frame = ints[i : i + n_channels]
        mono.append(sum(frame) / (n_channels * 32768.0))
    return mono, sr


def _resample_linear(samples: list[float], src_sr: int, dst_sr: int) -> list[float]:
    if src_sr == dst_sr or not samples:
        return samples
    ratio = src_sr / dst_sr
    out_len = max(1, int(round(len(samples) / ratio)))
    out: list[float] = []
    for i in range(out_len):
        pos = i * ratio
        idx = int(pos)
        frac = pos - idx
        s0 = samples[min(idx, len(samples) - 1)]
        s1 = samples[min(idx + 1, len(samples) - 1)]
        out.append(s0 + frac * (s1 - s0))
    return out


def _trim_silence(samples: list[float], sr: int, threshold_db: float = -45.0, pad_s: float = 0.05) -> list[float]:
    if not samples:
        return samples
    thresh = 10.0 ** (threshold_db / 20.0)
    first = 0
    while first < len(samples) and abs(samples[first]) < thresh:
        first += 1
    last = len(samples) - 1
    while last > first and abs(samples[last]) < thresh:
        last -= 1
    if first >= last:
        return samples
    pad = int(pad_s * sr)
    start = max(0, first - pad)
    end = min(len(samples), last + 1 + pad)
    return samples[start:end]


def _generate_chime(sr: int) -> list[float]:
    """Generate a gentle two-tone outdoor PA attention chime (660 Hz -> 880 Hz)."""
    notes = [(660.0, 0.14), (880.0, 0.18)]
    out: list[float] = []
    for freq, dur in notes:
        n = int(sr * dur)
        for i in range(n):
            env = min(1.0, i / (0.015 * sr), (n - i) / (0.03 * sr))
            out.append(0.25 * env * math.sin(2.0 * math.pi * freq * (i / sr)))
    out.extend([0.0] * int(0.12 * sr))
    return out


def postprocess_wav_for_pa(
    wav_path: str | Path,
    *,
    text: str = "",
    target_sr: int = 22050,
    target_dbfs: float = -16.0,
    peak_limit_db: float = -1.0,
    chime_enabled: bool = True,
    tail_seconds: float = 0.25,
) -> AudioMetrics:
    """Normalize, peak-limit, trim silence, prepend chime, and append tail to WAV."""
    path = Path(wav_path)
    samples, sr = _read_wav_mono_float(path)
    samples = _resample_linear(samples, sr, target_sr)
    samples = _trim_silence(samples, target_sr)

    # RMS loudness normalization
    if samples:
        rms = math.sqrt(sum(s * s for s in samples) / len(samples))
        if rms > 1e-6:
            target_rms = 10.0 ** (target_dbfs / 20.0)
            gain = min(target_rms / rms, 10.0)  # cap max boost at +20 dB
            samples = [s * gain for s in samples]

    # Prepend attention chime and append silence tail
    combined: list[float] = []
    if chime_enabled:
        combined.extend(_generate_chime(target_sr))
    combined.extend(samples)
    if tail_seconds > 0:
        combined.extend([0.0] * int(tail_seconds * target_sr))

    # Hard/soft peak limiter at peak_limit_db
    peak_limit = 10.0 ** (peak_limit_db / 20.0)
    max_abs = max((abs(s) for s in combined), default=0.0)
    if max_abs > peak_limit and max_abs > 0:
        scale = peak_limit / max_abs
        combined = [s * scale for s in combined]

    # Write 16-bit mono PCM WAV
    with wave.open(str(path), "wb") as wf:
        wf.setparams((1, 2, target_sr, len(combined), "NONE", "not compressed"))
        pcm = bytearray()
        for s in combined:
            clamped = max(-1.0, min(1.0, s))
            pcm.extend(struct.pack("<h", int(round(clamped * 32767.0))))
        wf.writeframes(pcm)

    # Measure final RMS and peak
    final_rms = math.sqrt(sum(s * s for s in combined) / max(1, len(combined)))
    final_peak = max((abs(s) for s in combined), default=0.0)
    rms_db = round(20.0 * math.log10(max(final_rms, 1e-9)), 2)
    peak_db = round(20.0 * math.log10(max(final_peak, 1e-9)), 2)
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    return AudioMetrics(
        sample_rate=target_sr,
        channels=1,
        duration_s=round(len(combined) / target_sr, 3),
        rms_dbfs=rms_db,
        peak_dbfs=peak_db,
        text_hash=text_hash,
    )
