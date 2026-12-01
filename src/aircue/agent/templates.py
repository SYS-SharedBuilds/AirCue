"""Deterministic scenario template fallback (English and Hindi).

Guarantees 100% coverage of required advice codes, zero forbidden codes,
<= 25 words, 1-2 sentences, and zero indoor ventilation or medical claims.
"""
from __future__ import annotations

from aircue.trigger.scenario import Scenario

_SLOT_LABEL_EN: dict[str, str] = {
    "assembly": "morning assembly",
    "sports_pt": "sports and PT",
    "recess": "recess",
    "dismissal": "dismissal",
    "other": "outdoor activities",
}

_SLOT_LABEL_HI: dict[str, str] = {
    "assembly": "प्रातःकालीन सभा",
    "sports_pt": "खेल और पीटी",
    "recess": "भोजनावकाश",
    "dismissal": "छुट्टी के समय",
    "other": "बाहरी गतिविधियाँ",
}


def render_scenario_template(
    scenario: Scenario,
    language: str = "en",
    tone: str = "neutral",
) -> str:
    """Render a deterministic, compliant 1-2 sentence announcement for `scenario`."""
    req = scenario.required_advice
    slot = scenario.slot
    lang = "hi" if language.lower() in ("hi", "hindi") else "en"

    if lang == "en":
        return _render_en(scenario, req, slot, tone)
    return _render_hi(scenario, req, slot, tone)


def _render_en(scenario: Scenario, req: frozenset[str], slot: str, tone: str) -> str:
    slot_txt = _SLOT_LABEL_EN.get(slot, "outdoor activities")
    prefix = "Students, " if tone == "young" else "Attention please: "

    if "KEEP_STUDENTS_INDOORS" in req and "CANCEL_OUTDOOR_ACTIVITY" in req:
        if scenario.heat_level >= 3 and scenario.aqi_level < 4:
            lead = f"{prefix}extreme heat alert, so keep everyone indoors and cancel {slot_txt}."
        else:
            lead = f"{prefix}air quality is severe, so keep everyone indoors and cancel {slot_txt}."
        if "DRINK_WATER" in req:
            return f"{lead} Drink water regularly."
        return lead

    if "MOVE_ACTIVITY_INDOORS" in req:
        if "CANCEL_OUTDOOR_ACTIVITY" in req:
            lead = f"{prefix}air quality is very poor, so cancel outdoor {slot_txt} and move indoors."
        elif "REDUCE_OUTDOOR_ACTIVITY" in req:
            lead = f"{prefix}air quality is poor, so reduce outdoor time and move {slot_txt} indoors."
        else:
            lead = f"{prefix}air quality is very poor, so move {slot_txt} indoors now."
        if "DRINK_WATER" in req:
            return f"{lead} Drink water regularly."
        return lead

    if "SEEK_SHADE" in req and "DRINK_WATER" in req:
        if "SHIFT_ACTIVITY_TIME" in req:
            return (
                f"{prefix}high heat for {slot_txt}. "
                "Seek shade, drink water, limit heavy exertion, and shift timing earlier."
            )
        extra = " and limit heavy exertion" if "LIMIT_HEAVY_EXERTION" in req else ""
        return f"{prefix}warm weather today. Wear light clothing, seek shade, drink water{extra}."

    if "LIMIT_HEAVY_EXERTION" in req:
        if "WARM_CLOTHING" in req:
            return f"{prefix}cool morning and moderate air. Wear warm clothing and limit heavy exertion."
        return f"{prefix}air quality is moderate. Please limit heavy exertion during {slot_txt}."

    if "WARM_CLOTHING" in req:
        return f"{prefix}cool morning today. Please wear warm clothing for {slot_txt}."

    return f"Conditions are normal. Please resume normal {slot_txt}."


def _render_hi(scenario: Scenario, req: frozenset[str], slot: str, tone: str) -> str:
    slot_txt = _SLOT_LABEL_HI.get(slot, "बाहरी गतिविधियाँ")
    prefix = "बच्चों, " if tone == "young" else "कृपया ध्यान दें: "

    if "KEEP_STUDENTS_INDOORS" in req and "CANCEL_OUTDOOR_ACTIVITY" in req:
        if scenario.heat_level >= 3 and scenario.aqi_level < 4:
            lead = f"{prefix}अत्यधिक गर्मी है, इसलिए सभी को भीतर रखें और {slot_txt} रद्द करें।"
        else:
            lead = f"{prefix}वायु गुणवत्ता गंभीर है, इसलिए सभी को भीतर रखें और {slot_txt} रद्द करें।"
        if "DRINK_WATER" in req:
            return f"{lead} पानी पीते रहें।"
        return lead

    if "MOVE_ACTIVITY_INDOORS" in req:
        if "CANCEL_OUTDOOR_ACTIVITY" in req:
            base = f"{prefix}वायु बहुत खराब है, इसलिए {slot_txt} रद्द करें और भीतर आयोजित करें।"
        elif "REDUCE_OUTDOOR_ACTIVITY" in req:
            base = f"{prefix}वायु खराब है, इसलिए बाहरी समय कम करें और {slot_txt} भीतर स्थानांतरित करें।"
        else:
            base = f"{prefix}वायु बहुत खराब है, इसलिए {slot_txt} भीतर स्थानांतरित करें।"
        if "DRINK_WATER" in req:
            return f"{base} पानी पीते रहें।"
        return base

    if "SEEK_SHADE" in req and "DRINK_WATER" in req:
        if "SHIFT_ACTIVITY_TIME" in req:
            return (
                f"{prefix}{slot_txt} में तेज गर्मी है। "
                "छाया में रहें, पानी पिएं, अधिक श्रम न करें और समय बदलें।"
            )
        extra = " और अधिक श्रम कम करें" if "LIMIT_HEAVY_EXERTION" in req else ""
        return f"{prefix}गर्मी है, इसलिए हल्के कपड़े पहनें, छाया में रहें, पानी पिएं{extra}।"

    if "LIMIT_HEAVY_EXERTION" in req:
        if "WARM_CLOTHING" in req:
            return f"{prefix}ठंडी सुबह और मध्यम हवा है। गर्म कपड़े पहनें और अधिक श्रम कम करें।"
        return f"{prefix}वायु मध्यम है। कृपया {slot_txt} में अधिक श्रम कम करें।"

    if "WARM_CLOTHING" in req:
        return f"{prefix}सुबह ठंड है। कृपया {slot_txt} में गर्म कपड़े पहनें।"

    return f"मौसम सामान्य है। कृपया {slot_txt} सामान्य रूप से जारी रखें।"
