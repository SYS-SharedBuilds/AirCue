"""Intelligibility scoring (WER with Devanagari-aware normalization)."""
from __future__ import annotations

import re
import unicodedata


def normalize_text(text: str, language: str = "en") -> str:
    """Normalize English or Hindi (Devanagari) text for fair WER comparison."""
    norm = unicodedata.normalize("NFC", text).strip()
    if language == "hi":
        # Normalize Devanagari danda/double-danda and punctuation, keep Devanagari + ASCII word chars
        norm = norm.replace("।", " ").replace("॥", " ")
        norm = re.sub(r"[^\w\s\u0900-\u097F]", " ", norm)
    else:
        norm = norm.lower()
        norm = re.sub(r"[^\w\s]", " ", norm)
    return " ".join(norm.split())


def compute_wer(reference: str, hypothesis: str, language: str = "en") -> float:
    """Compute Word Error Rate (WER) between reference and hypothesis strings."""
    ref_words = normalize_text(reference, language=language).split()
    hyp_words = normalize_text(hypothesis, language=language).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    # Levenshtein distance at word level
    dp = list(range(len(hyp_words) + 1))
    for i, rw in enumerate(ref_words, start=1):
        prev = dp[0]
        dp[0] = i
        for j, hw in enumerate(hyp_words, start=1):
            cur = dp[j]
            if rw == hw:
                dp[j] = prev
            else:
                dp[j] = 1 + min(prev, dp[j], dp[j - 1])
            prev = cur
    return round(dp[-1] / len(ref_words), 4)


def intelligibility_score(reference: str, hypothesis: str, language: str = "en") -> float:
    """Return intelligibility score in [0.0, 1.0] as max(0.0, 1.0 - WER)."""
    wer = compute_wer(reference, hypothesis, language=language)
    return round(max(0.0, 1.0 - wer), 4)
