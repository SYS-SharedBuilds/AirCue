# AirCue Major Project Progress Report

**Author:** Yusuf Malu Bhai Wala, B.Tech CSE, Prestige Institute of Engineering Management and Research (PIEMR), Indore  
**Mentor:** [MENTOR NAME]  
**Date:** 2026-12-01 (Asia/Kolkata)  
**Repository:** `https://github.com/SYS-SharedBuilds/AirCue.git` (`main` @ `dea6ef8` + working-tree additions) `[E-001]`

---

## Table of Contents
1. [Executive Summary](#1-executive-summary)
2. [Project Definition and Scope](#2-project-definition-and-scope)
3. [System Architecture](#3-system-architecture)
4. [Implementation Inventory with Proof](#4-implementation-inventory-with-proof)
5. [Data Integrity and Exploratory Analysis](#5-data-integrity-and-exploratory-analysis)
6. [Validation of Trigger and Scenario Logic](#6-validation-of-trigger-and-scenario-logic)
7. [Voice Agent, Messages, and Personalized Voice](#7-voice-agent-messages-and-personalized-voice)
8. [LLM Benchmark Status](#8-llm-benchmark-status)
9. [Software Quality and Engineering Evidence](#9-software-quality-and-engineering-evidence)
10. [Hardware and Field Readiness](#10-hardware-and-field-readiness)
11. [Research Paper Status](#11-research-paper-status)
12. [Today's Updates (2026-12-01) and 7-Day Digest](#12-todays-updates-2026-12-01-and-7-day-digest)
13. [What Remains and 14-Day Execution Plan](#13-what-remains-and-14-day-execution-plan)
14. [Research-Grade Readiness Assessment (Scored Rubric)](#14-research-grade-readiness-assessment-scored-rubric)
15. [Risk Register](#15-risk-register)
16. [Ethics, Privacy, and Compliance](#16-ethics-privacy-and-compliance)
- [Appendices A–G](#appendices)

---

## 1. Executive Summary

AirCue is an event-driven, outdoor-only environmental voice advisory system for schools that monitors ambient particulate matter (PM2.5/PM10), India CPCB National AQI, and thermal stress (heat and optional cold). Deterministic Python state machines (`aircue.trigger`) decide *when* to speak and *which* precautionary actions are required, while an LLM (or human-reviewed message bank) supplies only English/Hindi wording validated against strict rules before playback through local VoiceStudio TTS or offline fallbacks. Across the codebase, deterministic trigger logic, data integrity, offline audio processing, FastAPI setup wizard, and 38 automated tests are working, while live LLM benchmark runs, human Hindi review, live VoiceStudio microphone enrollment, and outdoor Raspberry Pi hardware testing remain open.

**Overall RAG Status: AMBER** — Core engineering, data pipeline, safety logic, and offline test suites are `VERIFIED` `[E-004, E-005, E-009]`, but live benchmark results (`0` live rows; only `40` `MOCK` rows exist `[E-016]`), human review (`0/400` bank entries reviewed `[E-013]`), live voice enrollment (`NOT VERIFIED` `[E-015]`), and outdoor field hardware tests (`NOT VERIFIED` `[E-017]`) are pending.

| Subsystem | Status | One-Line Evidence |
|---|---|---|
| Data Providers & Snapshot (`2026-11-30`) | `VERIFIED` | `210,770` rows, `87` locations, SHA-256 match, `0` rows `> fetched_at` `[E-009]` |
| Trigger, Heat/Cold & Scenario Composer | `VERIFIED` | `38/38` pytest pass, strict `mypy` clean (`7` files), Indore/Katni/Dindori replay `[E-004, E-005, E-011]` |
| Message Bank & Validators | `PARTIAL` | `400/400` pass validators `[E-013]`, `0/400` human-reviewed `PENDING (HUMAN)` |
| Audio Post-Processing & Clips (`beep`) | `VERIFIED` | `600/600` WAVs present, uniform `-17.60 dBFS` `[E-014]` |
| VoiceStudio Integration & Enrollment | `IMPLEMENTED, UNVERIFIED` | OpenAPI `v0.5.8` (`320` paths) wired & tested via `respx`; server offline `[E-015]` |
| Setup Wizard & Mobile/Web PWA | `VERIFIED` | FastAPI PIN/wizard tests pass `[E-004]`, `vite build` (`33` modules), screenshots `[E-006, E-019]` |
| LLM Benchmark (Live V2) | `PENDING (RUNTIME)` | `1,040`-call / `6`-day plan ready; `0` live rows (`40` `MOCK` rows only) `[E-016]` |
| ESP32 Firmware & Outdoor Hardware | `IMPLEMENTED, UNVERIFIED` | `main.cpp` present; `pio` not installed (`NOT VERIFIED`) `[E-017]` |
| Research Paper (`paper/main.tex`) | `PARTIAL` | Drafted (`[MENTOR NAME]` placeholder, `8` `% VERIFY` refs, no `pdflatex`) `[E-018]` |

**Top 5 Achievements:**
1. Enforced strict `timestamp <= fetched_at` ingestion filtering (`0` future rows across `210,770` observations) `[E-009]`.
2. Built and verified `HeatMonitor`, `ColdMonitor` (off by default), `ScenarioMonitor`, and exhaustive 200-tuple `SCENARIO_ADVICE_TABLE` `[E-004, E-005]`.
3. Integrated VoiceStudio `v0.5.8` (`320`-path OpenAPI schema saved) with consent-phrase transcription verification, clip quality gates, PIN-locked setup wizard, and append-only audit logging `[E-004, E-015]`.
4. Built `600` PA-normalized WAV clips (`0` missing) and `400` validator-passing English/Hindi bank entries `[E-013, E-014]`.
5. Wired the React/Tailwind mobile + web PWA to live FastAPI/Express endpoints and verified production build `[E-006, E-019]`.

**Top 5 Risks:** (1) `0` live LLM benchmark rows (`6`-day free-tier quota); (2) `measured_station` and `model_cams` strata have `0` temporal overlap (`2026-07-14` vs `2026-08-30`) `[E-009]`; (3) `0/400` message-bank entries human-reviewed `[E-013]`; (4) live VoiceStudio microphone enrollment and Hindi cloning intelligibility not yet measured `[E-015]`; (5) ESP32 + PA horn not yet compiled/field-tested `[E-017]`.

**Three Things Needed From the Author This Week:** (1) Commit the `547` uncommitted working-tree paths `[E-001]`; (2) Start VoiceStudio and run live 3-clip enrollment + `aircue voice test` `[E-015]`; (3) Start `aircue benchmark v2` daily runs and coordinate Hindi review `[E-013, E-016]`.

---

## 2. Project Definition and Scope

AirCue fulfills five mentor deliverables: **(M1)** an outdoor-only adaptation of the indoor $CO_2$ voice feedback guide (`docs/reference/Classroom_Voice_Feedback_System_Speaks_When_CO2_Rises.pdf`) `[E-002]`; **(M2)** a multi-model LLM benchmark on real Indian AQI/weather data `[E-016]`; **(M3)** an IEEE conference paper (`paper/main.tex`) `[E-018]`; **(M4)** a scenario-aware bilingual voice agent `[E-013]`; and **(M5)** local voice cloning/synthesis via `VoiceStudio` (`debpalash/VoiceStudio`) `[E-015]`.

Scope evolution is documented in `docs/DECISIONS.md` (ADR-001 through ADR-015):
- **Indoor $\rightarrow$ Outdoor:** Removed all indoor ventilation/window/door cues; anchored to CPCB NAQI and NWS/IMD-informed thermal thresholds (ADR-001, ADR-008, ADR-009) `[E-004]`.
- **Models:** Uses free-tier OpenRouter models now (`agent.llm.model` configurable; Claude models addable via config without code changes, ADR-003).
- **Personalized Voice:** Added PIN-protected setup wizard, adult-only hash-signed consent, ASR consent-phrase verification, and local-only `VoiceStudio` HTTP boundary (ADR-010, ADR-013, ADR-014, ADR-015) `[E-004, E-015]`.

---

## 3. System Architecture

![AirCue System Architecture](figures/architecture_diagram.png)

Core invariant: **deterministic Python code decides *when* to speak and *which* advice codes are required; the LLM (or reviewed bank) only writes wording**, which is checked by `validate_announcement` and falls back to deterministic templates on any violation `[E-004]`.

---

## 4. Implementation Inventory with Proof

Repository totals: `76` Python files (`11,405` LOC), `18` JSX files (`4,584` LOC), `11` Markdown files (`682` LOC), `5` YAML files (`868` LOC), `3` LaTeX files (`121` LOC) `[E-002]`.

| Subsystem | Key Files | Status | Evidence |
|---|---|---|---|
| Data Providers & Store | `src/aircue/data/store.py`, `open_meteo.py`, `open_meteo_weather.py`, `openaq.py` | `VERIFIED` | `[E-004, E-009]` |
| Trigger, Heat & Cold Monitors | `src/aircue/trigger/engine.py`, `aqi.py`, `heat.py`, `levels.py` | `VERIFIED` | `[E-004, E-005, E-011]` |
| Scenario Composer & Advice Table | `src/aircue/trigger/scenario.py`, `advice.py` | `VERIFIED` | `[E-004, E-005]` |
| Messages & Agent Bank | `src/aircue/messages/`, `src/aircue/agent/bank.py`, `generator.py`, `validate.py` | `VERIFIED` | `[E-004, E-013]` |
| LLM Clients, Discovery & Validators | `src/aircue/llm/openrouter.py`, `openai_compat.py`, `discovery.py`, `validators.py` | `PARTIAL` | `[E-004, E-016]` |
| Benchmark Harness & Reporting | `src/aircue/benchmark/runner.py`, `tasks.py`, `metrics.py`, `quota.py`, `report.py` | `VERIFIED` (`MOCK`) | `[E-004, E-016]` |
| TTS, Postprocess & VoiceStudio | `src/aircue/audio/voicestudio.py`, `tts.py`, `postprocess.py`, `clips.py` | `IMPLEMENTED, UNVERIFIED` | `[E-004, E-014, E-015]` |
| Voice Enrollment & Setup Wizard | `src/aircue/voice/*.py`, `src/aircue/setup/state.py`, `web_api.py` | `VERIFIED` (fixtures) | `[E-004, E-015]` |
| Service, Schedule & MQTT | `src/aircue/control/service.py`, `schedule.py`, `controls.py`, `transport/mqtt.py` | `VERIFIED` (offline) | `[E-004, E-011]` |
| ESP32 Firmware | `firmware/esp32/src/main.cpp`, `platformio.ini` | `IMPLEMENTED, UNVERIFIED` | `[E-017]` |
| Web App & Mobile PWA | `web/client/src/`, `web/server/index.js`, `bridge.py` | `VERIFIED` (build/UI) | `[E-006, E-019]` |
| Paper Pipeline | `paper/main.tex`, `paper/refs.bib`, `paper/build_results.py` | `PARTIAL` | `[E-018]` |

---

## 5. Data Integrity and Exploratory Analysis

Re-verification of `data/snapshots/aqi_snapshot_2026-11-30.csv` `[E-009]`:
- **SHA-256:** `1a59d14b60e20e6cde14a1240355cb62d365c46668abfa427f8f738e6f89a928` (exact match to JSON manifest).
- **Volume & Integrity:** `210,770` rows across `87` unique locations; `0` rows with `timestamp > fetched_at`; `0` exact duplicates; `0` impossible PM2.5 or temperature values; `0` nulls in core columns (`pm2_5`, `pm10`, `cpcb_aqi`, `temperature_c`, `humidity_pct`, `apparent_temp_c`).
- **Strata:** `measured_station` = `89,330` rows (`32` locations, `2018-03-09` to `2026-07-14`); `model_cams` = `121,440` rows (`55` locations, `2026-08-30` to `2026-11-29`).
- **Category Imbalance:** Good `90,138`, Satisfactory `83,382`, Moderate `30,456`, Poor `4,244`, Very Poor `2,079`, Severe `471` (`0.22%` Severe).
- **Temporal Gap Finding:** `measured_station` max timestamp (`2026-07-14`) precedes `model_cams` min timestamp (`2026-08-30`), so **global temporal overlap = `False`** `[E-009]`. CAMS-vs-measured bias/RMSE/correlation cannot be computed on this snapshot without fetching overlapping recent OpenAQ station data.

![EDA AQI and Temperature Distributions](figures/eda_aqi_temp_dist.png)
![EDA Category Counts by Stratum](figures/eda_category_stratum.png)

---

## 6. Validation of Trigger and Scenario Logic

Fresh deterministic replay over `aqi_snapshot_2026-11-30.csv` `[E-011]`:
- **Indore (`92.0` days, `ColdMonitor` off):** `276` events (`3.00/day`, `21.01/week`), `min_dwell_s = 3600` (no rapid flapping), `cold_events = 0` (`escalate: 61, reminder: 110, recovered: 54, change: 45, improving: 6`).
- **Gole Bazar, Katni - MPPCB (highest mean AQI, `86.9` days):** `849` events (`9.77/day`, `68.39/week`), `min_dwell_s = 1800`, `cold_events = 0` (`escalate: 175, reminder: 444, recovered: 40, change: 47, improving: 143`).
- **Dindori (`92.0` days, `ColdMonitor` enabled):** `105` events (`1.14/day`, `7.99/week`), `min_dwell_s = 3600`, `cold_events = 7` (all pre-school hours; `ColdMonitor` remains disabled by default in `configs/aircue.yaml`).
- **Threshold Provenance:** Heat/cold thresholds are documented in ADR-008 as *informed by* NWS Rothfusz and IMD/NDMA guidance; `8` `% VERIFY` citation tags remain open in `paper/refs.bib` `[E-012, E-018]`.

---

## 7. Voice Agent, Messages, and Personalized Voice

- **Message Bank (`data/message_bank.jsonl`):** `400` entries (`200` `en`, `200` `hi`; `80` per slot across `assembly`, `sports_pt`, `recess`, `dismissal`, `other`), `400/400` pass deterministic validators, **`0/400` human-reviewed** `[E-013]`.
- **Clips (`clips/manifest.json`):** `600` WAV files rendered with `beep` backend, `0` missing files, uniform RMS `-17.60 dBFS` `[E-014]`.
- **VoiceStudio & Live Enrollment:** Installed `VoiceStudio v0.5.8` OpenAPI schema (`320` paths) saved to `docs/reference/voicestudio_openapi.json`, but `VoiceStudio` is not running (`Connection refused` on `127.0.0.1:3900`) and **`data/voices/` does not exist (no live enrollment has been run)** `[E-015]`. Fixture tests verify consent gating, quality gates, transcription verification, deletion, and audit logging offline `[E-004]`.

---

## 8. LLM Benchmark Status

- **Plan (`aircue benchmark plan`):** `4` target models × `260` calls (`160` T1 + `100` T2) = `1,040` total API calls; `180/day` free-tier budget $\rightarrow$ **`6` days** (`52` calls remaining today in `results/quota.json`) `[E-016]`.
- **Current `results/raw/latest_run.jsonl`:** `40` rows total — **all `40` are `MOCK` rows** (`mock/gemma-4-31b-it:mock` and `mock/nemotron-3.5-lightning:mock`), **`0` live LLM results exist** `[E-016]`.
- *(Label: `MOCK`)* Mock summary (`results/report/summary.md`): `100.0%` T1 Pass Rate, `0.0%` T2 Speak/Level Acc, `0.35s` p95 latency `[E-016]`.

---

## 9. Software Quality and Engineering Evidence

- **Tests (`pytest -v`):** `38 passed` (`0` failed, `0` skipped) `[E-004]`.
- **Lint & Types:** `ruff check src tests` passed; `mypy src/aircue/trigger` passed (`7` source files, `0` issues) `[E-005]`.
- **Reproducibility:** Fresh clone from `HEAD` (`dea6ef8`) passed `make all-offline` (`12` tests in `HEAD`); `web/client` `vite build` succeeded (`33` modules, `777 ms`) `[E-006]`.
- **CI (`gh`):** `gh` CLI not installed on this machine (`NOT VERIFIED`) `[E-008]`.
- **Security:** Zero hardcoded secret patterns in tracked source; `.env` is local and `.gitignore`d `[E-007]`.

---

## 10. Hardware and Field Readiness

- **Firmware:** `firmware/esp32/src/main.cpp` (`1,770` bytes) and `platformio.ini` exist, but `pio` is not installed (`NOT VERIFIED`) `[E-017]`.
- **Field Pilot:** No Raspberry Pi + PA horn + ESP32 outdoor pilot has been run yet `PENDING (HUMAN)`.

---

## 11. Research Paper Status

- `pdflatex` is not installed on this machine (`NOT VERIFIED` build) `[E-018]`.
- `paper/main.tex` contains `[Mentor Name / \textbackslash mentor\{\}]` placeholder; `paper/refs.bib` has `8` `% VERIFY` tags `[E-018]`.
- `paper/figures/` and `paper/tables/` currently reflect `MOCK` benchmark outputs (`40` mock rows) `[E-016, E-018]`.

---

## 12. Today's Updates (2026-12-01) and 7-Day Digest

- **Today (`2026-12-01`):** `0` committed git commits today (`547` uncommitted paths in working tree `[E-001]`). Working-tree additions verified today include: paper NWS/IMD wording alignment, `ColdMonitor` replay check & `aqi_snapshot_2026-11-30.csv` verification `[E-009, E-011]`, 12 Tailwind/React mobile & web PWA screens wired to backend `[E-006, E-019]`, VoiceStudio `v0.5.8` OpenAPI schema capture `[E-015]`, `aircue.setup` PIN-protected wizard + `aircue.voice` enrollment/quality/intelligibility/audit pipeline (`9` new tests passing in `[E-004]`), and `docs/THIRD_PARTY.md` / `ADR-013..015`.
- **Last 7 Days:** `HEAD` is `dea6ef8` (`2026-11-21` — conversational AQI model & dual-tab voice studio) `[E-001]`; all Phase 2/3 changes since `2026-11-21` are currently uncommitted in the working tree.

---

## 13. What Remains and 14-Day Execution Plan

| Day | Date | Milestone / Action | Owner |
|---|---|---|---|
| Day 1 | 2026-12-02 | Commit working tree; start VoiceStudio; run `aircue tts doctor` & live 3-clip enrollment | Author |
| Day 2 | 2026-12-03 | Run `aircue benchmark v2` (Day 1/6 quota); export Hindi review sheets | Author |
| Day 3 | 2026-12-04 | Run `aircue benchmark v2` (Day 2/6); native-speaker review of `HINDI_REVIEW.md` | Author + Reviewer |
| Day 4 | 2026-12-05 | Run `aircue benchmark v2` (Day 3/6); ingest reviewed `message_bank.jsonl` | Author |
| Day 5 | 2026-12-06 | Run `aircue benchmark v2` (Day 4/6); re-render clips with VoiceStudio | Author |
| Day 6 | 2026-12-07 | Run `aircue benchmark v2` (Day 5/6); verify `8` `% VERIFY` citations in `refs.bib` | Author |
| Day 7 | 2026-12-08 | Complete `aircue benchmark v2` (Day 6/6); generate real paper tables/figures | Author |
| Day 8–9 | 2026-12-09..10 | Blinded human rating of LLM outputs (EN/HI, 2 raters/lang) + Fleiss/Cohen $\kappa$ | Author + Raters |
| Day 10–11 | 2026-12-11..12 | Fetch overlapping recent OpenAQ + CAMS data for validation; compile `paper/main.tex` | Author |
| Day 12–13 | 2026-12-13..14 | Raspberry Pi + PA horn + ESP32 outdoor bench/campus demo | Author |
| Day 14 | 2026-12-15 | Mentor sign-off on consent flow, final paper, and tagged release | Mentor + Author |

---

## 14. Research-Grade Readiness Assessment (Scored Rubric)

| # | Criterion (Weight) | Score (0–3) | Weighted | Justification & Evidence |
|---|---|---|---|---|
| 1 | Reproducibility (10) | 2 | 6.7 | Fresh clone `make all-offline` passes, snapshot SHA matches, no tagged release `[E-001, E-006, E-009]` |
| 2 | Data validity (12) | 1 | 4.0 | Zero future rows/nulls `[E-009]`, but `0` temporal overlap between `measured_station` and `model_cams` |
| 3 | System correctness (12) | 3 | 12.0 | `38/38` tests, strict `mypy`, replay across Indore/Katni/Dindori, no flapping `[E-004, E-005, E-011]` |
| 4 | Benchmark design (12) | 1 | 4.0 | Harness & plan ready, but `0` live model runs (`MOCK` only) `[E-016]` |
| 5 | Statistical rigor (10) | 1 | 3.3 | CIs/paired tests implemented in `metrics.py`, not yet run on live data `[E-016]` |
| 6 | Human evaluation (8) | 0 | 0.0 | Rating sheet generator exists; `0` human ratings completed `[E-013, E-016]` |
| 7 | Safety & advice validity (8) | 3 | 8.0 | Complete 200-tuple table, `400/400` validator pass, non-diagnostic wording `[E-004, E-013]` |
| 8 | Voice & personalization (6) | 1 | 2.0 | Full pipeline & `respx` tests pass; `0` live enrollments `[E-004, E-015]` |
| 9 | Engineering quality (6) | 2 | 4.0 | `pytest`, `ruff`, `mypy`, `vite build` green; `547` uncommitted paths & `gh` unverified `[E-001, E-004, E-008]` |
| 10 | Ethics & compliance (6) | 3 | 6.0 | Consent, disclosure, AGPL boundary, licences documented consistently `[E-007, E-015]` |
| 11 | Paper quality (8) | 1 | 2.7 | Structure & ethics written; `8` `% VERIFY` refs, mock tables, `[MENTOR NAME]` open `[E-018]` |
| 12 | Field evidence (2) | 0 | 0.0 | No `pio` compile or outdoor hardware pilot yet `[E-017]` |
| **Total** | **100** | — | **52.7 / 100** | **Current Tier:** Solid engineering prototype / course project; needs live benchmark + human eval + overlapping data for **student conference/workshop paper**. |

**Top 3 Score-Raising Actions:** (1) Run live `aircue benchmark v2` (+15 pts across Criteria 4, 5, 11); (2) Complete human rating sheets & Hindi bank review (+8 pts); (3) Fetch overlapping OpenAQ + CAMS data for stratum validation (+8 pts).

---

## 15. Risk Register

| Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|
| Free-tier OpenRouter model rotation | High | Medium | Snapshot `models discover`, support multiple providers | Author |
| 6-day quota delay on benchmark | High | Medium | Daily cron/resumable runner or $10 top-up | Author |
| Hindi TTS/cloning pronunciation | Medium | High | Round-trip ASR WER gate + built-in fallback | Author |
| Voice-cloning ethics / misuse | Low | High | Adult-only consent, ASR phrase match, PIN lock, audit log | Mentor + Author |
| `measured` vs `model_cams` non-overlap | High | High | Fetch recent OpenAQ station hours overlapping CAMS | Author |
| Dec–Jan cold mornings nagging | Medium | Medium | `ColdMonitor` off by default (`configs/aircue.yaml`) | Author |
| Small-sample / Severe class imbalance (`0.22%`) | Medium | Medium | Stratified scenario sampling (`benchmark/scenarios.py`) | Author |
| Thresholds not clinically validated | Medium | Medium | Framed as *informed by* NWS/IMD; school sign-off required | Mentor + School |
| Hardware not field-tested | High | Medium | Outdoor bench test with Pi + PA horn + ESP32 | Author |
| Claude models not yet evaluated | Medium | Low | Addable via `configs/benchmark.yaml` once key provided | Author |

---

## 16. Ethics, Privacy, and Compliance

AirCue has **zero microphones** on the outdoor school node and collects no student audio `[E-017]`. Staff voice enrollment is strictly opt-in for consenting adults recording their own live voice, with hash-signed consent, spoken-phrase ASR verification, local-only `data/voices/` storage (`.gitignore`d, never exported), append-only `audit.jsonl`, full deletion (`DELETE /profiles/{id}`), and a default automated-announcement chime `[E-004, E-007]`. VoiceStudio (`AGPL-3.0`) runs only as a separate local HTTP service `[E-007, E-015]`. AirCue is an environmental advisory aid, not a certified safety or medical device.

---

## Appendices

- **Appendix A (Methodology):** All commands executed read-only against the product on `2026-12-01` (`Asia/Kolkata`); raw outputs in `evidence/E-001.txt`..`E-019.txt`.
- **Appendix B (Environment):** `Linux YusufT470s 7.0.0-44-generic x86_64`, Intel i7-7600U (4 CPUs), `14 GiB` RAM, Python `3.14.4`, Node `v24.21.0` `[E-003]`.
- **Appendix C (Evidence Index & Hashes):** See [evidence/INDEX.md](evidence/INDEX.md) and [evidence/MANIFEST.sha256](evidence/MANIFEST.sha256).
- **Appendix D (Requirement Traceability Matrix):**
  - M1/M4/M5: `aircue.trigger`, `aircue.agent`, `aircue.voice`, `aircue.setup`, `web/` `[E-004, E-006, E-015, E-019]`
  - M2: `aircue.benchmark`, `configs/benchmark.yaml` `[E-004, E-016]`
  - M3: `paper/main.tex`, `paper/refs.bib`, `paper/build_results.py` `[E-018]`
- **Appendix E (ADR Index):** ADR-001 to ADR-015 in `docs/DECISIONS.md`.
- **Appendix F (Glossary):** CPCB NAQI, CAMS, OpenAQ, WER, PA, NPU, AGPL-3.0.
- **Appendix G (Known Issues / Inconsistencies):**
  1. `547` uncommitted working-tree paths exist on `main` (`HEAD = dea6ef8`), so `git log` alone does not yet show today's or Nov 30's work `[E-001]`.
  2. `measured_station` (`max 2026-07-14`) and `model_cams` (`min 2026-08-30`) have zero temporal overlap in `aqi_snapshot_2026-11-30.csv` `[E-009]`.
  3. `data/message_bank.jsonl` has `400` entries, `0` reviewed (`agent.require_reviewed: true` in `configs/aircue.yaml` will fall back to templates until reviewed) `[E-013]`.
  4. `pdflatex`, `pio`, `gh`, and `pandoc` are not installed on this machine `[E-008, E-017, E-018]`.

---

## UI Screenshots (Headless Chrome)

![Mobile Setup UI (390x844)](figures/ui_mobile_setup.png)
![Desktop Workbench UI (1280x800)](figures/ui_desktop_workbench.png)
