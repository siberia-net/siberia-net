# KARDON 1.3 — User Guide (English)

KARDON is a local desktop application for civilian offline analysis of images
and documents. Projects, reports and settings stay on the computer. No cloud
account is required.

## First launch

1. Open KARDON.
2. Choose **New project** or **Open the demo**.
3. Add a series and select images.
4. Wait until frames are processed.
5. Open **Materials → Review** and confirm, reject or defer findings.
6. Open **Reports**, choose frames, build a PDF and check its signature.

## Sections

| Section | Purpose |
|---|---|
| Home | Continue work, recent projects, latest reports |
| Projects | Create a project, inspect series and statistics |
| Materials | Archive, import, queue, frame analysis, annotation |
| Reports | Templates, report builder, history, PDF comparison |
| Tools | Compare frames, map, studio |
| Settings | Organization, language, density, updates, backups, extensions |
| Diagnostics | System state, activity log, support bundle |

Use `Ctrl+K` to search projects, frames and reports. `Esc` closes panels.

## Annotation

Open **Materials → Annotation**, select a frame and draw a rectangle, line or
text. Move and resize objects, use `Ctrl+Z` / `Ctrl+Shift+Z`, save a version with
a comment, restore an earlier version or export PNG/PDF/JSON. Original images
are never modified.

## Reports

A report contains a cover, selected frames, findings, review decisions and a
passport. The organization name, unit, footer and logo are taken from
**Settings → Organization**. Each generated report is stored in history with a
signature and files. PDF comparison shows changed pages, changed text and
highlighted regions.

## Updates

Open **Settings → Updates**. KARDON shows the current and available version,
release notes and progress. A signed update is downloaded, a backup is created,
local services are stopped, the installer verifies the signature and the app
restarts. If GitHub is unavailable, the app keeps working offline. A damaged or
unsigned update is rejected.

The portable edition is updated manually: close the app, keep `data` and
`models`, unpack the new portable folder and move the data across. See
`PORTABLE.md`.

## Backups

**Settings → Backups** creates incremental snapshots. Unchanged files are stored
once by SHA-256. Restore verifies every object and the SQLite integrity before
replacing data; the previous database is kept as a safety copy.

## Extensions

**Settings → Extensions** lists built-in and installed extensions. WASM
extensions run in Wasmtime with a memory limit, fuel limit and no network or
file-system access. Declarative export extensions only receive the permissions
listed in the manifest.

## Organization deployment

1. Install KARDON with the NSIS installer.
2. Put model weights into `models` (or use the configured model directory).
3. Fill in **Settings → Organization**.
4. Create a backup and test restore on a non-production project.
5. Train staff on the demo project.
6. Keep the installer and SHA-256 in the organization's software archive.

No Python, Node.js, Ollama or developer tools are required on a user computer.

## Limitations

- Civilian offline analysis only.
- No UAV control, swarm logic, telemetry, people or vehicle tracking.
- Linux packages are built but not yet verified on a target Ubuntu machine.
- Windows Authenticode is not configured; updater artifacts are signed with
  minisign and verified by Tauri.
- PDF comparison is a visual aid, not a legal expert examination.
