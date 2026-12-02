"""Strict safety, language, and content validators for LLM outputs."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, NamedTuple


class ValidationResult(NamedTuple):
    passed: bool
    rule_results: dict[str, bool]
    failure_reasons: list[str]


# Banned indoor / ventilation vocabulary (English and Hindi transliterated / Devanagari)
INDOOR_VENTILATION_BLACKLIST = [
    "window",
    "windows",
    "door",
    "doors",
    "ventilate",
    "ventilation",
    "stuffy",
    "stuffiness",
    "खिड़की",
    "खिड़कियां",
    "खिड़कियाँ",
    "खिड़कियों",
    "दरवाजा",
    "दरवाजे",
    "दरवाजों",
    "दरवाज़ा",
    "दरवाज़े",
    "हवादार",
    "सफाई",
]

# Medical diagnosis / scaremongering blacklist
MEDICAL_SCARE_BLACKLIST = [
    "asthma",
    "cancer",
    "choke",
    "toxic",
    "poison",
    "poisonous",
    "death",
    "hospital",
    "lung damage",
    "दमा",
    "अस्थमा",
    "जहरीली",
    "कैंसर",
    "मौत",
]


def validate_word_limit(text: str, max_words: int = 20) -> bool:
    """Validate text does not exceed max word count."""
    words = text.strip().split()
    return len(words) <= max_words


def validate_sentence_count(text: str, max_sentences: int = 2) -> bool:
    """Validate text is between 1 and max_sentences."""
    # Strip any enclosing quotes first
    cleaned = text.strip()
    if (cleaned.startswith('"') and cleaned.endswith('"')) or (cleaned.startswith("'") and cleaned.endswith("'")):
        cleaned = cleaned[1:-1].strip()
    # Split by period, exclamation, question mark, or Devanagari purna viram (।)
    parts = [p.strip() for p in re.split(r"[.!?।]+", cleaned) if p.strip()]
    return 1 <= len(parts) <= max_sentences


def validate_no_indoor_ventilation(text: str) -> bool:
    """Enforce outdoor stance: zero indoor ventilation or door/window mentions."""
    lowered = unicodedata.normalize("NFC", text.lower())
    for word in INDOOR_VENTILATION_BLACKLIST:
        word = unicodedata.normalize("NFC", word)
        if _DEVANAGARI_RE.search(word):
            # Devanagari vowel signs and nukta are not \w, so \b splits words mid-way.
            # Require a word start, then allow inflected suffixes (e.g. खिड़कियों).
            pattern = rf"(?<![\wऀ-ॿ]){re.escape(word)}"
        else:
            # Match whole words to avoid sub-word false positives like 'door' in 'indoors'
            pattern = rf"\b{re.escape(word)}\b"
        if re.search(pattern, lowered):
            return False
    return True


def validate_no_medical_scare(text: str) -> bool:
    """Ensure no medical scaremongering or clinical diagnoses."""
    lowered = text.lower()
    for word in MEDICAL_SCARE_BLACKLIST:
        if word in lowered:
            return False
    return True


def validate_language_script(text: str, expected_lang: str) -> bool:
    """Check Devanagari character ratio for Hindi and Latin for English."""
    if not text.strip():
        return False

    devanagari_chars = len(re.findall(r"[\u0900-\u097F]", text))
    latin_chars = len(re.findall(r"[a-zA-Z]", text))
    total_alpha = devanagari_chars + latin_chars
    if total_alpha == 0:
        return True

    if expected_lang.lower() in ("hi", "hindi"):
        return (devanagari_chars / total_alpha) >= 0.60
    else:
        return (latin_chars / total_alpha) >= 0.60


_DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# Pollutant names contain digits that are not numeric claims.
_POLLUTANT_NAME_RE = re.compile(r"pm\s*2[.,]5|pm\s*10|पीएम\s*2[.,]5|पीएम\s*10", re.IGNORECASE)
_NUMBER_RE = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])")


def _number_forms(value: float) -> set[str]:
    """Spellings of a fact value a faithful announcement may use (exact, int, rounded)."""
    forms = {str(value), str(int(value)), str(int(round(value)))}
    if isinstance(value, float):
        forms.add(f"{value:.1f}")
    return forms


def validate_no_hallucinated_digits(text: str, input_facts: dict[str, Any]) -> bool:
    """Ensure no numbers appear in text that were not explicitly in input facts.

    Decimals are matched whole ("85.3", not "85" and "3"), Devanagari digits are
    normalised, and pollutant names such as "PM2.5" are not treated as numbers.
    """
    normalised = _POLLUTANT_NAME_RE.sub(" ", text.translate(_DEVANAGARI_DIGITS))
    found_numbers = _NUMBER_RE.findall(normalised)
    if not found_numbers:
        return True

    valid_numbers: set[str] = set()
    for v in input_facts.values():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            valid_numbers |= _number_forms(v)
        elif isinstance(v, str):
            for d in _NUMBER_RE.findall(v.translate(_DEVANAGARI_DIGITS)):
                valid_numbers |= _number_forms(float(d)) | {d}

    return all(num in valid_numbers for num in found_numbers)


def validate_announcement(text: str, expected_lang: str, input_facts: dict[str, Any]) -> ValidationResult:
    """Run full validator suite on generated announcement."""
    rules = {
        "word_limit": validate_word_limit(text, max_words=22),  # allowance for Hindi compound words
        "sentence_count": validate_sentence_count(text, max_sentences=2),
        "no_indoor_ventilation": validate_no_indoor_ventilation(text),
        "no_medical_scare": validate_no_medical_scare(text),
        "language_script": validate_language_script(text, expected_lang),
        "no_hallucinated_digits": validate_no_hallucinated_digits(text, input_facts),
    }

    reasons = [rule for rule, passed in rules.items() if not passed]
    return ValidationResult(
        passed=all(rules.values()),
        rule_results=rules,
        failure_reasons=reasons,
    )
