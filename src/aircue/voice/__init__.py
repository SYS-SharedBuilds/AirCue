"""AirCue voice enrollment, consent, quality gates, and registry."""
from aircue.voice.consent import (
    CLIP_2_PROMPT_EN,
    CLIP_3_PROMPT_HI,
    CONSENT_SENTENCE_EN,
    CONSENT_SENTENCE_HI,
    CONSENT_TEXT_VERSION,
    ConsentRecord,
    ConsentValidationError,
    create_consent_record,
    verify_consent_phrase,
)
from aircue.voice.intelligibility import compute_wer, intelligibility_score, normalize_text
from aircue.voice.quality import ClipQualityReport, analyze_clip_quality, convert_to_mono_wav
from aircue.voice.registry import VoiceEnrollmentError, VoiceEntry, VoiceRegistry

__all__ = [
    "CLIP_2_PROMPT_EN",
    "CLIP_3_PROMPT_HI",
    "CONSENT_SENTENCE_EN",
    "CONSENT_SENTENCE_HI",
    "CONSENT_TEXT_VERSION",
    "ClipQualityReport",
    "ConsentRecord",
    "ConsentValidationError",
    "VoiceEnrollmentError",
    "VoiceEntry",
    "VoiceRegistry",
    "analyze_clip_quality",
    "compute_wer",
    "convert_to_mono_wav",
    "create_consent_record",
    "intelligibility_score",
    "normalize_text",
    "verify_consent_phrase",
]
