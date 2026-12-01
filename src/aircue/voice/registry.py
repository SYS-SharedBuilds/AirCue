"""Voice registry, enrollment pipeline, intelligibility testing, deletion, and audit logging."""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from aircue.audio.voicestudio import VoiceStudioClient
from aircue.voice.consent import (
    CONSENT_SENTENCE_EN,
    ConsentRecord,
    verify_consent_phrase,
)
from aircue.voice.intelligibility import intelligibility_score
from aircue.voice.quality import analyze_clip_quality, convert_to_mono_wav

TEST_PHRASE_EN = "Air quality is poor. Please move outdoor sports indoors and drink water."
TEST_PHRASE_HI = "वायु गुणवत्ता खराब है। कृपया खेलकूद की गतिविधियाँ भीतर आयोजित करें।"


class VoiceEnrollmentError(RuntimeError):
    """Raised when a quality gate, consent verification, or VoiceStudio step fails."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        self.details = details or {}
        super().__init__(message)


@dataclass
class VoiceEntry:
    """Metadata for an enrolled or built-in voice profile."""

    voice_id: str
    display_name: str
    kind: str  # 'clone' | 'builtin' | 'design'
    profile_id: str
    engine: str
    languages: list[str]
    created_at: float
    consent_record_hash: str | None = None
    intelligibility: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class VoiceRegistry:
    """Manages local voice enrollment, voices.json registry, and append-only audit.jsonl."""

    def __init__(
        self,
        voices_dir: str | Path = "data/voices",
        clips_dir: str | Path = "clips",
    ) -> None:
        self.voices_dir = Path(voices_dir)
        self.clips_dir = Path(clips_dir)
        self.registry_path = self.voices_dir / "voices.json"
        self.audit_path = self.voices_dir / "audit.jsonl"

    def _load_registry(self) -> dict[str, Any]:
        if not self.registry_path.exists():
            return {
                "active_voice_id": None,
                "per_language_voice": {"en": "default", "hi": "default"},
                "disclosure_enabled": True,
                "voices": {},
            }
        with open(self.registry_path, encoding="utf-8") as f:
            return dict(json.load(f))

    def _save_registry(self, reg: dict[str, Any]) -> None:
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(reg, f, indent=2, ensure_ascii=False)

    def append_audit(self, action: str, actor: str, details: dict[str, Any]) -> dict[str, Any]:
        """Append an immutable audit event to data/voices/audit.jsonl."""
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": time.time(),
            "action": action,
            "actor": actor,
            "details": details,
        }
        with open(self.audit_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def read_audit_log(self, limit: int = 100) -> list[dict[str, Any]]:
        """Read recent events from data/voices/audit.jsonl (newest first)."""
        if not self.audit_path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with open(self.audit_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        rows.reverse()
        return rows[:limit]

    def list_voices(self) -> dict[str, Any]:
        """Return the full registry including active voice and per-language mapping."""
        return self._load_registry()

    def set_disclosure(self, enabled: bool, actor: str = "admin") -> dict[str, Any]:
        """Enable or disable the automated announcement disclosure chime/tag."""
        reg = self._load_registry()
        reg["disclosure_enabled"] = bool(enabled)
        self._save_registry(reg)
        self.append_audit("disclosure_changed", actor, {"disclosure_enabled": bool(enabled)})
        return reg

    def enroll_voice(
        self,
        *,
        consent: ConsentRecord,
        clip1_consent_path: str | Path,
        clip2_en_path: str | Path,
        clip3_hi_path: str | Path | None = None,
        client: VoiceStudioClient | None = None,
        engine: str = "omnivoice",
        consent_match_threshold: float = 0.65,
    ) -> VoiceEntry:
        """Run full enrollment: convert clips, quality gates, consent transcription, and VoiceStudio profile creation."""
        vs = client or VoiceStudioClient()
        voice_id = f"voice_{uuid.uuid4().hex[:10]}"
        voice_dir = self.voices_dir / voice_id
        voice_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 1. Convert to mono 22050 Hz WAV
            wav1 = convert_to_mono_wav(clip1_consent_path, voice_dir / "clip_1_consent.wav")
            wav2 = convert_to_mono_wav(clip2_en_path, voice_dir / "clip_2_en.wav")
            wav_paths: list[tuple[str, Path]] = [("clip_1_consent", wav1), ("clip_2_en", wav2)]
            languages = ["en"]
            if clip3_hi_path is not None:
                wav3 = convert_to_mono_wav(clip3_hi_path, voice_dir / "clip_3_hi.wav")
                wav_paths.append(("clip_3_hi", wav3))
                languages.append("hi")

            # 2. Automatic quality gates per clip
            quality_reports: dict[str, Any] = {}
            for label, wpath in wav_paths:
                report = analyze_clip_quality(wpath)
                quality_reports[label] = report.to_dict()
                if not report.passed:
                    raise VoiceEnrollmentError(
                        f"Quality check failed for {label}: {'; '.join(report.issues)}",
                        details={"clip": label, "quality": report.to_dict()},
                    )

            # 3. Consent verification by transcription of clip 1
            transcribed = vs.transcribe_wav(wav1, language="en")
            matched, score = verify_consent_phrase(
                transcribed,
                expected_sentence=consent.consent_text or CONSENT_SENTENCE_EN,
                threshold=consent_match_threshold,
            )
            if not matched:
                raise VoiceEnrollmentError(
                    f"Spoken consent did not match the displayed sentence (similarity {score:.2f} < {consent_match_threshold:.2f}). Please read the consent sentence clearly.",
                    details={"transcribed": transcribed, "similarity": score},
                )

            # 4. Create profile in VoiceStudio + record consent + attest own voice
            profile = vs.create_cloned_profile(
                name=f"AirCue - {consent.speaker_name}",
                ref_audio_path=wav2,
                ref_text="",
                language="Auto",
                engine=engine,
            )
            profile_id = str(profile.get("id") or profile.get("profile_id") or "")
            if not profile_id:
                raise VoiceEnrollmentError("VoiceStudio did not return a profile id.")

            vs.record_consent(profile_id, wav1, consent.consent_text)
            vs.attest_consent(profile_id, basis="own_voice")

            # 5. Persist metadata, consent, and clip hashes locally (never exported)
            clip_hashes = {label: _sha256_file(wpath) for label, wpath in wav_paths}
            (voice_dir / "consent.json").write_text(
                json.dumps(consent.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
            )
            (voice_dir / "clips_hashes.json").write_text(
                json.dumps({"hashes": clip_hashes, "quality": quality_reports}, indent=2),
                encoding="utf-8",
            )

            entry = VoiceEntry(
                voice_id=voice_id,
                display_name=consent.speaker_name,
                kind="clone",
                profile_id=profile_id,
                engine=engine,
                languages=languages,
                created_at=time.time(),
                consent_record_hash=consent.record_hash,
            )
            (voice_dir / "metadata.json").write_text(
                json.dumps(entry.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
            )

            reg = self._load_registry()
            reg["voices"][voice_id] = entry.to_dict()
            self._save_registry(reg)
            self.append_audit(
                "enroll",
                consent.speaker_name,
                {
                    "voice_id": voice_id,
                    "profile_id": profile_id,
                    "consent_record_hash": consent.record_hash,
                    "consent_phrase_similarity": score,
                    "languages": languages,
                },
            )
            return entry
        except Exception:
            shutil.rmtree(voice_dir, ignore_errors=True)
            raise

    def test_voice(
        self,
        voice_id: str,
        *,
        client: VoiceStudioClient | None = None,
        threshold: float = 0.70,
    ) -> dict[str, Any]:
        """Render EN/HI sample phrases with the voice, transcribe back, and score intelligibility."""
        reg = self._load_registry()
        vdata = reg["voices"].get(voice_id)
        if not vdata:
            raise KeyError(f"Unknown voice_id: {voice_id}")
        vs = client or VoiceStudioClient()
        voice_dir = self.voices_dir / voice_id
        voice_dir.mkdir(parents=True, exist_ok=True)
        profile_id = vdata["profile_id"]

        results: dict[str, Any] = {}
        scores: dict[str, float] = {}
        for lang_code, phrase in (("en", TEST_PHRASE_EN), ("hi", TEST_PHRASE_HI)):
            out_wav = voice_dir / f"test_{lang_code}.wav"
            vs.synthesize_wav(phrase, language=lang_code, output_path=out_wav, voice=profile_id)
            hyp = vs.transcribe_wav(out_wav, language=lang_code)
            score = intelligibility_score(phrase, hyp, language=lang_code)
            scores[lang_code] = score
            results[lang_code] = {
                "reference": phrase,
                "transcribed": hyp,
                "intelligibility": score,
                "passed": score >= threshold,
            }

        vdata["intelligibility"] = scores
        reg["voices"][voice_id] = vdata
        self._save_registry(reg)
        self.append_audit("test", "system", {"voice_id": voice_id, "scores": scores})
        return {
            "voice_id": voice_id,
            "threshold": threshold,
            "results": results,
            "all_passed": all(r["passed"] for r in results.values()),
        }

    def activate_voice(
        self,
        voice_id: str,
        *,
        en_voice: str | None = None,
        hi_voice: str | None = None,
        actor: str = "admin",
    ) -> dict[str, Any]:
        """Activate a voice in voices.json with optional per-language fallback."""
        reg = self._load_registry()
        if voice_id not in reg["voices"]:
            raise KeyError(f"Unknown voice_id: {voice_id}")
        profile_id = reg["voices"][voice_id]["profile_id"]
        reg["active_voice_id"] = voice_id
        reg["per_language_voice"] = {
            "en": en_voice or profile_id,
            "hi": hi_voice or profile_id,
        }
        self._save_registry(reg)
        self.append_audit(
            "activate",
            actor,
            {"voice_id": voice_id, "per_language_voice": reg["per_language_voice"]},
        )
        return reg

    def delete_voice(
        self,
        voice_id: str,
        *,
        client: VoiceStudioClient | None = None,
        actor: str = "admin",
    ) -> dict[str, Any]:
        """Delete local voice record, reference clips, rendered clips, and VoiceStudio profile."""
        reg = self._load_registry()
        vdata = reg["voices"].get(voice_id)
        if not vdata:
            raise KeyError(f"Unknown voice_id: {voice_id}")
        profile_id = vdata["profile_id"]

        vs = client or VoiceStudioClient()
        vs_deleted = vs.delete_profile(profile_id)

        voice_dir = self.voices_dir / voice_id
        if voice_dir.exists():
            shutil.rmtree(voice_dir, ignore_errors=True)

        rendered_voice_dir = self.clips_dir / voice_id
        if rendered_voice_dir.exists():
            shutil.rmtree(rendered_voice_dir, ignore_errors=True)

        del reg["voices"][voice_id]
        if reg.get("active_voice_id") == voice_id:
            reg["active_voice_id"] = None
            reg["per_language_voice"] = {"en": "default", "hi": "default"}
        self._save_registry(reg)
        self.append_audit(
            "delete",
            actor,
            {"voice_id": voice_id, "profile_id": profile_id, "voicestudio_deleted": vs_deleted},
        )
        return {"deleted": True, "voice_id": voice_id, "voicestudio_deleted": vs_deleted}
