# What Is Needed From the Author (`Yusuf Malu Bhai Wala`)

Ordered by critical path:

1. **Commit current working-tree changes** (547 untracked/modified paths on `main`):
   ```bash
   git status
   git add -A && git commit -m "feat: add Phase 2-3 voice enrollment, setup wizard, mobile UI, and 2026-11-30 snapshot"
   ```
2. **Start VoiceStudio and run live voice enrollment + EN/HI intelligibility test**:
   ```bash
   ~/.local/bin/VoiceStudio &
   aircue tts doctor
   # Record 3 real clips (consent, EN, HI) and enroll:
   aircue voice enroll --name "Yusuf Malu Bhai Wala" --clip1 c1.wav --clip2 c2.wav --clip3 c3.wav --consent --adult-own-voice
   aircue voice test <voice_id>
   aircue voice activate <voice_id>
   ```
3. **Human review of `data/message_bank.jsonl` and `docs/HINDI_REVIEW.md`** (`0 / 400` entries currently reviewed):
   - Export review sheets (`aircue agent bank export`), have a native Hindi speaker review `docs/HINDI_REVIEW.md` (including Phase 2 thermal/scenario and Phase 3 consent prompts), and ingest (`aircue agent bank review ...`).
4. **Run live LLM benchmark (6-day free-tier schedule or $10 OpenRouter top-up for 1-day completion)**:
   ```bash
   aircue benchmark v2
   ```
5. **Re-render clips with VoiceStudio & test on Raspberry Pi + PA horn outdoors**:
   ```bash
   aircue clips build --tts voicestudio --voice <voice_id> --require-reviewed --force
   aircue clips sync --target pi@aircue.local:/opt/aircue/clips/ --method rsync
   ```
6. **Verify 8 `% VERIFY` citations in `paper/refs.bib`**, fill `[MENTOR NAME]`, and compile `paper/main.tex` on a machine with `pdflatex` (or Overleaf).
