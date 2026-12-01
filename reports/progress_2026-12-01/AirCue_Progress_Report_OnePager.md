# AirCue Progress Report — One-Page Mentor Summary (2026-12-01)

**Author:** Yusuf Malu Bhai Wala (B.Tech CSE, PIEMR Indore) | **Mentor:** [MENTOR NAME] | **Overall Status:** **AMBER (52.7 / 100)**

### Project Status at a Glance
AirCue is an outdoor-only school AQI and thermal-stress voice advisory system where deterministic Python state machines (`aircue.trigger`) decide *when* to speak and *which* advice is required, while an LLM/reviewed bank supplies only validated English/Hindi wording spoken via local `VoiceStudio` (`AGPL-3.0` HTTP boundary) or offline fallbacks.

| Area | Status | Key Evidence |
|---|---|---|
| Core Trigger, Heat/Cold & Advice Table | `VERIFIED` | `38/38` pytest pass, strict `mypy` clean, Indore/Katni/Dindori replay `[E-004, E-005, E-011]` |
| Dataset (`2026-11-30`) | `VERIFIED` | `210,770` rows, `87` locations, `0` rows `> fetched_at`, `0` temporal overlap `[E-009]` |
| Voice Enrollment, Consent & Wizard | `VERIFIED` (fixtures) | PIN-locked FastAPI wizard, quality gates, ASR consent match; `0` live enrollments `[E-004, E-015]` |
| Message Bank & Clips | `PARTIAL` | `400/400` pass validators (`0` reviewed); `600/600` `beep` WAVs (`-17.60 dBFS`) `[E-013, E-014]` |
| LLM Benchmark V2 | `PENDING (RUNTIME)` | `1,040`-call / `6`-day plan ready; `0` live rows (`40` `MOCK` rows only) `[E-016]` |
| Firmware & Paper Build | `NOT VERIFIED` | `pio` and `pdflatex` not installed; `8` `% VERIFY` refs open in `refs.bib` `[E-017, E-018]` |

### Immediate Next Steps (Next 7 Days)
1. **Commit working tree** (`547` uncommitted paths on `main`) `[E-001]`.
2. **Start VoiceStudio & run live 3-clip enrollment** + `aircue voice test` to measure real EN/HI intelligibility `[E-015]`.
3. **Run live `aircue benchmark v2`** across the 6-day free-tier schedule (or 1 day with $10 OpenRouter top-up) `[E-016]`.
4. **Human review** of `data/message_bank.jsonl` (`0/400`) and `docs/HINDI_REVIEW.md` `[E-013]`.
