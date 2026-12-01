# Evidence Pack README

Each `E-*.txt` file in this directory was captured directly on `2026-12-01` (IST `Asia/Kolkata`) from the AirCue repository at commit `dea6ef8b80223cf60cef8b07cfee4eb04171e310` (plus uncommitted Phase 2/3 working-tree additions).

Every file includes:
- `EVIDENCE_ID`, `COMMAND`, `UTC_TIMESTAMP`, `IST_TIMESTAMP`
- `GIT_COMMIT`, `GIT_DIRTY_PATHS`, `EXIT_CODE`
- Raw stdout/stderr output

Integrity hashes for all `E-*.txt` files are recorded in `MANIFEST.sha256`. Verify with:
```bash
cd reports/progress_2026-12-01/evidence && sha256sum -c MANIFEST.sha256
```
