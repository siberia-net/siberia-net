# QUANTUM storage maintenance

`tools/storage_cleanup.py` is the shared, dry-run-by-default maintenance tool.
It can be reused by KARDON, VERITAS and future Tauri/Python projects with
`--root <project>` (safe cleanup categories use project-relative paths).

## Commands

```powershell
# Dry-run all safe categories + shared cache report (no deletion)
.venv\Scripts\python.exe tools\storage_cleanup.py

# Apply KARDON-owned safe artifacts only
.venv\Scripts\python.exe tools\storage_cleanup.py --apply --categories tests,build,pycache,temp,dedup

# Inventory + history line; automatic safe cleanup if C:/E: free < 30 GiB
.venv\Scripts\python.exe tools\storage_cleanup.py --maintain --inventory --auto-low-space --quiet

# Optional deep cleanup of reproducible Rust build-script outputs (manual only)
.venv\Scripts\python.exe tools\storage_cleanup.py --apply --categories rust-cache
```

History: one compact JSONL line per inventory in
`~/.config/opencode/storage_history.jsonl` (C:/E: free, KARDON hardlink-aware
and apparent bytes, VERITAS hardlink-aware bytes, models, top KARDON dirs,
shared caches). No background deletion and no access to shared caches without
coordination.

## Integrations

- `build.ps1` runs safe `build,pycache,dedup` cleanup after a successful build.
- `tests/conftest.py` removes `data/_tests` after a successful pytest session.
- `tools/storage_guard.ps1` is the wrapper for Windows Task Scheduler
  (`KARDON Storage Maintenance`, weekly user-level task, inventory + safe
  cleanup only when free space < 30 GiB; dry-run otherwise). Scheduled task is
  optional and never kills active processes.
- `--root` compatibility: VERITAS can run the same script against its project
  root; shared caches remain report-only/coordinated via QUANTUM.
