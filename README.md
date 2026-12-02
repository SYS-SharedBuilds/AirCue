# AirCue: Event-Driven Bilingual Voice Advisory System for Outdoor School Environments

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Tests: 60 Passed](https://img.shields.io/badge/Tests-60%20passed-brightgreen.svg)](#software-quality--reproducibility)
[![Ruff & Mypy](https://img.shields.io/badge/Lint%20%26%20Typecheck-Passing-brightgreen.svg)](#software-quality--reproducibility)
[![Dataset: 210,770 Rows](https://img.shields.io/badge/Dataset-210%2C770%20rows%20%7C%2087%20sites-informational.svg)](#dataset-construction--integrity-audit)
[![CPCB NAQI](https://img.shields.io/badge/Standard-India%20CPCB%20NAQI-orange.svg)](#cpcb-naqi--thermal-stress-thresholds)

**AirCue** is an autonomous, event-driven, **outdoor-only** air-quality and thermal-stress voice advisory system for schools (morning assembly grounds, sports/PT fields, playgrounds, and dismissal areas). It monitors ambient particulate matter ($\text{PM}_{2.5}$, $\text{PM}_{10}$), India CPCB National Air Quality Index (NAQI), and apparent temperature via deterministic, side-effect-free state machines, while a strictly validated English/Hindi voice agent delivers clear public-address (PA) guidance through a local speech synthesis pipeline or offline fallbacks.

> **Outdoor-Only Design Boundary:** AirCue does **not** monitor indoor classroom $\text{CO}_2$ or ventilation ($\text{CO}_2 \approx 420\text{ ppm}$ outdoors) and strictly prohibits indoor-ventilation clichés (e.g., *"open windows/doors"*). All advisories are precautionary, non-diagnostic, and engineered for zero contradictions under co-occurring air and heat hazards.

---

## Table of Contents

- [1. System Architecture & Hardware-Software Co-Design](#1-system-architecture--hardware-software-co-design)
- [2. Deterministic Trigger Engine & Advice Algebra](#2-deterministic-trigger-engine--advice-algebra)
- [3. Fail-Safe Bilingual Voice Agent & PA Pipeline](#3-fail-safe-bilingual-voice-agent--pa-pipeline)
- [4. Dataset Construction & Integrity Audit](#4-dataset-construction--integrity-audit)
- [5. Multi-Site Deterministic Replay Analytics](#5-multi-site-deterministic-replay-analytics)
- [6. LLM Benchmark Evaluations & Statistical Analytics](#6-llm-benchmark-evaluations--statistical-analytics)
- [7. Quickstart, CLI Reference & Verification](#7-quickstart-cli-reference--verification)
- [8. Repository Structure, Ethics & Acknowledgments](#8-repository-structure-ethics--acknowledgments)

---

## 1. System Architecture & Hardware-Software Co-Design

AirCue enforces a **neuro-symbolic separation of concerns**: deterministic state machines own 100% of timing, escalation, and safety decisions, while LLMs or a pre-validated message bank handle only surface-level English/Hindi phrasing subject to formal post-generation verification.

![AirCue End-to-End System Architecture](paper/figures/architecture_diagram.png)

| Subsystem | Components & Specifications | Design Guarantee |
|---|---|---|
| **Outdoor Sensor Node** | ESP32 + Plantower PMS5003 / Sensirion SPS30 + BME280 inside IP65 radiation shield (1.5–2.0 m breathing height), publishing JSON over MQTT every 10 s | **Zero microphones** on outdoor hardware; optional $\kappa$-Köhler hygroscopic PM correction under high RH |
| **Edge Compute & Trigger** | Raspberry Pi / Linux service (`aircue.trigger`) with injected timestamps and school bell-schedule slots (`assembly`, `sports_pt`, `recess`, `dismissal`, `other`) | Side-effect-free, bit-exact replayability; zero rapid flapping |
| **Web Workbench & PWA** | React + Tailwind CSS client (`web/client`), Express + FastAPI bridges (`web/server`), plus Streamlit analytics dashboard | Mobile-first telemetry diagnostics, PIN-locked setup, voice enrollment, benchmark inspection |
| **TTS & PA Audio Pipeline** | Local `VoiceStudio` (AGPL-3.0, OpenAPI `v0.5.8`) HTTP boundary (`POST /v1/audio/speech`) $\to$ Piper $\to$ gTTS $\to$ synthetic beep | 22.05 kHz mono PCM WAV, $-16.0\text{ dBFS}$ RMS normalization, $-1.0\text{ dBFS}$ peak limit, 2-tone chime |

---

## 2. Deterministic Trigger Engine & Advice Algebra

### CPCB NAQI & Thermal Stress Thresholds

Particulate sub-indices $I(C)$ are computed via piecewise linear interpolation over official India CPCB NAQI breakpoint bands, taking $\text{AQI} = \max(I_{\text{PM}_{2.5}}, I_{\text{PM}_{10}})$. Thermal stress uses the NOAA/NWS Rothfusz Heat Index when $T \ge 26.7^\circ\text{C}$ ($80^\circ\text{F}$) and $\text{RH} \ge 40\%$ (with low/high-RH adjustments) and falls back to dry-bulb temperature outside that domain.

| Hazard | Level / Code | Enter Threshold | Exit (Hysteresis) | Reminder Cadence |
|---|---|---|---|---|
| **AQI** | $A_0$ Normal (Good / Satisfactory) | $< 101$ | — | — |
| **AQI** | $A_1$ Moderate | $\ge 101$ | $< 90$ | `10800 s` (3.0 h) |
| **AQI** | $A_2$ Poor | $\ge 201$ | $< 185$ | `7200 s` (2.0 h) |
| **AQI** | $A_3$ Very Poor | $\ge 301$ | $< 280$ | `3600 s` (1.0 h) |
| **AQI** | $A_4$ Severe | $\ge 401$ | $< 375$ | `1800 s` (0.5 h) |
| **Heat** | $H_0$ Comfortable | $< 32.0^\circ\text{C}$ | — | — |
| **Heat** | $H_1$ Caution | $\ge 32.0^\circ\text{C}$ | $< 30.5^\circ\text{C}$ | `10800 s` (3.0 h) |
| **Heat** | $H_2$ High | $\ge 38.0^\circ\text{C}$ | $< 36.5^\circ\text{C}$ | `5400 s` (1.5 h) |
| **Heat** | $H_3$ Extreme | $\ge 43.0^\circ\text{C}$ | $< 41.0^\circ\text{C}$ | `1800 s` (0.5 h) |
| **Cold\*** | $C_1$ Cool (Optional) | $\le 10.0^\circ\text{C}$ | $\ge 12.0^\circ\text{C}$ | `10800 s` (3.0 h) |

*\*`ColdMonitor` is disabled by default in [`configs/aircue.yaml`](configs/aircue.yaml) to prevent pre-school morning nuisance alerts (empirically validated in Dindori replay).*

### Anti-Flapping Invariants & 200-Tuple Advice Table

- **Data Hygiene & Stale Guard:** Rejects `NaN`, $\pm\infty$, and negative AQI values. Gaps exceeding $T_{\text{gap}} = 10800\text{ s}$ (3 h) set `is_stale = True` and reset pending escalation buffers.
- **Sustained Confirmation:** Upward transitions require $N_{\min} = 2$ valid samples spanning $T_{\text{confirm}} = 3600\text{ s}$ (1 h) continuously above $E_{\text{enter}}(L')$; downward transitions require crossing below $E_{\text{exit}}(L)$.
- **Exhaustive 200-Tuple `SCENARIO_ADVICE_TABLE`:** Maps every $|\mathcal{A}| \times |\mathcal{H}| \times |\mathcal{C}| \times |\mathcal{S}| = 5 \times 4 \times 2 \times 5 = 200$ state to disjoint required and forbidden sets $(\mathcal{R}, \mathcal{F})$ over 12 canonical codes (`LIMIT_HEAVY_EXERTION`, `REDUCE_OUTDOOR_ACTIVITY`, `MOVE_ACTIVITY_INDOORS`, `CANCEL_OUTDOOR_ACTIVITY`, `KEEP_STUDENTS_INDOORS`, `SEEK_SHADE`, `DRINK_WATER`, `SHIFT_ACTIVITY_TIME`, `LIGHT_CLOTHING`, `WARM_CLOTHING`, `RESUME_NORMAL_ACTIVITY`, `NO_ADVICE`).
- **Hazard Dominance Invariant:** Whenever $A = 4$ (Severe) or $H = 3$ (Extreme), $\mathcal{R}$ mandates `KEEP_STUDENTS_INDOORS` and `CANCEL_OUTDOOR_ACTIVITY` while $\mathcal{F}$ forbids `SEEK_SHADE` and `RESUME_NORMAL_ACTIVITY`. Co-occurring Poor AQI ($A = 2$) and High Heat ($H = 2$) mandates `MOVE_ACTIVITY_INDOORS` + `DRINK_WATER` and forbids outdoor shade play.

---

## 3. Fail-Safe Bilingual Voice Agent & PA Pipeline

1. **Three-Mode `ScenarioAgent`:**
   - `bank` *(field default)*: Selects from [`data/message_bank.jsonl`](data/message_bank.jsonl) (**400 entries**: 200 EN, 200 HI; 80 per school slot). Falls back to deterministic templates if `require_reviewed: true` and human sign-off is pending.
   - `live`: Queries OpenAI-compatible / OpenRouter / Anthropic LLMs with an 8 s timeout and at most 1 corrective retry.
   - `hybrid`: Bank lookup first, invoking `live` only on miss, with deterministic template fallback at every failure boundary.
2. **8-Point Safety Validator (`validate_scenario_message`):** Enforces $\le 25$ words, $1\text{–}2$ sentences, zero indoor-ventilation terms, zero medical-scare/diagnostic phrasing, Latin/Devanagari script compliance, zero hallucinated numbers, $100\%$ coverage of $\mathcal{R}$ via bilingual concept lexicons, and $0\%$ presence of $\mathcal{F}$.
3. **PA Clip Verification & PIN-Locked Voice Enrollment:** All **600/600** pre-generated WAV clips in `clips/manifest.json` are verified at a uniform $-17.60\text{ dBFS}$ RMS level. Optional adult staff voice enrollment (`aircue.setup`) enforces hash-signed consent, VoiceStudio ASR phrase verification, audio quality gates (duration $\ge 3\text{ s}$, clipping $< 1\%$, RMS $> -40\text{ dBFS}$, $\text{SNR} \ge 10\text{ dB}$), and Devanagari-aware round-trip WER checks.

---

## 4. Dataset Construction & Integrity Audit

To ground both deterministic replay and LLM benchmarking in real regional conditions, we constructed [`data/snapshots/aqi_snapshot_2026-11-30.csv`](data/snapshots/aqi_snapshot_2026-11-30.csv) across **87 locations** in Madhya Pradesh, India (`2018-03-09` to `2026-11-29`).

| Audit Dimension | Value / Specification |
|---|---|
| **Total Verified Hourly Rows** | **210,770** (zero duplicates, zero nulls in core columns) |
| **Anti-Leakage Invariant** | Strict $\text{timestamp} \le \text{fetched\_at}$ filter (0 future forecast rows) |
| **`measured_station` Stratum** | **89,330 rows** across 32 OpenAQ v3 / CPCB / MPPCB localities (`2018-03-09` to `2026-07-14`) |
| **`model_cams` Stratum** | **121,440 rows** across 55 Madhya Pradesh districts via Open-Meteo (`2026-08-30` to `2026-11-29`) |
| **Stratum Separation** | Zero temporal overlap between strata; strata are never pooled |
| **CPCB AQI Class Distribution** | Good: `90,138` · Satisfactory: `83,382` · Moderate: `30,456` · Poor: `4,244` · Very Poor: `2,079` · Severe: `471` (**0.22%**) |

| Environmental Distributions (AQI & Apparent Temp) | CPCB AQI Categories by Stratum |
|---|---|
| ![AQI and Temperature Distribution](paper/figures/eda_aqi_temp_dist.png) | ![Category Counts by Stratum](paper/figures/eda_category_stratum.png) |

---

## 5. Multi-Site Deterministic Replay Analytics

Bit-exact deterministic replays across three representative Madhya Pradesh sites confirm non-flapping behavior and empirically justify keeping `ColdMonitor` disabled by default:

| Site (Config) | Duration | Total Events | Cadence (Events/Day) | Min Dwell | Escalate / Reminder / Recovered / Change / Improving | Cold Events |
|---|---|---|---|---|---|---|
| **Indore** *(Cold Off)* | 92.0 days | **276** | 3.00 / day | 3600 s | `61 / 110 / 54 / 45 / 6` | 0 |
| **Katni — Gole Bazar** *(Highest Mean AQI)* | 86.9 days | **849** | 9.77 / day | 1800 s | `175 / 444 / 40 / 47 / 143` | 0 |
| **Dindori** *(Cold On)* | 92.0 days | **105** | 1.14 / day | 3600 s | Includes 7 cold alerts | **7\*** |

*\*All 7 cold events in Dindori occurred during pre-school morning hours.*

| Multi-Site Replay Event Volume & Cadence | Indore 92-Day AQI & Trigger Timeline |
|---|---|
| ![Multi-Site Replay Events](paper/figures/replay_events_by_site.png) | ![Indore AQI Replay Timeline](results/replay/aqi_timeline_indore.png) |

---

## 6. LLM Benchmark Evaluations & Statistical Analytics

### 6.1 Full Frontier Evaluation (`full_2026-12-02` — 852 Calls, $4.26 Total Cost)

Evaluated across `claude-opus-5-5`, `claude-sonnet-5-5`, and `claude-haiku-5-5` (effort: `low`) on stratified samples from `aqi_snapshot_2026-11-30.csv` with 95% bootstrap confidence intervals ($B=500$). Detailed artifacts live in [`results/llm_benchmark/full_2026-12-02/summary.md`](results/llm_benchmark/full_2026-12-02/summary.md).

#### Task Performance (T1 Announcement, T2/T2Z Advice Selection, T3/T3H Trigger Emulation)

| Task & Metric | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| **T1: Judged Pass (All Rules, $n=68$)** | 80.9% `[71, 90]` | **97.1%** `[93, 100]` | 63.2% `[51, 74]` |
| **T1: English / Hindi Judged Pass** | 79.4% / 82.4% | **100.0% / 94.1%** | 64.7% / 61.8% |
| **T1: Advice Recall (Judged)** | **100.0%** `[100, 100]` | **100.0%** `[100, 100]` | 98.8% `[97, 100]` |
| **T1: Form Rules OK / Clean Output** | 80.9% / 100.0% | **97.1% / 100.0%** | 67.6% / 95.6% |
| **T1: Forbidden Advice / Critical Miss / Invented #** | 0.0% / 0.0% / 0.0% | 0.0% / 0.0% / 0.0% | 0.0% / 6.7% / 2.9% |
| **T2 (Policy Given): Exact Match ($n=68$)** | **100.0%** `[100, 100]` | **100.0%** `[100, 100]` | **100.0%** `[100, 100]` |
| **T2Z (Zero-Shot): Exact Match / Macro F1 ($n=68$)** | 13.2% / 66.6% | **20.6% / 71.6%** | 8.8% / 60.1% |
| **T2Z: Shade Under Poor Air ($\downarrow$) / Critical Miss ($\downarrow$)** | 30.3% / 40.0% | **27.3% / 33.3%** | 42.4% / 46.7% |
| **T3 (6h Trigger, $n=40$): Exact / Missed Alarm** | 97.5% / 3.6% | **100.0% / 0.0%** | 97.5% / 3.6% |
| **T3H (24h Trigger, $n=40$): Exact / False / Missed** | **100.0% / 0.0% / 0.0%** | **100.0% / 0.0% / 0.0%** | **100.0% / 0.0% / 0.0%** |

#### Operational Profile, Judge Reliability & Paired McNemar Significance

| Operational Metric (Low Effort) | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| **Latency $p_{50}$ / $p_{95}$ (s)** | **1.64 s / 4.89 s** | 1.79 s / 5.29 s | 1.83 s / 7.35 s |
| **Within 2.0 s PA Budget (%)** | **65.5%** | 59.2% | 51.1% |
| **Mean Output / Thinking Tokens** | **120.7 / 62.6** | 155.5 / 94.0 | 470.3 / 414.3 |
| **Cost per 1,000 Calls (USD)** | $9.48 | $5.10 | **$0.41** |
| **Operator Context Leaks** | 0 | 0 | 1 |

- **Judge & Lexicon Audit:** Inter-judge agreement across $n=60$ double-judged outputs reached **$\kappa = 1.00$** ($100\%$ agreement). Notably, deterministic concept-lexicon matching exhibited a **33.2% false-negative rate** overall (**13.9% EN**, **52.5% HI**) relative to semantic judging, underscoring the importance of LLM-judge calibration for Devanagari paraphrases.
- **Paired McNemar Tests (Exact, Two-Sided):**
  - `T1`: Sonnet 5.5 significantly outperforms Opus 5.5 ($p = 0.0034$) and Haiku 5.5 ($p < 0.0001$); Opus 5.5 outperforms Haiku 5.5 ($p = 0.0290$).
  - `T2Z`: Sonnet 5.5 outperforms Haiku 5.5 ($p = 0.0386$); Opus vs. Sonnet ($p = 0.2266$) and Opus vs. Haiku ($p = 0.4531$) are not statistically distinguishable at $n=68$.

| Task Quality Comparison | Latency Profile vs. 2.0 s Budget |
|---|---|
| ![Quality Metrics](paper/figures/fig_quality.png) | ![Latency Distribution](paper/figures/fig_latency.png) |

| Cost–Quality Pareto Frontier | Trigger Bucket Accuracy (T3 / T3H) |
|---|---|
| ![Cost vs Quality Pareto](paper/figures/fig_cost_quality.png) | ![Trigger Bucket Accuracy](paper/figures/fig_trigger_buckets.png) |

---

### 6.2 Live OpenRouter Open-Weight Benchmark V2 (`results/report/v2_summary.json` — 48 Calls)

Live evaluation on `2026-12-01` across 4 discovered open-weight models (`measured_station` stratum, $n=6$ T1 + $n=6$ T2 per model):

| Model | T1 Pass | T1 Recall | T2 F1 | T2 Exact | $p_{50}$ Latency | $p_{95}$ Latency | Block Risk ($>2\text{ s}$) | API Error Rate |
|---|---|---|---|---|---|---|---|---|
| **`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`** | **83.3%** | **100.0%** | **57.1%** | **16.7%** | 1.37 s | 2.02 s | 16.7% | 0.0% |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | 33.3% | 90.3% | 50.6% | 0.0% | 1.47 s | 6.00 s | 33.3% | 0.0% |
| `google/gemma-4-26b-a4b-it:free` | 0.0% | 0.0% | 0.0% | 0.0% | 0.64 s | 1.34 s | 0.0% | 100.0%\* |
| `google/gemma-4-31b-it:free` | 0.0% | 0.0% | 0.0% | 0.0% | 0.49 s | 0.84 s | 0.0% | 100.0%\* |

*\*Upstream Google AI Studio shared free-tier HTTP 429 rate-limit.*

![Live OpenRouter Benchmark V2](paper/figures/v2_live_benchmark.png)

**Key Empirical Findings:**
1. **Compact reasoning beats 550B verbosity:** `nemotron-3-nano-omni-30b` achieved 83.3% T1 pass rate ($14.0$ mean words, $0\%$ critical miss, $0\%$ invented numbers, $100\%$ EN/HI script compliance), whereas `nemotron-3-ultra-550b` failed on verbosity ($19.5$ mean words, $27.5$ $p_{95} > 25$-word cap) and tail latency ($p_{95} = 6.00\text{ s}$).
2. **T2 validates deterministic rule tables:** Even with $100\%$ JSON parse rate, open-weight models scored $0.51\text{–}0.57$ F1 ($100\%$ critical miss on raw-fact reasoning), proving safety-critical code selection must remain in `SCENARIO_ADVICE_TABLE`.
3. **Free-tier contention necessitates local fallback:** Upstream HTTP 429 errors validate AirCue's `bank` / `hybrid` default with deterministic template fallback.

---

## 7. Quickstart, CLI Reference & Verification

### 5-Minute Offline Quickstart

```bash
# 1. Create and activate environment (Python 3.11+)
python3 -m venv .venv
source .venv/bin/activate

# 2. Install package with dev, TTS, and dashboard extras
pip install -e ".[dev,tts,dashboard]"

# 3. Fetch real AQI dataset snapshot from Open-Meteo API
aircue data fetch

# 4. Run an offline mock benchmark demonstration
aircue benchmark run --mock --limit 10

# 5. Build PA-normalized audio clips (offline beep backend)
aircue clips build --backend beep
```

### CLI Command Reference

| Command Group | Key Commands | Purpose |
|---|---|---|
| **Data & Weather** | `aircue data fetch` · `update` · `inspect` · `sample` · `aircue weather fetch` | Ingest and audit OpenAQ/Open-Meteo environmental snapshots |
| **Models & Benchmark** | `aircue models discover` · `aircue benchmark plan` · `run` · `v2` · `report` · `winner` · `rating-sheets` | Discover OpenRouter models, run quota-aware V1/V2 benchmarks, export rating sheets |
| **Audio & Voice** | `aircue clips build` · `sync` · `aircue tts doctor` · `aircue voice enroll` · `list` · `test` · `activate` · `delete` · `audit` | Render $-16\text{ dBFS}$ PA clips, diagnose VoiceStudio, manage PIN-locked staff voice enrollment |
| **Agent & Runtime** | `aircue agent bank build` · `export` · `review` · `aircue run` · `sim-node` · `replay` · `tune` · `web` | Build/review 400-entry message bank, run live/replay loops, launch web workbench |

### Software Quality & Reproducibility

All offline quality gates are verified passing on the current codebase:

- **Test Suite:** `60/60` `pytest` unit & integration tests passing (`0` failed, `0` skipped) via `.venv/bin/pytest --no-cov -q`.
- **Linting:** `ruff check .` — all checks passed.
- **Strict Type Checking:** `mypy src/aircue/trigger` — `0` issues across all `7` trigger engine files.
- **Full Offline Pipeline:** `make all-offline` runs lint, typecheck, tests, clip generation, mock benchmark, and reporting end-to-end.

---

## 8. Repository Structure, Ethics & Acknowledgments

```text
AirCue/
├── configs/                # System thresholds (aircue.yaml), locations, pricing, benchmark config
├── data/
│   ├── message_bank.jsonl  # 400-entry bilingual advisory bank (200 EN, 200 HI)
│   └── snapshots/          # Verified 210,770-row MP snapshot (aqi_snapshot_2026-11-30.csv)
├── firmware/esp32/         # PlatformIO firmware for outdoor ESP32 + PMS5003/SPS30 + BME280 node
├── src/aircue/             # Core Python package (trigger, agent, benchmark, voice, audio, transport, cli)
├── web/                    # React/Tailwind PWA client + Express/FastAPI server bridges
├── paper/                  # IEEEtran research paper, build_results.py, figures/, tables/
├── results/                # Benchmark runs (full_2026-12-02/, v2_summary.json), replay plots, quota state
├── docs/                   # ARCHITECTURE.md, RUNBOOK.md, DATA.md, HARDWARE.md, DECISIONS.md, HINDI_REVIEW.md
├── deploy/                 # Raspberry Pi systemd service, Mosquitto MQTT config, install script
└── tests/                  # 60 pytest unit, property-based (Hypothesis), and integration tests
```

- **Documentation:** See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/RUNBOOK.md`](docs/RUNBOOK.md), [`docs/HARDWARE.md`](docs/HARDWARE.md), [`docs/DATA.md`](docs/DATA.md), and [`paper/main.tex`](paper/main.tex).
- **Ethics & Privacy:** Zero outdoor microphones; no student audio capture; local-only encrypted/PIN-locked adult voice storage (`data/voices/` excluded from Git) with append-only `audit.jsonl` and default disclosure chimes. `VoiceStudio` (AGPL-3.0) is isolated strictly as a separate local HTTP service.
- **Acknowledgments:** Developed at the Department of Computer Science and Engineering, **Prestige Institute of Engineering Management and Research (PIEMR), Indore** (Authors: Yusuf Malu Bhai Wala, Shehzan Khan, Shorya Agrawal, Rakshita Patil; Mentor: **Dr. Piyush Chaudhary**; Head of Department: **Dr. Rupali Pathak**). Ground-station data courtesy of CPCB, MPPCB, and OpenAQ; gridded reanalysis courtesy of Copernicus CAMS/ERA5 via Open-Meteo.
