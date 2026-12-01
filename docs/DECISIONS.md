# AirCue Architectural Decision Records (ADRs)

## ADR-001: Outdoor Air Quality Domain Stance (CO2 vs Particulate AQI)
- **Status:** Accepted
- **Context:** The reference guide `Classroom_Voice_Feedback_System_Speaks_When_CO2_Rises.pdf` was developed for indoor classroom ventilation where CO2 accumulation (800–2000 ppm) indicates insufficient fresh air exchange, prompting advice such as "open the window/door". In outdoor school settings (assembly areas, sports fields, playgrounds, entrance/dismissal areas), ambient CO2 remains baseline (~420 ppm) and conveys zero actionable safety information. Outdoor environmental hazards in Indian cities predominantly comprise particulate matter (PM2.5, PM10).
- **Decision:** AirCue uses ambient PM2.5 and PM10 as the primary sensor inputs, evaluated against the India Central Pollution Control Board (CPCB) National Air Quality Index (NAQI). Indoor ventilation advice (opening doors/windows, stuffiness) is strictly forbidden. Spoken guidance targets outdoor activity regulation (limiting vigorous exercise, shifting activities indoors, cancelling outdoor sports).
- **Consequences:** The trigger state machine, message templates, hardware enclosures, and audio acoustic parameters are entirely re-architected for outdoor environmental deployment.

## ADR-002: Verification and Citation Integrity Policy
- **Status:** Accepted
- **Context:** Academic rigor prohibits fabricated or unverified citations in scientific publications.
- **Decision:** Every academic citation in `paper/refs.bib` must trace directly to official standards (e.g. CPCB NAQI guidelines, WHO Air Quality Guidelines) or peer-reviewed literature. Any entry not verified offline against primary databases is flagged with `% VERIFY: <reason>` in `paper/refs.bib` and catalogued in this document.
- **Pending Citations To Verify:**
  1. `CPCB2014NAQI`: Central Pollution Control Board, "National Air Quality Index", Ministry of Environment, Forest and Climate Change, 2014. [Verify exact publication title and report number]
  2. `WHO2021AQG`: World Health Organization, "WHO global air quality guidelines: particulate matter (PM2.5 and PM10), ozone, nitrogen dioxide, sulfur dioxide and carbon monoxide", 2021.
  3. `Kumar2021LowCostSensors`: Low-cost sensor evaluation and calibration in Indian urban ambient environments. [Verify exact authors, journal, DOI]

## ADR-003: Model Selection & Discovery Filter Rules
- **Status:** Accepted
- **Context:** Free-tier model availability on OpenRouter shifts rapidly. Sorting by context length biases selection towards 1M-context experimental/preview models, while pulling in sub-7B models (such as 1.7B parameter models) leads to high failure rates on Hindi and structured JSON tasks, skewing system evaluation.
- **Decision:** Model discovery applies deterministic filtering:
  1. Parameter size check: reject models smaller than 7B parameters.
  2. Slug filter: drop identifiers containing `-preview`, `preview`, `-music`, `-audio`, `-vl`, `-code`, `-exp`, or `promo`.
  3. Family priority: Check preferred families `[deepseek, moonshotai]`. If free models exist, include them. If none exist, log notice and prioritize established open-weight families (Google Gemma, NVIDIA Nemotron).
  4. Quota and cost control: `allow_paid_preferred` toggle (default `false`). When enabled with an OpenRouter top-up, resolves the cheapest paid DeepSeek and Moonshot/Kimi models.
  5. Deterministic sorting: sort valid candidates by family priority, then alphabetically by model ID.

## ADR-004: India CPCB National AQI Breakpoint Tables
- **Status:** Accepted
- **Context:** CPCB calculates sub-indices for PM2.5 and PM10 using linear interpolation across designated breakpoint ranges.
- **Breakpoints (µg/m³):**
  - **PM2.5 (24-hr average standard, applied hourly for real-time alerts):**
    - Good (0–50): 0–30
    - Satisfactory (51–100): 31–60
    - Moderate (101–200): 61–90
    - Poor (201–300): 91–120
    - Very Poor (301–400): 121–250
    - Severe (401–500): >250
  - **PM10:**
    - Good (0–50): 0–50
    - Satisfactory (51–100): 51–100
    - Moderate (101–200): 101–250
    - Poor (201–300): 251–350
    - Very Poor (301–400): 351–430
    - Severe (401–500): >430
- **Alert Cadence vs 24-hr Window:** Official CPCB AQI is reported over a 24-hour rolling window. AirCue uses 1-hour average / hourly values for immediate actionable alert dispatch, while documenting the distinction clearly.

## ADR-005: Empirical Optical PM Humidity Correction
- **Status:** Accepted
- **Context:** Light-scattering optical particle counters (e.g. PMS5003, SPS30) overestimate particulate mass when relative humidity exceeds 70% due to hygroscopic water absorption on aerosol surfaces.
- **Decision:** Provide an optional empirical correction factor based on $\kappa$-Köhler hygroscopic growth: $PM_{corr} = PM / (1 + a \cdot (RH / (100 - RH))^b)$ with configurable parameters (default disabled, recommend co-location calibration).

## ADR-006: Dataset Forecast-Row Integrity Bug and Timestamp Guard
- **Status:** Accepted
- **Context:** Audit of `data/snapshots/aqi_snapshot_2026-11-20.csv` (217,370 total rows: 128,040 `model_cams` via `open_meteo` across 55 locations, 89,330 `measured_station` via `openaq_cpcb` across 32 locations) revealed 5,885 future forecast rows in `open_meteo` (`max_timestamp = 2026-11-24T23:00:00+05:30` vs. `max_fetched_at = 2026-11-20T12:19:30+05:30`). The 128,040 count equals `55 * 97 * 24` (92 past days + Open-Meteo's default 5 forecast days). Although `open_meteo.py` contained a comment to filter future timestamps, the check was never implemented and `forecast_days=0` was omitted from the request parameters.
- **Decision:**
  1. Pass `forecast_days=0` to Open-Meteo Air Quality and Forecast endpoints.
  2. Filter out any row with `timestamp > fetched_at` in `open_meteo.py` (and `open_meteo_weather.py`) at ingestion time.
  3. Enforce `filter_future_rows()` in `store.py` (`save_snapshot`) so future rows can never be persisted even if a provider returns them.
  4. Supersede `aqi_snapshot_2026-11-20` with a new dated snapshot (`aqi_snapshot_2026-11-30`) and record the supersession reason in `aqi_snapshot_2026-11-20.json`.
- **Consequences:** All downstream EDA, replay, benchmark strata, and paper macros reflect strictly historical/observed timestamps (`timestamp <= fetched_at`).

## ADR-007: Open-Meteo Weather Endpoints and Reanalysis Provenance
- **Status:** Accepted
- **Context:** AirCue requires ambient temperature and relative humidity alongside AQI to compute outdoor heat/cold stress advisories. Open-Meteo's historical archive endpoint lags by ~2–5 days, whereas the forecast endpoint provides recent past days (`past_days`) without archive lag.
- **Decision:**
  1. Verify and use two keyless Open-Meteo endpoints:
     - Historical Archive: `https://archive-api.open-meteo.com/v1/archive` (`hourly=temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m`).
     - Recent Past Days: `https://api.open-meteo.com/v1/forecast` with `past_days=10` and `forecast_days=0` (`hourly=temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m`).
  2. Stitch both per location and hour: prefer `open_meteo_archive` when available and non-null, and fill recent lagging days from `open_meteo_forecast`. Drop any row with `timestamp > fetched_at`.
  3. Record `weather_source` (`open_meteo_archive`, `open_meteo_forecast`, or `bme280` on the live node) in the dataset and explicitly document in `docs/DATA.md` and the paper that snapshot weather is gridded reanalysis/model data, not a school-ground thermometer.
- **Consequences:** Every AQI row (both `model_cams` and `measured_station` within the archive/forecast span) can be joined on `(lat, lon, hour)` with consistent weather columns.

## ADR-008: Heat and Cold Stress Thresholds and Metric Selection
- **Status:** Accepted (thresholds are **defaults to confirm with school and health guidance**)
- **Context:** Outdoor school safety in Madhya Pradesh requires actionable heat and cold thresholds grounded in physiological heat-stress scales (NOAA/NWS Heat Index, Steadman apparent temperature) and India Meteorological Department (IMD) / NDMA guidance for the plains.
- **Decision:**
  1. **Heat Metric (`heat_metric_c`) and Measure Distinction**: Configurable via `trigger.heat.metric`:
     - `apparent_temperature` (default): uses Open-Meteo's Steadman apparent temperature (or computed Steadman/Rothfusz on live BME280).
     - `heat_index`: computes the NOAA/NWS Rothfusz regression strictly within its documented validity range ($T \ge 26.7^\circ\text{C}$ [$80^\circ\text{F}$] and $\text{RH} \ge 40\%$, with NOAA low/high-RH adjustments); outside this range, falls back to ambient air temperature $T$ (`temperature_c`).
     - **Important measure distinction:** Because `apparent_temperature` incorporates wind (and solar/radiation effects in Open-Meteo's formulation) alongside temperature and humidity, evaluating H1–H3 against `apparent_temperature` applies those thresholds to a **different physical measure** than both the shade-only NOAA/NWS Heat Index (temperature + humidity only) and IMD's heat-wave criteria (2 m **ambient dry-bulb air temperature**: 40 °C plains floor, 45 °C Heat Wave, 47 °C Severe Heat Wave). Under dry or windy conditions, apparent temperature can diverge from both dry-bulb air temperature and Rothfusz Heat Index. Sites requiring strict alignment with NOAA/NWS Heat Index categories can set `trigger.heat.metric: "heat_index"`.
  2. **Heat Levels (`H0`–`H3`, defaults informed by NWS and IMD/NDMA guidance; to confirm with school and health authorities)**:
     - `H0` Comfortable: `< 32.0°C`
     - `H1` Caution: enter `>= 32.0°C`, exit `< 30.5°C`, reminder `10800s` — informed by the onset of NOAA/NWS **Extreme Caution** (90–103 °F, ~32–39 °C; following NOAA Caution at 80–90 °F / ~27–32 °C).
     - `H2` High: enter `>= 38.0°C`, exit `< 36.5°C`, reminder `5400s` — informed by the NOAA/NWS **Danger** threshold (103–124 °F, ~39–51 °C) and a 2 °C school safety margin below IMD's 40 °C plains heat-wave air-temperature floor.
     - `H3` Extreme: enter `>= 43.0°C`, exit `< 41.0°C`, reminder `1800s` — sits well inside the NOAA/NWS **Danger** band (39–51 °C) and intentionally short of NOAA **Extreme Danger** ($\ge 125^\circ\text{F}$ / $\ge 52^\circ\text{C}$). Waiting for 52 °C is inappropriate for children in outdoor school settings; 43 °C provides a conservative school-closure/indoor-only trigger while also sitting below IMD's absolute plains Heat Wave (45 °C) and Severe Heat Wave (47 °C) air-temperature thresholds.
  3. **Cold Levels (`C0`–`C1`, defaults to confirm with school and health guidance)**:
     - Evaluated directly on ambient air temperature (`temperature_c`), matching the physical measure used by IMD.
     - `C0` Normal: `> 10.0°C`
     - `C1` Cool: enter `<= 10.0°C`, exit `> 12.0°C`, reminder `10800s` — informed by IMD's **10 °C minimum air-temperature necessary condition** for declaring a cold wave in the plains (IMD evaluates a plains cold wave only when minimum air temperature reaches $\le 10^\circ\text{C}$, paired with a $-4.5^\circ\text{C}$ to $-6.4^\circ\text{C}$ departure from normal, or an absolute minimum $\le 4.0^\circ\text{C}$ / severe $\le 2.0^\circ\text{C}$). IMD's 10 °C figure is a meteorological necessary condition for a cold wave, not an advisory threshold; AirCue's use of 10 °C is a conservative school precaution. Disabled by default (`trigger.cold.enabled: false`) unless dataset/site shows need.
- **Consequences:** Heat and cold monitors share `AQIMonitor`'s exact deterministic state-machine guarantees (sustained confirmation, hysteresis, stale suppression, injected time), and the ADR explicitly documents the physical-measure boundary between `apparent_temperature`, `heat_index`, and IMD air-temperature standards.

## ADR-009: Composite Scenario Advice Table and Precedence Rules
- **Status:** Accepted
- **Context:** Combining AQI, heat, and cold alerts can produce conflicting guidance (e.g., high heat alone recommends seeking outdoor shade, whereas poor AQI combined with high heat must not keep students outdoors in shade).
- **Decision:** Define a complete, exhaustive rule table (`SCENARIO_ADVICE_TABLE`) over all 200 `(aqi_level, heat_level, cold_level, slot)` combinations using 12 precautionary, non-diagnostic `AdviceCode`s. Precedence strictly enforces that the more severe hazard dominates:
  1. Severe AQI (4) or Extreme Heat (3) -> `KEEP_STUDENTS_INDOORS` + `CANCEL_OUTDOOR_ACTIVITY` (+ `DRINK_WATER` if heat >= 1); `SEEK_SHADE` is forbidden.
  2. Very Poor AQI (3) -> `MOVE_ACTIVITY_INDOORS` (+ `CANCEL_OUTDOOR_ACTIVITY` for sports/recess, + `DRINK_WATER` if heat >= 1); `SEEK_SHADE` is forbidden.
  3. Poor AQI (2) -> `MOVE_ACTIVITY_INDOORS` + `REDUCE_OUTDOOR_ACTIVITY` (+ `DRINK_WATER` if heat >= 1); `SEEK_SHADE` is forbidden (never shade-based outdoor play).
  4. High Heat (2) with AQI <= 1 -> `SEEK_SHADE`, `DRINK_WATER`, `LIMIT_HEAVY_EXERTION`, `SHIFT_ACTIVITY_TIME`.
  5. Caution Heat (1) with AQI <= 1 -> `DRINK_WATER`, `SEEK_SHADE`, `LIGHT_CLOTHING` (+ `LIMIT_HEAVY_EXERTION` for sports/recess or AQI=1).
- **Consequences:** Required and forbidden sets are guaranteed disjoint across all 200 combinations; the LLM only phrases the wording and is never the safety decision-maker.

## ADR-010: VoiceStudio Detection, HTTP API Contract, and AGPL Boundary
- **Status:** Accepted
- **Context:** Two unrelated open-source projects share the name "VoiceStudio". Local inspection of `/home/yusuf/.local/bin/VoiceStudio` and `/home/yusuf/.config/VoiceStudio/` confirms the installed software is **VoiceStudio v0.5.8** (`debpalash/VoiceStudio`, `omnivoice` backend), licensed under **GNU AGPL-3.0**. Its runtime config (`~/.config/VoiceStudio/backend.json`) binds to `http://127.0.0.1:3900` and exposes an OpenAI-compatible speech endpoint (`POST /v1/audio/speech`), model listing (`GET /v1/models`), voice listing (`GET /v1/audio/voices`), and discovery contract (`GET /.well-known/voicestudio-speech`, protocol `voicestudio.speech.v1`) with no loopback auth required.
- **Decision:**
  1. Integrate VoiceStudio strictly as a separate local HTTP service via `aircue.audio.voicestudio.VoiceStudioClient` (`POST /v1/audio/speech` with `response_format="wav"`). Never copy or vendor any AGPL code into AirCue.
  2. Use only built-in or newly designed voices; never clone a real person's voice without written consent.
  3. On the edge Raspberry Pi, pre-render clips ahead of time on the laptop/hub via `aircue clips build --tts voicestudio` and fall back to Piper/gTTS/beep offline.
- **Consequences:** AirCue remains cleanly decoupled from VoiceStudio's AGPL-3.0 codebase, and CI tests `VoiceStudioClient` offline against `respx` HTTP mocks.

## ADR-011: Outdoor PA Audio Post-Processing and Loudness Target
- **Status:** Accepted
- **Context:** Outdoor school PA horns (30W–50W) require consistent, distortion-free speech levels across English and Hindi announcements from heterogeneous TTS engines.
- **Decision:** Every rendered clip passes through `postprocess_wav_for_pa`: mono downmix at `22050 Hz` (16-bit PCM), silence trimming (`-45 dBFS` threshold), RMS loudness normalization to `-16.0 dBFS` (PA-aligned target), hard peak limiting at `-1.0 dBFS`, a two-tone attention chime (`660 Hz -> 880 Hz`), and a `0.25 s` silence tail. Acoustic metrics and `text_hash` are recorded in `clips/manifest.json`.
- **Consequences:** All outdoor PA clips share uniform acoustic headroom and clear attention framing without external binary dependencies.

## ADR-012: Voice Agent Operating Modes (Bank, Live, Hybrid)
- **Status:** Accepted
- **Context:** Live LLM calls are too slow/unreliable for an edge Raspberry Pi PA speaker, while offline pre-generation enables human teacher review.
- **Decision:** Support three modes via `agent.mode`: `bank` (field default; looks up human-reviewed `data/message_bank.jsonl` entries when `require_reviewed: true`, falling back to deterministic templates with zero network calls), `live` (calls configured LLM with 8 s timeout, 1 retry on rule violation, and template fallback), and `hybrid` (reviewed bank first, then live LLM, then template).
- **Consequences:** Field deployments are 100% offline-safe and human-reviewed, while laptop demos can showcase live validated generation.


## ADR-013: VoiceStudio v0.5.8 Profile, Consent, Transcription, and Deletion Contract
- **Status:** Accepted
- **Context:** Inspected the installed VoiceStudio v0.5.8 runtime (`docs/reference/voicestudio_openapi.json`, 320 paths). VoiceStudio exposes OpenAI-compatible speech (`POST /v1/audio/speech`) and transcription (`POST /v1/audio/transcriptions`), plus native profile lifecycle routes (`GET /health`, `GET /v1/audio/voices`, `GET /profiles`, `POST /profiles`, `GET /profiles/{id}`, `PUT /profiles/{id}/audio`, `POST /profiles/{id}/consent`, `POST /profiles/{id}/attestation`, `DELETE /profiles/{id}`). Optional API auth uses `Authorization: Bearer <VOICESTUDIO_TOKEN>` from `.env` (never logged or committed).
- **Decision:** Wire `VoiceStudioClient` to these exact verified routes, always uploading spoken consent audio (`POST /profiles/{id}/consent`) and recording `own_voice` attestation (`POST /profiles/{id}/attestation`) alongside AirCue's local SHA-256 consent record.
- **Consequences:** All voice cloning, consent verification, and deletion are verified against the saved OpenAPI schema and tested offline with `respx`.

## ADR-014: First-Run Setup Wizard, Salted Admin PIN, and Local HTTPS for `getUserMedia`
- **Status:** Accepted
- **Context:** Browser `navigator.mediaDevices.getUserMedia` requires a secure context (`https://` or `localhost`); plain `http://aircue.local` on a phone blocks microphone capture. Additionally, once initial setup is complete, voice enrollment, activation, and deletion must be protected against unauthorized changes.
- **Decision:**
  1. Persist wizard state in `data/setup/state.json` (`device`, `site`, `pin`, `voice_choice`, `voice_enroll`, `voice_test`, `done`). Setup endpoints are open only while `wizard_open` is true; afterward, all voice-management endpoints require `X-AirCue-Pin` verified via PBKDF2-HMAC-SHA256 with lockout after 5 failed attempts (300 s).
  2. Serve the FastAPI PWA over local HTTPS using `mkcert` (`aircue web --ssl-certfile ... --ssl-keyfile ...`) or Caddy's internal CA, and retain a WAV/MP3/M4A file-upload fallback.
- **Consequences:** Phones on campus LAN can record live in a secure context, and post-setup voice controls are PIN-gated.

## ADR-015: Personalized Voice Enrollment, Quality Gates, and Audit Log
- **Status:** Accepted
- **Context:** Poor reference recordings or unauthorized third-party/minor voices would compromise PA clarity and ethics.
- **Decision:** Require explicit consent, adult own-voice confirmation, typed speaker name, and spoken consent-phrase transcription match (`verify_consent_phrase` >= 0.65) before creating a VoiceStudio profile. Enforce per-clip quality gates (duration >= 3 s, sample rate >= 16 kHz, clipping <= 1%, SNR >= 10 dB, silence <= 65%, RMS >= -40 dBFS, single-speaker check), score EN/HI round-trip intelligibility (Devanagari-aware WER), support per-language fallback, and log all enrollment/activation/deletion events to `data/voices/audit.jsonl`.
- **Consequences:** Bad clips are rejected with actionable fixes, reference audio stays local-only (`data/voices/` gitignored), and safety logic (`aircue.trigger`) remains completely unchanged.
