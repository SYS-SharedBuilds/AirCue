"""Consent record creation, hashing, and spoken-phrase verification for voice enrollment."""
from __future__ import annotations

import difflib
import hashlib
import json
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any

CONSENT_TEXT_VERSION = "v1.0"

CONSENT_SENTENCE_EN = (
    "I am an adult and I authorize AirCue to use my own recorded voice for school outdoor advisories."
)
CONSENT_SENTENCE_HI = (
    "मैं वयस्क हूँ और स्कूल की बाहरी घोषणाओं के लिए अपनी आवाज़ के उपयोग की अनुमति देता हूँ।"
)

CLIP_2_PROMPT_EN = (
    "Attention students and staff. Please move outdoor sports and physical training indoors "
    "when air quality is poor, and take regular water breaks in the shade during warm afternoons."
)
CLIP_3_PROMPT_HI = (
    "कृपया ध्यान दें। आज बाहर वायु गुणवत्ता खराब है, इसलिए खेल और व्यायाम की गतिविधियाँ "
    "भीतर आयोजित की जाएँगी। सभी विद्यार्थी समय-समय पर पानी पिएँ।"
)


class ConsentValidationError(ValueError):
    """Raised when mandatory consent preconditions are not satisfied."""


@dataclass(frozen=True)
class ConsentRecord:
    """Signed-by-hash consent record stored alongside an enrolled voice."""

    speaker_name: str
    device_id: str
    timestamp: float
    consent_text_version: str
    consent_text: str
    consent_text_hash: str
    explicit_checkbox: bool
    adult_own_voice_confirmed: bool
    record_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def create_consent_record(
    *,
    speaker_name: str,
    device_id: str,
    explicit_checkbox: bool,
    adult_own_voice_confirmed: bool,
    is_minor: bool = False,
    is_third_party: bool = False,
    consent_text: str = CONSENT_SENTENCE_EN,
    consent_text_version: str = CONSENT_TEXT_VERSION,
    timestamp: float | None = None,
) -> ConsentRecord:
    """Validate consent preconditions and return a hash-signed ConsentRecord."""
    if is_minor:
        raise ConsentValidationError("Enrolling a minor's voice is not supported.")
    if is_third_party:
        raise ConsentValidationError(
            "Only the speaker's own live-recorded voice may be enrolled; third-party voices are refused."
        )
    if not explicit_checkbox:
        raise ConsentValidationError("Explicit consent checkbox must be checked.")
    if not adult_own_voice_confirmed:
        raise ConsentValidationError(
            "Speaker must confirm: 'I am an adult and this is my own voice'."
        )
    clean_name = speaker_name.strip()
    if len(clean_name) < 2:
        raise ConsentValidationError("Speaker's typed full name is required.")
    clean_device = device_id.strip() or "aircue-hub-01"
    ts = timestamp if timestamp is not None else time.time()
    text_hash = _sha256_text(consent_text)

    canonical = json.dumps(
        {
            "speaker_name": clean_name,
            "device_id": clean_device,
            "timestamp": round(ts, 3),
            "consent_text_version": consent_text_version,
            "consent_text_hash": text_hash,
            "explicit_checkbox": True,
            "adult_own_voice_confirmed": True,
        },
        sort_keys=True,
    )
    record_hash = _sha256_text(canonical)

    return ConsentRecord(
        speaker_name=clean_name,
        device_id=clean_device,
        timestamp=ts,
        consent_text_version=consent_text_version,
        consent_text=consent_text,
        consent_text_hash=text_hash,
        explicit_checkbox=True,
        adult_own_voice_confirmed=True,
        record_hash=record_hash,
    )


def _normalize_for_match(text: str) -> str:
    norm = unicodedata.normalize("NFC", text).lower()
    norm = re.sub(r"[^\w\s\u0900-\u097F]", " ", norm)
    return " ".join(norm.split())


def verify_consent_phrase(
    transcribed_text: str,
    expected_sentence: str = CONSENT_SENTENCE_EN,
    threshold: float = 0.65,
) -> tuple[bool, float]:
    """Fuzzy-match transcribed clip 1 against the displayed consent sentence.

    Returns (matched, similarity_score) where similarity_score is in [0.0, 1.0].
    """
    a = _normalize_for_match(transcribed_text)
    b = _normalize_for_match(expected_sentence)
    if not a or not b:
        return False, 0.0

    seq_ratio = difflib.SequenceMatcher(None, a, b).ratio()
    tokens_a = set(a.split())
    tokens_b = set(b.split())
    token_recall = len(tokens_a & tokens_b) / max(1, len(tokens_b))
    score = round(0.5 * seq_ratio + 0.5 * token_recall, 4)
    return score >= threshold, score
