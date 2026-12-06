# paper-revision-ops

An Agent Skill and zero-dependency Python CLI for **multi-round academic manuscript revision** across **Word (`.docx`)**, **LaTeX (`.tex`)**, and **Markdown (`.md`)** drafts.

面向已有论文初稿的多轮精修、跨窗记忆交接与红黑对照审阅工作流 Skill（兼容 Antigravity / Claude Code / Codex / Gemini CLI）。

---

## Why This Skill?

Multi-round academic paper revision with AI coding agents routinely breaks down in four ways:
1. **Version sprawl**: "Final_v2_really_final.docx" duplicates confuse both author and agent.
2. **Context loss across chat windows**: Fresh sessions re-read entire drafts or re-propose already rejected edits.
3. **Unverified changes & DOI hallucinations**: Direct edits to the active manuscript hide subtle wording drift or silently corrupt citations.
4. **Hard-to-review prose diffs**: Reviewing paragraph edits inside chat logs is slow and error-prone compared to side-by-side red-black Word checklists.

`paper-revision-ops` solves these with a strict, non-destructive governance loop:
- **5-directory workspace layout** with root zero-pollution.
- **Single-source active manuscript** in `01_Manuscript_Active/` (`.docx`, `.tex` incl. `\input`/`\include`, or `.md`) with Word `~$` lock-file interception.
- **Read-only numbered mirror** (`00_AGY_Memory/03_MANUSCRIPT_MIRROR.md`) with `[P001]`–`[PNNN]` paragraph anchors and a top navigation TOC.
- **Three-layer cross-window memory**: `00_CONSTITUTION.md` (≤ 150 lines), `01_HANDOFF.md` (≤ 80 lines), and `02_REVISION_LEDGER.md` (single 8-column table).
- **Verified red-black replacement `.docx` generator** with native Word red strikethrough, red bold underline, green copy-ready boxes, bidirectional diff assertions, and optional banned-word / semicolon checks.
- **Zero-delete safety guarantee**: the CLI never deletes any file or directory.

---

## Workspace Layout Created by `init`

```text
my-paper/
├── .agent/rules/workspace_routing.md     # Always-on routing & 3-command protocol
├── 00_AGY_Memory/
│   ├── 00_CONSTITUTION.md                # Paper map, academic red lines, rejected routes (<= 150 lines)
│   ├── 01_HANDOFF.md                     # Current window state & top-3 priorities (<= 80 lines)
│   ├── 02_REVISION_LEDGER.md             # Single 8-column master revision table
│   └── 03_MANUSCRIPT_MIRROR.md           # Auto-generated read-only [P###] mirror
├── 01_Manuscript_Active/                 # Strictly ONE active manuscript (.docx / .tex / .md)
├── 02_Review_Active/                     # Active DIFF_* / REVIEW_* / RESPONSE_* checklists
├── 03_Figures_Scripts/                   # Figures, plotting scripts, _tmp/ scratch
└── 99_Archive/                           # Cold archive (blocked on cold start)
    ├── Old_Drafts/
    ├── Old_Reviews_WorkOrders/
    └── Handoff_History/
```

---

## Installation

Clone this repository into your agent's global skills folder (or into a project's local `.agents/skills/`):

| Agent CLI | Global Skill Path | Local Workspace Path |
| --- | --- | --- |
| **Antigravity 2.0** | `~/.gemini/config/skills/paper-revision-ops` | `.agents/skills/paper-revision-ops` |
| **Claude Code** | `~/.claude/skills/paper-revision-ops` | `.claude/skills/paper-revision-ops` |
| **Codex** | `~/.agents/skills/paper-revision-ops` | `.agents/skills/paper-revision-ops` |
| **Gemini CLI** | `~/.gemini/skills/paper-revision-ops` | `.gemini/skills/paper-revision-ops` |

Example (Antigravity global install):

```bash
git clone https://github.com/zx991123-lab/paper-revision-ops.git ~/.gemini/config/skills/paper-revision-ops
```

**Requirements**: Python 3.10+ (zero mandatory third-party packages; `python-docx` is used automatically when installed and falls back cleanly to Python stdlib OOXML parsing otherwise).

---

## Quick Start

### 1. Initialize a Paper Workspace

```bash
uv run --no-project scripts/paper_ops.py init \
  --workspace "/path/to/my-paper" \
  --project "Paper1_Multiphase" \
  --lang cn \
  --format docx
```

### 2. Sync the Read-Only Mirror (`.docx` / `.tex` / `.md`)

Place your single active manuscript in `01_Manuscript_Active/`, then run:

```bash
uv run --no-project scripts/paper_ops.py sync-mirror \
  --workspace "/path/to/my-paper"
```

For multi-file LaTeX manuscripts, pass `--main-tex main.tex` (or let `sync-mirror` auto-detect the unique `\documentclass` root file and expand `\input{}` / `\include{}`).

### 3. Build a Verified Red-Black Replacement Checklist (`.docx`)

```bash
uv run --no-project scripts/paper_ops.py build-diff \
  --input examples/sample_diff_cards.json \
  --output "/path/to/my-paper/02_Review_Active/DIFF_Sample.docx" \
  --forbid-cn-semicolon \
  --ban-words "显著,此外"
```

### 4. Audit Workspace Health & Archive Handoff

```bash
uv run --no-project scripts/paper_ops.py audit \
  --workspace "/path/to/my-paper" \
  --output "/path/to/my-paper/03_Figures_Scripts/_tmp/audit.json"

uv run --no-project scripts/paper_ops.py handoff \
  --workspace "/path/to/my-paper"
```

---

## Three-Command Session Protocol（三句极简口令）

Once initialized, every workspace gets `.agent/rules/workspace_routing.md` enabling three short commands in any new chat window:

1. **`冷启动接班` / `cold-start`**: Read ONLY `00_CONSTITUTION.md` and `01_HANDOFF.md` (never scan `99_Archive/` or full mirror), summarize in ≤ 5 bullets, and pause for confirmation.
2. **`同步正文镜像` / `sync-mirror`**: Run `sync-mirror`, enforce single-manuscript compliance, and update the active manuscript name in `01_HANDOFF.md`.
3. **`执行交接存档` / `handoff`**: Archive `01_HANDOFF.md` to `99_Archive/Handoff_History/`, write a crisp new handoff (≤ 80 lines), update `02_REVISION_LEDGER.md` without deleting history, and confirm it is safe to close the window.

---

## License

MIT License — see [LICENSE](./LICENSE).
