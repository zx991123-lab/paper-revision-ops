---
name: paper-revision-ops
description: >-
  Manage multi-round academic manuscript revisions across Word (.docx), LaTeX
  (.tex), and Markdown (.md) drafts using a single-source active manuscript
  policy, read-only numbered paragraph mirrors, three-layer cross-window memory
  (constitution, handoff, revision ledger), three-command session protocols, and
  verified red-black replacement Word checklists. Use when organizing a paper
  workspace, syncing manuscript mirrors, auditing revisions, generating
  red-black diff replacement sheets, or handing off manuscript work across agent
  windows.
---

# Paper Revision Ops

## Overview

`paper-revision-ops` is a lightweight engineering workflow for **multi-round academic manuscript revision** once a first draft exists. It prevents four common failure modes in long-running AI-assisted paper editing: version sprawl, context loss across chat windows, silent unauthorized edits or hallucinated DOIs, and hard-to-audit prose changes.

Core architecture:
- **Five-directory workspace layout** with strict root cleanliness (`00_AGY_Memory/`, `01_Manuscript_Active/`, `02_Review_Active/`, `03_Figures_Scripts/`, `99_Archive/`).
- **Single-source active manuscript** in `01_Manuscript_Active/` supporting **Word (`.docx`)**, **LaTeX (`.tex`)**, and **Markdown (`.md`)** drafts.
- **Read-only numbered mirror** (`00_AGY_Memory/03_MANUSCRIPT_MIRROR.md`) with `[P001]`–`[PNNN]` paragraph anchors and a top navigation TOC for targeted local reading.
- **Three-layer cross-window memory**: `00_CONSTITUTION.md` (≤ 150 lines), `01_HANDOFF.md` (≤ 80 lines), and `02_REVISION_LEDGER.md` (single 8-column table).
- **Verified red-black replacement Word checklists** (`.docx`) with native red strikethrough, red bold underline, green copy-ready boxes, and automated round-trip consistency assertions.

## Dependencies

This skill performs local file governance and formatting only. Delegate external literature discovery, PDF decomposition, and bibliography verification to dedicated installed skills rather than reimplementing API calls:

- **`citation-checker`**: Mandatory whenever verifying reference accuracy, article numbers, volume/page metadata, or DOIs (prevents hallucinated or mismatched DOIs).
- **`literature-search-openalex` / `literature-search-arxiv` / `literature-search-europepmc` / `pubmed-database`**: Use when searching for new supporting literature to cite during revision.
- **`paper-processing`**: Use when decomposing external reference PDFs or supplementary tables during rebuttal or comparison work.

## Quick Start

Initialize a new or existing paper directory (safe non-destructive setup; never deletes files):

```bash
uv run --no-project scripts/paper_ops.py init \
  --workspace "/path/to/my-paper" \
  --project "Paper_Title_Short" \
  --lang cn \
  --format docx
```

Place your single active manuscript into `01_Manuscript_Active/`, then generate its read-only numbered mirror:

```bash
uv run --no-project scripts/paper_ops.py sync-mirror \
  --workspace "/path/to/my-paper"
```

> If `uv` is not available in a local Windows shell, run the same script directly with Python 3.10+ (e.g., `python scripts/paper_ops.py ...`). Zero third-party Python packages are strictly required; `python-docx` is used automatically when installed and falls back cleanly to Python stdlib OOXML parsing otherwise.

## Utility Scripts

All programmatic work is encapsulated in [scripts/paper_ops.py](./scripts/paper_ops.py). Every subcommand writes structured outputs to files, prints only short status lines to stdout, exits with code `1` on violations, and **never deletes any file or directory**.

### 1. `init` — Bootstrap Standard Paper Workspace

Creates the five standard directories, archive subfolders, project-level always-on rule (`.agent/rules/workspace_routing.md`), and three-layer memory templates from [resources/](./resources/). Existing files are skipped unless `--force` is passed.

```bash
uv run --no-project scripts/paper_ops.py init \
  --workspace "/path/to/my-paper" \
  --project "P2_Droplet_Breakup" \
  --lang en \
  --format tex \
  --output "/path/to/my-paper/03_Figures_Scripts/_tmp/init_report.json"
```

### 2. `sync-mirror` — Refresh Read-Only Numbered Mirror

Enforces the single active manuscript rule inside `01_Manuscript_Active/` (blocks `~$*.docx` lock files and duplicate manuscripts), extracts headings, `[P###]` paragraphs, equations, and Markdown tables in natural order, and writes `00_AGY_Memory/03_MANUSCRIPT_MIRROR.md`.

- **`.docx`**: Preserves superscripts (`^{...}`), subscripts (`_{...}`), OMML math, data tables, and equation blocks.
- **`.tex`**: Auto-detects the unique `\documentclass` root file (or uses `--main-tex`), expands `\input{}` / `\include{}` with cycle/missing-file checks, strips comments, and converts sections, equations, and `tabular` tables.
- **`.md`**: Preserves Markdown headings and tables while numbering every body paragraph `[P###]`.

```bash
uv run --no-project scripts/paper_ops.py sync-mirror \
  --workspace "/path/to/my-paper" \
  --main-tex "main.tex"
```

### 3. `build-diff` — Generate Verified Red-Black Replacement `.docx`

Compiles a structured JSON revision list (see [examples/sample_diff_cards.json](./examples/sample_diff_cards.json)) into a Word `.docx` containing native red strikethrough (`~~...~~`), red bold underline (`++...++`), superscripts/subscripts, summary overview table, and green copy-ready clean boxes. Fails loudly if markup is unbalanced, reconstructed new text mismatches `clean`, or clean boxes violate optional `--forbid-cn-semicolon` / `--ban-words` rules.

```bash
uv run --no-project scripts/paper_ops.py build-diff \
  --input "/path/to/my-paper/03_Figures_Scripts/_tmp/diff_cards.json" \
  --output "/path/to/my-paper/02_Review_Active/DIFF_Ch0-2_V1_to_V2.docx" \
  --source-mirror "/path/to/my-paper/00_AGY_Memory/03_MANUSCRIPT_MIRROR.md" \
  --forbid-cn-semicolon \
  --ban-words "显著,此外"
```

### 4. `handoff` — Archive Old Handoff & Enforce Line Limits

Copies the current `00_AGY_Memory/01_HANDOFF.md` to `99_Archive/Handoff_History/HANDOFF_YYYYMMDD_HHMM.md`, validates `00_CONSTITUTION.md` (≤ 150 lines) and any replacement handoff file (≤ 80 lines), and optionally swaps in the new handoff file.

```bash
uv run --no-project scripts/paper_ops.py handoff \
  --workspace "/path/to/my-paper" \
  --new-handoff "/path/to/my-paper/03_Figures_Scripts/_tmp/new_handoff.md" \
  --output "/path/to/my-paper/03_Figures_Scripts/_tmp/handoff_report.json"
```

### 5. `audit` — Workspace Health & Style Guardrail Check

Verifies root zero-pollution, strict single active manuscript, zero `~$` lock files, constitution/handoff line budgets, valid 8-column `02_REVISION_LEDGER.md`, mirror freshness, and optional banned-word / semicolon compliance across the mirror body.

```bash
uv run --no-project scripts/paper_ops.py audit \
  --workspace "/path/to/my-paper" \
  --output "/path/to/my-paper/03_Figures_Scripts/_tmp/audit_report.json" \
  --forbid-cn-semicolon \
  --ban-words "显著,此外"
```

## Three-Command Session Protocol

Installed automatically into each paper workspace's `.agent/rules/workspace_routing.md`:

1. **`冷启动接班` / `cold-start`**: Read ONLY `00_CONSTITUTION.md` and `01_HANDOFF.md` (never scan `99_Archive/` or the full mirror). Summarize in ≤ 5 bullets: active manuscript version, current stage & open human-vs-AI disagreements, non-negotiable red lines / rejected routes, and target local read range. Pause for user confirmation before reading `02_REVISION_LEDGER.md` or specific line ranges of `03_MANUSCRIPT_MIRROR.md`.
2. **`同步正文镜像` / `sync-mirror`**: Run `paper_ops.py sync-mirror`, verify single-file integrity in `01_Manuscript_Active/`, and sync the active filename into `01_HANDOFF.md`.
3. **`执行交接存档` / `handoff`**: Run `paper_ops.py handoff` to archive `01_HANDOFF.md` and install the updated handoff (≤ 80 lines), append status/rationale updates to `02_REVISION_LEDGER.md` without deleting history, append any new hard red line to `00_CONSTITUTION.md` (≤ 150 lines), and confirm the window can be safely closed.

For detailed scientific revision verification steps (DOI checking, metric-window drift prevention, figure-text consistency), read [references/academic_audit_checklist.md](./references/academic_audit_checklist.md).

## Common Mistakes

- **Editing `01_Manuscript_Active/` directly without approval**: Always propose revisions via `02_REVISION_LEDGER.md` or a `DIFF_*.docx` replacement sheet first; only touch the authoritative manuscript after explicit confirmation, and archive the previous version into `99_Archive/Old_Drafts/` before upgrading.
- **Accepting unverified DOIs or citations**: Never edit or add a DOI from memory; always verify via `citation-checker` or live literature lookup before locking any citation item.
- **Reading `99_Archive/` or full mirrors at cold start**: Doing so pollutes context with obsolete drafts and refuted review comments. Always use the TOC in `03_MANUSCRIPT_MIRROR.md` to read only the required `[P###]` line slice.
- **Dropping qualifiers during prose tightening**: When shortening abstracts or conclusions, never merge distinct quantities (e.g., displacement vs. impulse, or different evaluation windows) under a single ambiguous multiplier.
