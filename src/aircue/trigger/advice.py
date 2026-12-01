"""Outdoor activity guidance and complete required-advice rule table.

Precautionary and non-diagnostic guidance derived from India CPCB NAQI and
NOAA/IMD heat-stress guidance. Strictly excludes all indoor ventilation,
window, and door references.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NamedTuple


class ActivityAdvice(NamedTuple):
    level: int
    name: str
    summary: str
    action_en: str
    action_hi: str


OUTDOOR_ADVICE_TABLE: dict[int, ActivityAdvice] = {
    0: ActivityAdvice(
        level=0,
        name="Normal",
        summary="Air quality is acceptable for all outdoor school activities.",
        action_en="Outdoor activities can proceed normally.",
        action_hi="सभी बाहरी गतिविधियाँ सामान्य रूप से जारी रखी जा सकती हैं।",
    ),
    1: ActivityAdvice(
        level=1,
        name="Moderate",
        summary="Sensitive students should avoid prolonged heavy physical exertion.",
        action_en="Students with breathing sensitivity should take frequent rests outdoors.",
        action_hi="सांस की संवेदनशीलता वाले छात्र बाहरी गतिविधियों में अधिक श्रम न करें।",
    ),
    2: ActivityAdvice(
        level=2,
        name="Poor",
        summary="Air quality is poor. Reduce outdoor exertion and prefer indoor play.",
        action_en="Please reduce outdoor sports and conduct light activities indoors.",
        action_hi="कृपया बाहरी खेलकूद कम करें और गतिविधियाँ भीतर आयोजित करें।",
    ),
    3: ActivityAdvice(
        level=3,
        name="Very Poor",
        summary="Air quality is very poor. Move all outdoor activities indoors.",
        action_en="Please move all outdoor sports and physical training indoors immediately.",
        action_hi="कृपया सभी बाहरी खेल और सभा तुरंत भीतर स्थानांतरित करें।",
    ),
    4: ActivityAdvice(
        level=4,
        name="Severe",
        summary="Air quality is severe. Strictly avoid outdoor exposure; cancel outdoor activities.",
        action_en="Please keep all students indoors and cancel all outdoor activities.",
        action_hi="कृपया सभी छात्रों को भीतर रखें और बाहरी गतिविधियाँ रद्द करें।",
    ),
}


def get_advice(level: int) -> ActivityAdvice:
    """Retrieve outdoor activity advice for a given alert level (0 to 4)."""
    clamped = max(0, min(4, level))
    return OUTDOOR_ADVICE_TABLE[clamped]


AdviceCode = Literal[
    "LIMIT_HEAVY_EXERTION",
    "REDUCE_OUTDOOR_ACTIVITY",
    "MOVE_ACTIVITY_INDOORS",
    "CANCEL_OUTDOOR_ACTIVITY",
    "KEEP_STUDENTS_INDOORS",
    "SEEK_SHADE",
    "DRINK_WATER",
    "SHIFT_ACTIVITY_TIME",
    "LIGHT_CLOTHING",
    "WARM_CLOTHING",
    "RESUME_NORMAL_ACTIVITY",
    "NO_ADVICE",
]

ALL_ADVICE_CODES: tuple[AdviceCode, ...] = (
    "LIMIT_HEAVY_EXERTION",
    "REDUCE_OUTDOOR_ACTIVITY",
    "MOVE_ACTIVITY_INDOORS",
    "CANCEL_OUTDOOR_ACTIVITY",
    "KEEP_STUDENTS_INDOORS",
    "SEEK_SHADE",
    "DRINK_WATER",
    "SHIFT_ACTIVITY_TIME",
    "LIGHT_CLOTHING",
    "WARM_CLOTHING",
    "RESUME_NORMAL_ACTIVITY",
    "NO_ADVICE",
)

AQI_LEVELS: tuple[int, ...] = (0, 1, 2, 3, 4)
HEAT_LEVELS: tuple[int, ...] = (0, 1, 2, 3)
COLD_LEVELS: tuple[int, ...] = (0, 1)
SLOTS: tuple[str, ...] = ("assembly", "sports_pt", "recess", "dismissal", "other")


@dataclass(frozen=True)
class AdviceSpec:
    """Required and forbidden advice codes for a composite scenario."""

    required: frozenset[str]
    forbidden: frozenset[str]


def normalize_slot(slot: str) -> str:
    """Normalize timetable slot names to canonical SLOTS."""
    s = (slot or "other").strip().lower()
    if s in ("assembly", "sports_pt", "recess", "dismissal"):
        return s
    return "other"


def compute_advice_rule(
    aqi_level: int,
    heat_level: int,
    cold_level: int,
    slot: str,
) -> AdviceSpec:
    """Deterministic precedence rule mapping (aqi_level, heat_level, cold_level, slot) -> AdviceSpec.

    Precedence (more severe hazard always dominates):
    1. Extreme hazard (AQI Severe=4 OR Heat Extreme=3): keep students indoors & cancel outdoor activity.
    2. Very Poor air (AQI=3): move activity indoors & cancel outdoor sports/recess.
    3. Poor air (AQI=2): move activity indoors & reduce outdoor activity (never shade-based outdoor play).
    4. High heat (Heat=2) with AQI < 2: seek shade, drink water, limit heavy exertion, shift activity time.
    5. Caution heat (Heat=1) with AQI < 2: drink water, seek shade, light clothing.
    6. Moderate air (AQI=1) with Heat=0: limit heavy exertion.
    7. Cool morning (Cold=1) with Heat=0 and AQI < 2: warm clothing.
    8. All normal (0, 0, 0): resume normal activity / no restrictions.
    """
    aqi = max(0, min(4, int(aqi_level)))
    heat = max(0, min(3, int(heat_level)))
    cold = max(0, min(1, int(cold_level)))
    norm_slot = normalize_slot(slot)

    required: set[str] = set()
    forbidden: set[str] = set()

    # Tier 1: Severe AQI (4) or Extreme Heat (3) -> stay indoors
    if aqi == 4 or heat == 3:
        required.update({"KEEP_STUDENTS_INDOORS", "CANCEL_OUTDOOR_ACTIVITY"})
        if heat >= 1:
            required.add("DRINK_WATER")
        forbidden.update({"RESUME_NORMAL_ACTIVITY", "NO_ADVICE", "SEEK_SHADE"})
        if heat >= 1:
            forbidden.add("WARM_CLOTHING")
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 2: Very Poor AQI (3) -> move indoors
    if aqi == 3:
        required.add("MOVE_ACTIVITY_INDOORS")
        if norm_slot in ("sports_pt", "recess"):
            required.add("CANCEL_OUTDOOR_ACTIVITY")
        if heat >= 1:
            required.add("DRINK_WATER")
        forbidden.update({"RESUME_NORMAL_ACTIVITY", "NO_ADVICE", "SEEK_SHADE"})
        if heat >= 1:
            forbidden.add("WARM_CLOTHING")
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 3: Poor AQI (2) -> move indoors (no shade-based outdoor play even if hot)
    if aqi == 2:
        required.update({"MOVE_ACTIVITY_INDOORS", "REDUCE_OUTDOOR_ACTIVITY"})
        if heat >= 1:
            required.add("DRINK_WATER")
        forbidden.update({"RESUME_NORMAL_ACTIVITY", "NO_ADVICE", "SEEK_SHADE"})
        if heat >= 1:
            forbidden.add("WARM_CLOTHING")
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 4: High Heat (2) with AQI <= 1
    if heat == 2:
        required.update({"SEEK_SHADE", "DRINK_WATER", "LIMIT_HEAVY_EXERTION"})
        if norm_slot in ("sports_pt", "recess", "assembly"):
            required.add("SHIFT_ACTIVITY_TIME")
        forbidden.update({"RESUME_NORMAL_ACTIVITY", "NO_ADVICE", "WARM_CLOTHING"})
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 5: Caution Heat (1) with AQI <= 1
    if heat == 1:
        required.update({"DRINK_WATER", "SEEK_SHADE", "LIGHT_CLOTHING"})
        if norm_slot in ("sports_pt", "recess") or aqi == 1:
            required.add("LIMIT_HEAVY_EXERTION")
        forbidden.update({"RESUME_NORMAL_ACTIVITY", "NO_ADVICE", "WARM_CLOTHING"})
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 6: Moderate AQI (1) with Heat == 0
    if aqi == 1:
        required.add("LIMIT_HEAVY_EXERTION")
        if cold == 1:
            required.add("WARM_CLOTHING")
            forbidden.add("LIGHT_CLOTHING")
        forbidden.update({"CANCEL_OUTDOOR_ACTIVITY", "KEEP_STUDENTS_INDOORS", "NO_ADVICE"})
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 7: Cool morning (Cold == 1) with AQI == 0, Heat == 0
    if cold == 1:
        required.add("WARM_CLOTHING")
        forbidden.update({"LIGHT_CLOTHING", "CANCEL_OUTDOOR_ACTIVITY", "KEEP_STUDENTS_INDOORS"})
        return AdviceSpec(frozenset(required), frozenset(forbidden))

    # Tier 8: Normal (0, 0, 0)
    required.add("RESUME_NORMAL_ACTIVITY")
    forbidden.update({"CANCEL_OUTDOOR_ACTIVITY", "KEEP_STUDENTS_INDOORS", "MOVE_ACTIVITY_INDOORS"})
    return AdviceSpec(frozenset(required), frozenset(forbidden))


SCENARIO_ADVICE_TABLE: dict[tuple[int, int, int, str], AdviceSpec] = {
    (aqi, heat, cold, slot): compute_advice_rule(aqi, heat, cold, slot)
    for aqi in AQI_LEVELS
    for heat in HEAT_LEVELS
    for cold in COLD_LEVELS
    for slot in SLOTS
}


def get_scenario_advice(
    aqi_level: int,
    heat_level: int,
    cold_level: int,
    slot: str,
) -> AdviceSpec:
    """Lookup required and forbidden advice codes from the complete rule table."""
    key = (
        max(0, min(4, int(aqi_level))),
        max(0, min(3, int(heat_level))),
        max(0, min(1, int(cold_level))),
        normalize_slot(slot),
    )
    return SCENARIO_ADVICE_TABLE[key]
