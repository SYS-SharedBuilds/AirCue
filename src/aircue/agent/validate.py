"""Scenario message validators: extends Phase 1 rules with advice-code concept coverage."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from aircue.llm.validators import (
    validate_language_script,
    validate_no_hallucinated_digits,
    validate_no_indoor_ventilation,
    validate_no_medical_scare,
    validate_sentence_count,
    validate_word_limit,
)


@dataclass(frozen=True)
class ScenarioValidationResult:
    """Structured per-rule validation result for a scenario announcement."""

    passed: bool
    rule_results: dict[str, bool]
    failure_reasons: list[str]
    missing_required: tuple[str, ...]
    violated_forbidden: tuple[str, ...]


# Per-code concept lexicons in English and Hindi (Devanagari).
# Each code maps to keyword/phrase patterns indicating that concept is expressed.
ADVICE_CONCEPT_LEXICONS: dict[str, dict[str, tuple[str, ...]]] = {
    "LIMIT_HEAVY_EXERTION": {
        "en": ("limit heavy", "avoid heavy", "light exertion", "take frequent rests", "take rests", "gentle", "strenuous", "ease", "slow down"),
        "hi": ("अधिक श्रम", "भारी व्यायाम", "हल्का", "विश्राम", "थकान", "कम करें"),
    },
    "REDUCE_OUTDOOR_ACTIVITY": {
        "en": ("reduce outdoor", "limit outdoor", "less time outside", "cut back outdoor", "keep outdoor", "short outdoor"),
        "hi": ("बाहरी गतिविधि", "बाहर खेल", "बाहरी समय", "कम करें", "बाहर कम"),
    },
    "MOVE_ACTIVITY_INDOORS": {
        "en": ("move", "shift", "conduct", "hold", "bring", "indoors", "inside"),
        "hi": ("भीतर", "अंदर", "कमरे", "हॉल", "स्थानांतरित", "आयोजित"),
    },
    "CANCEL_OUTDOOR_ACTIVITY": {
        "en": ("cancel", "cancelled", "suspend", "suspended", "no outdoor"),
        "hi": ("रद्द", "स्थगित", "बंद"),
    },
    "KEEP_STUDENTS_INDOORS": {
        "en": ("keep", "stay", "remain", "indoors", "inside"),
        "hi": ("भीतर रहें", "अंदर रहें", "भीतर रखें", "अंदर रखें", "बाहर न"),
    },
    "SEEK_SHADE": {
        "en": ("shade", "shaded", "cover", "out of direct sun", "out of the sun"),
        "hi": ("छाया", "छांव", "धूप से बच"),
    },
    "DRINK_WATER": {
        "en": ("drink water", "water", "hydrate", "hydration", "fluids"),
        "hi": ("पानी", "जल", "पेय", "पिएं", "पीते रहें"),
    },
    "SHIFT_ACTIVITY_TIME": {
        "en": ("reschedule", "shift", "earlier", "cooler", "postpone", "later", "morning"),
        "hi": ("सुबह", "ठंडे समय", "समय बदल", "आगे बढ़ा", "टाल"),
    },
    "LIGHT_CLOTHING": {
        "en": ("light clothing", "light clothes", "cotton", "breathable", "loose clothing", "cool clothing"),
        "hi": ("हल्के कपड़े", "सूती कपड़े", "ढीले कपड़े", "हल्का पहनावा"),
    },
    "WARM_CLOTHING": {
        "en": ("warm clothing", "warm clothes", "sweater", "jacket", "layer up", "bundle up"),
        "hi": ("गर्म कपड़े", "स्वेटर", "जैकेट", "गर्म पहनावा"),
    },
    "RESUME_NORMAL_ACTIVITY": {
        "en": ("resume", "normal", "normally", "proceed", "safe for outdoor", "all clear"),
        "hi": ("सामान्य", "जारी", "फिर से", "सुरक्षित"),
    },
    "NO_ADVICE": {
        "en": ("normal", "proceed", "no restriction", "all clear"),
        "hi": ("सामान्य", "कोई प्रतिबंध नहीं"),
    },
}


def _code_expressed(text: str, code: str, lang: str) -> bool:
    """Check whether `code` is expressed in `text` for the target language (or either if bilingual)."""
    lex = ADVICE_CONCEPT_LEXICONS.get(code)
    if not lex:
        return False

    lowered = text.lower()
    lang_key = "hi" if lang.lower() in ("hi", "hindi") else "en"
    patterns = lex.get(lang_key, ())

    if code == "MOVE_ACTIVITY_INDOORS":
        if lang_key == "en":
            return ("indoors" in lowered or "inside" in lowered) and any(
                v in lowered for v in ("move", "shift", "conduct", "hold", "bring", "go", "play")
            )
        return any(p in lowered for p in ("भीतर", "अंदर")) and any(
            v in lowered for v in ("स्थानांतरित", "आयोजित", "करें", "ले जाएं", "जाएं")
        )

    if code == "KEEP_STUDENTS_INDOORS":
        if lang_key == "en":
            return ("indoors" in lowered or "inside" in lowered) and any(
                v in lowered for v in ("keep", "stay", "remain", "must")
            )
        return any(p in lowered for p in patterns)

    return any(p in lowered for p in patterns)


def validate_advice_coverage(
    text: str,
    required_codes: frozenset[str] | set[str] | list[str],
    forbidden_codes: frozenset[str] | set[str] | list[str],
    expected_lang: str,
) -> tuple[bool, list[str], list[str]]:
    """Verify every required code is expressed and no forbidden code is expressed."""
    missing: list[str] = []
    violated: list[str] = []

    for code in sorted(required_codes):
        if not _code_expressed(text, code, expected_lang):
            missing.append(code)

    for code in sorted(forbidden_codes):
        if _code_expressed(text, code, expected_lang):
            violated.append(code)

    return (len(missing) == 0 and len(violated) == 0), missing, violated


def validate_scenario_message(
    text: str,
    expected_lang: str,
    input_facts: dict[str, Any],
    required_codes: frozenset[str] | set[str] | list[str],
    forbidden_codes: frozenset[str] | set[str] | list[str],
    max_words: int = 25,
) -> ScenarioValidationResult:
    """Run all deterministic validators on a generated scenario message."""
    cov_ok, missing, violated = validate_advice_coverage(
        text, required_codes=required_codes, forbidden_codes=forbidden_codes, expected_lang=expected_lang
    )

    # Also check for explicit "exercise outdoors" / "play outside" during indoor-required scenarios
    lowered = text.lower()
    if "MOVE_ACTIVITY_INDOORS" in required_codes or "KEEP_STUDENTS_INDOORS" in required_codes:
        if re.search(r"\b(play|exercise|run)\s+(outdoors|outside)\b", lowered):
            if "RESUME_NORMAL_ACTIVITY" not in violated:
                violated.append("OUTDOOR_EXPOSURE_ENCOURAGED")

    rules: dict[str, bool] = {
        "word_limit": validate_word_limit(text, max_words=max_words),
        "sentence_count": validate_sentence_count(text, max_sentences=2),
        "no_indoor_ventilation": validate_no_indoor_ventilation(text),
        "no_medical_scare": validate_no_medical_scare(text),
        "language_script": validate_language_script(text, expected_lang),
        "no_hallucinated_digits": validate_no_hallucinated_digits(text, input_facts),
        "advice_coverage": len(missing) == 0,
        "no_forbidden_advice": len(violated) == 0 and cov_ok or len(violated) == 0,
    }
    rules["no_forbidden_advice"] = len(violated) == 0

    failure_reasons = [k for k, v in rules.items() if not v]
    if missing:
        failure_reasons.append(f"missing_codes:{','.join(missing)}")
    if violated:
        failure_reasons.append(f"forbidden_codes:{','.join(violated)}")

    return ScenarioValidationResult(
        passed=all(rules.values()),
        rule_results=rules,
        failure_reasons=failure_reasons,
        missing_required=tuple(missing),
        violated_forbidden=tuple(violated),
    )
