# {{PROJECT_NAME}} Workspace Constitution (`00_CONSTITUTION.md`)

> Project-level permanent rules synchronized with `.agent/rules/workspace_routing.md`. **Hard limit: ≤ 150 lines.**

## 1. Manuscript Identity & Section Map
- **Project**: `{{PROJECT_NAME}}`
- **Title**: *(Fill in manuscript title)*
- **Target Journal / Venue**: *(Fill in target journal and positioning)*
- **Primary Format**: `.{{MAIN_FORMAT}}` (Language: `{{LANG}}`)
- **Section Anchors** *(update from `03_MANUSCRIPT_MIRROR.md` TOC after first sync)*:
  - `S0` Title / Abstract / Keywords: `[P001]–[P???]`
  - `S1` Introduction: `[P???]–[P???]`
  - `S2` Methods: `[P???]–[P???]`
  - `S3` Results & Discussion: `[P???]–[P???]`
  - `S4` Conclusions: `[P???]–[P???]`
  - `App` Appendix & References: `[P???]–[P???]`

## 2. Academic & Editorial Iron Rules
1. **Zero Fabrication**: Never invent or guess numerical results, references, volume/article numbers, or DOIs. Verify citations via `citation-checker` or primary sources before locking.
2. **Semantic Fidelity**: Never alter physical meaning, statistical definitions, or evaluation windows for stylistic smoothness.
3. **Active Manuscript Protection**: Never edit `01_Manuscript_Active/` directly without explicit user confirmation; propose changes via `02_REVISION_LEDGER.md` or `DIFF_*.docx` first.
4. **Preserve Disagreements**: Record both human and AI positions side by side whenever a revision choice is unresolved; never unilaterally override.
5. **Style Guardrails**: *(Customize here: e.g., zero Chinese semicolons `；`, banned filler words, SI exponent unit style `m·s⁻¹`, abstract word budget.)*

## 3. Workspace Routing & Three-Command Protocol
- **Root zero-pollution**: Only the 5 numbered directories (`00_AGY_Memory/`, `01_Manuscript_Active/`, `02_Review_Active/`, `03_Figures_Scripts/`, `99_Archive/`) and hidden config folders (`.agent/`, `.git/`) may exist at root.
- **Single-source active manuscript**: Keep strictly 1 active manuscript in `01_Manuscript_Active/`; archive superseded versions in `99_Archive/Old_Drafts/` without "Final" labels.
- **Cold-start archive ban**: Never scan or read `99_Archive/` unless explicitly requested.
- **Commands**: `冷启动接班` / `cold-start` · `同步正文镜像` / `sync-mirror` · `执行交接存档` / `handoff`.

## 4. Rejected Routes & Anti-Rework Register
- `[NO-01]` *(Record rejected approaches, refuted review comments, or fixed trap items here — one concise bullet per item to prevent rework across windows.)*
