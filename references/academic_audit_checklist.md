# Academic Manuscript Revision Audit Checklist

Use this reference checklist during multi-round revisions, red-black diff generation, and pre-submission audits.

## 1. Reference & DOI Anti-Hallucination Protocol
- **Never trust an unverified DOI suggestion**: Before changing any existing DOI or adding a new reference, verify the exact title, authors, journal, volume, article number/pages, and DOI via `citation-checker` or primary databases (`literature-search-openalex`, `literature-search-arxiv`, `pubmed-database`, `literature-search-europepmc`).
- **Protect verified originals**: If an intermediate review sheet claims an existing DOI is wrong, cross-check BOTH the old DOI and the proposed replacement DOI independently before editing. Log refuted claims in `00_CONSTITUTION.md` (`[NO-XX]`) and mark them `REJECTED` in `02_REVISION_LEDGER.md`.
- **In-text vs. bibliography parity**: Confirm every newly added in-text citation has a matching bibliography entry and vice versa.

## 2. Quantitative & Window Consistency
- **No subject drift when condensing prose**: When shortening abstracts, discussions, or conclusions, ensure every multiplier, percentage, and error bound retains its exact physical subject (e.g., displacement vs. impulse, RMS vs. peak) and time/parameter window.
- **Primary vs. secondary evaluation windows**: When boundary contact, saturation, or edge artifacts affect late-stage data, establish the artifact-free window as the primary quantitative benchmark and clearly label full-window figures as secondary reference.
- **Cross-table and text consistency**: Spot-check that numbers quoted in Abstract, Results prose, Tables, Appendix, and Conclusions match to consistent rounding precision.

## 3. Figure–Text Reconciliation
- **Visual readability check**: Inspect final raster/vector figures directly for label overlaps with streamlines/curves/legends, clipped axis titles, mismatched case labels, and inconsistent units.
- **Weak diagnostic metrics**: Do not put noisy or poorly separated proxy metrics into main prose tables just because they exist in diagnostic CSVs; retain only physically decisive, well-separated indicators.
- **Caption–figure match**: Verify subpanel labels `(a)`, `(b)`, ... match the exact figure file intended for submission.

## 4. Red-Black Replacement Sheet Hygiene
- **Bidirectional exactness**: Every red-black card must reconstruct the exact old text when red additions (`++...++`) are stripped, and reconstruct the exact target clean text when red deletions (`~~...~~`) are stripped.
- **Zero markup leakage**: Validate the generated `.docx` XML for zero leftover `~~`, `++`, `**`, `_{`, `^{`, and raw Markdown backticks.
- **Style guardrail scan**: Run `paper_ops.py audit` or `build-diff` with `--forbid-cn-semicolon` and project-specific `--ban-words` so prohibited punctuation or filler words never leak back into clean replacement boxes.

## 5. Safe Archival & Handoff Hygiene
- **Close Word before sync or move**: Reject operations whenever `~$*.docx` lock files exist.
- **Retire transitional review files**: Once an intermediate review document has been superseded or contains refuted comments, move it to `99_Archive/Old_Reviews_WorkOrders/` so future windows cannot misread it.
- **Respect memory budgets**: Keep `00_CONSTITUTION.md` ≤ 150 lines and `01_HANDOFF.md` ≤ 80 lines so every fresh window starts fast and focused.
