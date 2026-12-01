# AirCue System Runbook

This runbook documents the exact, reproducible commands to install, test, benchmark, and deploy AirCue.

---

## 1. Environment Installation

```bash
# Clone and enter repo
cd AirCue

# Create and activate Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install package with all developer, TTS, and dashboard extras
pip install --upgrade pip
pip install -e ".[dev,tts,dashboard]"
```

---

## 2. Air Quality Dataset Workflow

### A. Fetch 92-Day Real Multi-City Data (Keyless Open-Meteo)
```bash
aircue data fetch
```
*Expected Output*: Fetches 92 days of hourly particulate data across 6 cities (Indore, Bhopal, Delhi, Mumbai, Kolkata, Bengaluru) and commits `data/snapshots/aqi_snapshot_<date>.csv` with a cryptographic SHA-256 JSON manifest.

### B. Inspect Dataset EDA Statistics
```bash
aircue data inspect
```
*Expected Output*: Prints tabular rows, PM2.5 mean/std, CPCB AQI distribution, and missing value rates.

### C. Daily Incremental Sync & Cron Setup
```bash
# Incremental update command (appends recent data & dedupes on location+timestamp+provider)
aircue data update

# To automate daily sync at 01:00 AM IST, install cron job:
crontab deploy/cron.example
```

### D. Attach Weather (Temperature & Humidity)
```bash
aircue weather fetch
```
*Expected Output*: Stitches Open-Meteo Archive + recent Forecast (`forecast_days=0`) per location/hour and writes `temperature_c`, `humidity_pct`, `apparent_temp_c`, `heat_metric_c`, `heat_level`, `cold_level`, `weather_source`.

---

## 3. Trigger State Machine Replay & Tuning

```bash
# Run deterministic state machine replay over dataset snapshot
aircue replay --location Indore

# Parameter grid sweep (confirmation delay vs announcements per day)
aircue tune --location Indore
```
*Generated Artifact*: AQI timeline plot saved to `results/replay/aqi_timeline_indore.png`.

---

## 4. Audio Clip Pregeneration

```bash
# Pregenerate all 200 template clips in English and Hindi (offline beep synthesizer for testing)
aircue clips build --backend beep

# Pregenerate with gTTS (internet required) or piper-tts
aircue clips build --backend gtts --force

# Check local VoiceStudio server & test en/hi renders
aircue tts doctor

# Build & review the scenario message bank, then render clips with VoiceStudio
aircue agent bank build
aircue agent bank export
# (after human review of results/bank_review/bank_review_*.csv)
# aircue agent bank review results/bank_review/bank_review_en.csv
aircue clips build --tts voicestudio --force
```
*Generated Artifact*: Pre-rendered WAV files and `clips/manifest.json`.

---

## 5. LLM Benchmarking Pipeline

### A. Discover Free Models & Snapshot
```bash
aircue models discover
```
*Note*: Automatically applies ADR-003 filters (drops sub-7B parameter models, preview/promo/multimodal slugs) and prioritizes Google Gemma and NVIDIA Nemotron. Saves `results/models/discovered_<date>.json`.

### B. Plan Benchmark Run & Days Calculation
```bash
aircue benchmark plan
```
*Expected Output*: Prints total calls (e.g. 1,040 calls), calls per model, and projected run duration under daily budget (e.g. 6 days under 180 req/day free budget).

### C. Run Benchmark (Offline Mock Mode)
```bash
aircue benchmark run --mock --limit 10
aircue benchmark v2 --mock --limit 10
```

### D. Run Benchmark V2 (Live with OpenRouter Key)
1. Add key to `.env`:
   ```bash
   echo "OPENROUTER_API_KEY=your_key_here" >> .env
   ```
2. Run Benchmark V2 (resumes cleanly under daily free-tier quota):
   ```bash
   aircue benchmark v2
   ```
3. Select winner and generate blinded human-evaluation rating sheets:
   ```bash
   aircue benchmark winner
   aircue benchmark rating-sheets
   ```

### E. Compile Reports & LaTeX Tables
```bash
aircue benchmark report
```
*Generated Artifacts*:
- `results/report/summary.md`
- `paper/tables/benchmark_summary.tex`
- `paper/figures/model_pass_rates.png` / `.pdf`

---

## 6. Research Paper Compilation

```bash
# Ingest latest benchmark metrics into LaTeX macros
python3 paper/build_results.py

# Compile IEEE conference paper
make -C paper
```

---

## 7. Interactive Streamlit Dashboard

```bash
streamlit run src/aircue/dashboard/app.py
```
Provides visual exploration of particulate timelines, CPCB category bands, and live playback of synthesized audio clips.

---

## 8. Simulated Node & Raspberry Pi Service Deployment

```bash
# Test simulated outdoor node publishing telemetry over MQTT:
aircue sim-node --site indore_school_01 --count 5

# Run main audio alert service listening to replay/virtual sensor:
aircue run --source replay --location Indore --speed 10.0

# Deploy on Raspberry Pi:
bash deploy/install_pi.sh
```

---

## 9. Future: Enabling Claude Models (Zero Code Changes)
To evaluate Anthropic Claude models once an API key is available:
1. Put `ANTHROPIC_API_KEY=your_key` in `.env`.
2. In `configs/benchmark.yaml`, toggle `anthropic.enabled: true`.
3. Re-run `aircue benchmark run`.


---

## 7. Personalized Voice Enrollment, HTTPS on Phone, & Edge Clip Sync

### A. Start VoiceStudio & Check Health
```bash
# Launch VoiceStudio on laptop/hub (default port 3900; override with OMNIVOICE_PORT)
~/.local/bin/VoiceStudio &
aircue tts doctor
```

### B. Local HTTPS for Phone Microphone (`getUserMedia`)
Browsers block `getUserMedia` on plain `http://aircue.local`. Generate a locally trusted certificate with `mkcert`:
```bash
mkcert -install
mkcert aircue.local localhost 127.0.0.1
aircue web --host 0.0.0.0 --port 8443 --ssl-certfile aircue.local+2.pem --ssl-keyfile aircue.local+2-key.pem
```
Install `mkcert -CAROOT/rootCA.pem` once on the phone (or use the WAV/MP3/M4A file upload fallback).

### C. CLI Voice Lifecycle & Edge Sync
```bash
# Enroll (with explicit consent flags), test intelligibility, and activate
aircue voice enroll --name "Speaker Name" --clip1 c1.wav --clip2 c2.wav --clip3 c3.wav --consent --adult-own-voice
aircue voice test <voice_id>
aircue voice activate <voice_id>

# Re-render reviewed bank for the active voice and sync to Raspberry Pi
aircue clips build --tts voicestudio --voice <voice_id> --require-reviewed --force
aircue clips sync --target pi@aircue.local:/opt/aircue/clips/ --method rsync --dry-run

# Inspect audit log or delete voice + VoiceStudio profile
aircue voice audit
aircue voice delete <voice_id>
```
