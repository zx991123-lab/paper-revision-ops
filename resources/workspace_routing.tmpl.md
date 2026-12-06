---
trigger: always_on
description: Workspace file routing, root zero-pollution, anti-misread guardrails, and three-command handoff protocol for {{PROJECT_NAME}}
---

# Workspace Routing & Revision Guardrails ({{PROJECT_NAME}})

These rules apply to the entire project workspace and stay synchronized with `00_AGY_Memory/00_CONSTITUTION.md`.

## 1. Root Zero-Pollution
- Never create, export, or save loose files (`.md`, `.docx`, `.tex`, `.py`, `.csv`, figures, or logs) directly in the workspace root.
- Only the **5 numbered top-level directories** plus hidden configuration folders (`.agent/`, `.git/`) may exist at root:
  1. `00_AGY_Memory/`
  2. `01_Manuscript_Active/`
  3. `02_Review_Active/`
  4. `03_Figures_Scripts/`
  5. `99_Archive/`

## 2. Mandatory File Routing
- **Authoritative active manuscript → `01_Manuscript_Active/`**
  - Enforce a **strict single-manuscript policy** (one active `.docx`, `.md`, or single-root `.tex` project; zero `~$*.docx` Word lock files).
  - Before creating a new version (e.g., `V2`), move the superseded version into `99_Archive/Old_Drafts/`.
  - Use version + date naming (e.g., `{{PROJECT_NAME}}_V1_0_YYYYMMDD.{{MAIN_FORMAT}}`); avoid misleading labels such as "Final" / "最终稿".
- **Red-black diffs, review checklists, rebuttal drafts → `02_Review_Active/`**
  - Prefix new files with `DIFF_`, `REVIEW_`, or `RESPONSE_`.
  - Move absorbed/superseded review sheets into `99_Archive/Old_Reviews_WorkOrders/` promptly.
- **Figures, plotting code, diagnostic data, figure work orders → `03_Figures_Scripts/`**
  - Group assets into `figXX_topic/` subdirectories.
  - Put temporary audit scripts or scratch outputs in `03_Figures_Scripts/_tmp/` and clean up after verification.
- **Cross-window memory, handoff, revision ledger, mirror → `00_AGY_Memory/`**
  - Archive completed handoff snapshots into `99_Archive/Handoff_History/`.

## 3. Anti-Misread Guardrails
- **Cold-start archive ban**: Never scan, search, or read `99_Archive/` during cold start unless the user explicitly asks to inspect an archived draft or work order.
- **No unauthorized edits to active manuscript**: Never overwrite files in `01_Manuscript_Active/` without explicit user confirmation.
- **No silent deletion**: Never delete files or directories without explicit user approval.

## 4. Three-Command Session Protocol

### Command 1: `冷启动接班` / `cold-start`
1. Read ONLY `00_AGY_Memory/00_CONSTITUTION.md` and `00_AGY_Memory/01_HANDOFF.md`. Do NOT scan `99_Archive/` or read the full manuscript mirror.
2. Summarize in **≤ 5 bullets**: (a) active manuscript filename/version, (b) current stage & open human-vs-AI disagreements, (c) hard red lines / rejected routes, (d) intended local section/paragraph range for this turn.
3. Pause immediately and wait for user confirmation before loading relevant rows of `02_REVISION_LEDGER.md` or target line ranges of `03_MANUSCRIPT_MIRROR.md`.

### Command 2: `同步正文镜像` / `sync-mirror`
1. Run `paper_ops.py sync-mirror --workspace "."` to refresh `00_AGY_Memory/03_MANUSCRIPT_MIRROR.md`.
2. Confirm strict single-manuscript compliance in `01_Manuscript_Active/` and sync the active filename into `00_AGY_Memory/01_HANDOFF.md`.

### Command 3: `执行交接存档` / `handoff`
1. Archive current `00_AGY_Memory/01_HANDOFF.md` to `99_Archive/Handoff_History/HANDOFF_YYYYMMDD_HHMM.md`.
2. Rewrite `00_AGY_Memory/01_HANDOFF.md` (**strictly ≤ 80 lines**) keeping only: active manuscript filename, completed items, unresolved human-vs-AI positions, top 3 priority tasks for the next window, and target L1 local read ranges.
3. Append/update status and rationale in `00_AGY_Memory/02_REVISION_LEDGER.md` without deleting history; if a new hard red line or rejected route emerged, append 1 concise line to `00_AGY_Memory/00_CONSTITUTION.md` (**strictly ≤ 150 lines**).
4. Confirm completion and tell the user it is safe to close the current window.
