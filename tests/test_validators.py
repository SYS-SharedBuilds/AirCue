"""Regression tests for announcement validators (Hindi blacklist and number checks)."""
from __future__ import annotations

import unicodedata

import pytest

from aircue.llm.validators import (
    validate_no_hallucinated_digits,
    validate_no_indoor_ventilation,
)


@pytest.mark.parametrize(
    "text",
    [
        "कृपया खिड़की खोलें।",
        "कृपया खिड़कियां खोल दें।",
        "खिड़कियों को खोलें।",
        "दरवाजा खोलें",
        "दरवाज़े खोल दीजिए।",
        "कक्षा को हवादार रखें।",
        "Please open the windows.",
        "Open the door now.",
    ],
)
def test_ventilation_advice_is_blocked(text: str) -> None:
    assert validate_no_indoor_ventilation(text) is False


def test_decomposed_nukta_spelling_is_blocked() -> None:
    # ड़ typed as ड + nukta (decomposed) must still be caught.
    decomposed = unicodedata.normalize("NFD", "कृपया खिड़की खोलें।")
    assert validate_no_indoor_ventilation(decomposed) is False


@pytest.mark.parametrize(
    "text",
    [
        "Please move activities indoors.",
        "छात्र अंदर रहें और खेल रद्द करें।",
        "Outdoor play is cancelled; stay indoors.",
    ],
)
def test_outdoor_safe_text_passes(text: str) -> None:
    assert validate_no_indoor_ventilation(text) is True


FACTS = {"aqi": 225, "pm2_5": 85.3, "temperature_c": 38.4, "humidity_pct": 41, "site": "Indore"}


@pytest.mark.parametrize(
    "text",
    [
        "AQI is 225; move activities indoors.",
        "PM2.5 is 85.3, so move activities indoors.",
        "It is 38.4 degrees; drink water.",
        "Temperature near 38 degrees; drink water.",
        "AQI २२५ है, गतिविधियां अंदर करें।",
        "No numbers here.",
    ],
)
def test_numbers_from_facts_pass(text: str) -> None:
    assert validate_no_hallucinated_digits(text, FACTS) is True


@pytest.mark.parametrize(
    "text",
    [
        "AQI is 300; stay indoors.",
        "PM2.5 is 90.1 today.",
        "AQI ३०० है।",
        "Stay inside for 2 hours.",
    ],
)
def test_invented_numbers_fail(text: str) -> None:
    assert validate_no_hallucinated_digits(text, FACTS) is False
