# {{PROJECT_NAME}} Cross-Window Handoff (`01_HANDOFF.md`)

> Updated: {{DATE_STR}} | **Hard limit: ≤ 80 lines** | Cold-start reads ONLY `00_CONSTITUTION.md` and this file.

## 1. Current Authoritative State
- **Active Manuscript**: `01_Manuscript_Active/<PLACE_SINGLE_MANUSCRIPT_HERE>.{{MAIN_FORMAT}}`
- **Read-Only Mirror**: `00_AGY_Memory/03_MANUSCRIPT_MIRROR.md` *(run `sync-mirror` once the active manuscript is in place)*
- **Current Stage**: Workspace initialized; ready for first mirror sync and section-by-section revision review.

## 2. Completed in Last Session
1. Initialized standard 5-directory layout, always-on routing rules (`.agent/rules/workspace_routing.md`), and three-layer memory files.

## 3. Open Decisions & Human-vs-AI Disagreements
- *(None yet — list unresolved items with both human and AI positions side by side.)*

## 4. Top 3 Priority Tasks for Next Window
1. Place the single active manuscript into `01_Manuscript_Active/` and run `同步正文镜像` / `sync-mirror`.
2. Fill in manuscript title, journal target, and `[P###]` section map in `00_CONSTITUTION.md`.
3. Log initial revision tasks in `02_REVISION_LEDGER.md` and begin section-scoped review.

## 5. Recommended L1 Local Read Ranges (Do Not Read Full Mirror on Cold Start)
- **Ledger**: `00_AGY_Memory/02_REVISION_LEDGER.md` (filter by target section `S0`–`App`).
- **Mirror**: Read lines `1–45` of `00_AGY_Memory/03_MANUSCRIPT_MIRROR.md` (TOC only) to locate exact `[P###]` line slices.
