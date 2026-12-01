#!/usr/bin/env bash
set -euo pipefail

# Reproducible generator for AirCue progress report evidence and PDFs
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

REPORT_DIR="reports/progress_2026-12-01"
EV_DIR="$REPORT_DIR/evidence"
FIG_DIR="$REPORT_DIR/figures"
mkdir -p "$EV_DIR" "$FIG_DIR"

PY="${REPO_ROOT}/.venv/bin/python"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi

echo "[AirCue Report] Using Python: $PY"

capture() {
  local id="$1"
  local cmd="$2"
  local out="$EV_DIR/${id}.txt"
  local tmp
  tmp=$(mktemp)
  set +e
  bash -c "$cmd" >"$tmp" 2>&1
  local rc=$?
  set -e
  {
    echo "EVIDENCE_ID: $id"
    echo "COMMAND: $cmd"
    echo "UTC_TIMESTAMP: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "IST_TIMESTAMP: $(TZ=Asia/Kolkata date +%Y-%m-%dT%H:%M:%S%z)"
    echo "GIT_COMMIT: $(git rev-parse HEAD)"
    echo "GIT_DIRTY_PATHS: $(git status --porcelain | wc -l)"
    echo "EXIT_CODE: $rc"
    echo "--------------------------------------------------------------------------------"
    cat "$tmp"
  } > "$out"
  rm -f "$tmp"
  echo "  [$id] exit=$rc"
}

capture "E-001" 'git remote -v; git branch --show-current; git log --oneline -n 20; git status --short | head -n 40'
capture "E-004" "$PY -m pytest -v"
capture "E-005" "$PY -m ruff check src tests && $PY -m mypy src/aircue/trigger"
capture "E-015" "$PY -m aircue.cli tts doctor || true"
capture "E-016" "$PY -m aircue.cli benchmark plan"

(cd "$EV_DIR" && sha256sum E-*.txt > MANIFEST.sha256)
echo "[AirCue Report] Evidence and MANIFEST.sha256 updated in $EV_DIR"
