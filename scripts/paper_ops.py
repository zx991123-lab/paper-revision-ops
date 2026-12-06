#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
paper_ops.py — Multi-format academic manuscript revision workflow CLI.

Subcommands:
  init         Initialize standard 5-directory workspace, always-on rules, and 3-layer memory files.
  sync-mirror  Sync single active manuscript (.docx / .tex / .md) into read-only numbered Markdown mirror.
  build-diff   Generate verified red-black replacement checklist (.docx) from JSON cards.
  handoff      Archive current 01_HANDOFF.md and enforce constitution/handoff line budgets.
  audit        Validate workspace health, single-source rule, lock files, line caps, and style guardrails.

Safety guarantee:
  This script NEVER deletes any file or directory. All violations fail loudly with exit code 1.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

try:
    import docx as python_docx  # type: ignore
    HAS_PYTHON_DOCX = True
except ImportError:
    HAS_PYTHON_DOCX = False

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"

STANDARD_VISIBLE_DIRS = [
    "00_AGY_Memory",
    "01_Manuscript_Active",
    "02_Review_Active",
    "03_Figures_Scripts",
    "99_Archive",
]

ARCHIVE_SUBDIRS = [
    "99_Archive/Old_Drafts",
    "99_Archive/Old_Reviews_WorkOrders",
    "99_Archive/Handoff_History",
]

SKILL_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_DIR = SKILL_ROOT / "resources"


def fail(msg: str) -> None:
    sys.stderr.write(f"[ERROR] {msg}\n")
    sys.exit(1)


def write_json_if_requested(output_path: str | None, payload: dict[str, Any]) -> None:
    if not output_path:
        return
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# =============================================================================
# 1. Subcommand: init
# =============================================================================
def cmd_init(args: argparse.Namespace) -> None:
    ws = Path(args.workspace).resolve()
    ws.mkdir(parents=True, exist_ok=True)

    dirs_to_create = STANDARD_VISIBLE_DIRS + ARCHIVE_SUBDIRS + [".agent/rules"]
    created_dirs: list[str] = []
    for rel in dirs_to_create:
        d = ws / rel
        if not d.exists():
            d.mkdir(parents=True, exist_ok=True)
            created_dirs.append(rel)

    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    replacements = {
        "{{PROJECT_NAME}}": args.project,
        "{{LANG}}": args.lang,
        "{{MAIN_FORMAT}}": args.format,
        "{{DATE_STR}}": now_str,
    }

    template_targets = [
        ("workspace_routing.tmpl.md", ".agent/rules/workspace_routing.md"),
        ("00_CONSTITUTION.tmpl.md", "00_AGY_Memory/00_CONSTITUTION.md"),
        ("01_HANDOFF.tmpl.md", "00_AGY_Memory/01_HANDOFF.md"),
        ("02_REVISION_LEDGER.tmpl.md", "00_AGY_Memory/02_REVISION_LEDGER.md"),
    ]

    created_files: list[str] = []
    skipped_files: list[str] = []
    overwritten_files: list[str] = []

    for tmpl_name, rel_dst in template_targets:
        tmpl_path = RESOURCES_DIR / tmpl_name
        if not tmpl_path.is_file():
            fail(f"Missing template file: {tmpl_path}")
        content = tmpl_path.read_text(encoding="utf-8")
        for k, v in replacements.items():
            content = content.replace(k, v)
        dst_path = ws / rel_dst
        if dst_path.exists() and not args.force:
            skipped_files.append(rel_dst)
            continue
        existed = dst_path.exists()
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        dst_path.write_text(content, encoding="utf-8")
        if existed:
            overwritten_files.append(rel_dst)
        else:
            created_files.append(rel_dst)

    report = {
        "command": "init",
        "workspace": str(ws),
        "project": args.project,
        "lang": args.lang,
        "format": args.format,
        "created_dirs": created_dirs,
        "created_files": created_files,
        "overwritten_files": overwritten_files,
        "skipped_files": skipped_files,
    }
    write_json_if_requested(args.output, report)
    print(
        f"[OK] Workspace initialized at {ws} "
        f"(dirs+={len(created_dirs)}, files+={len(created_files)}, "
        f"overwritten={len(overwritten_files)}, skipped={len(skipped_files)})"
    )
    if args.output:
        print(f"     Report: {args.output}")


# =============================================================================
# 2. Subcommand: sync-mirror (.docx / .tex / .md)
# =============================================================================
def discover_active_manuscript(ws: Path, main_tex: str | None = None) -> tuple[Path, str]:
    active_dir = ws / "01_Manuscript_Active"
    if not active_dir.is_dir():
        fail(f"Active manuscript directory not found: {active_dir}")

    locks = sorted(p.name for p in active_dir.rglob("~$*.docx"))
    if locks:
        fail(f"Detected open Word lock file(s) in 01_Manuscript_Active; close Word first: {locks}")

    supported_exts = {".docx", ".tex", ".md"}
    top_candidates = sorted(
        p for p in active_dir.iterdir()
        if p.is_file() and p.suffix.lower() in supported_exts and not p.name.startswith("~$")
    )

    if main_tex:
        target = active_dir / main_tex
        if not target.is_file():
            fail(f"--main-tex file not found: {target}")
        other_non_tex = [p.name for p in top_candidates if p.suffix.lower() != ".tex"]
        if other_non_tex:
            fail(f"Single-source violation: non-TeX files found alongside --main-tex: {other_non_tex}")
        return target, "tex"

    if not top_candidates:
        fail(f"No supported manuscript (.docx/.tex/.md) found in {active_dir}")

    exts = {p.suffix.lower() for p in top_candidates}
    if len(exts) > 1:
        fail(
            f"Single-source violation: mixed manuscript formats in 01_Manuscript_Active: "
            f"{[p.name for p in top_candidates]}"
        )

    ext = next(iter(exts))
    if ext in (".docx", ".md"):
        if len(top_candidates) != 1:
            fail(
                f"Single-source violation: expected strictly 1 {ext} manuscript in 01_Manuscript_Active, "
                f"found {len(top_candidates)}: {[p.name for p in top_candidates]}"
            )
        return top_candidates[0], ext.lstrip(".")

    # ext == ".tex": allow single file OR multi-file LaTeX project with exactly one \documentclass root
    if len(top_candidates) == 1:
        return top_candidates[0], "tex"

    roots = []
    for p in top_candidates:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"(?m)^[^%\n]*\\documentclass\b", txt):
            roots.append(p)
    if len(roots) == 1:
        return roots[0], "tex"
    fail(
        f"Ambiguous multi-file LaTeX directory in 01_Manuscript_Active: found {len(roots)} "
        f"\\documentclass root files among {[p.name for p in top_candidates]}. "
        f"Pass --main-tex <file.tex> or archive superseded drafts."
    )
    raise AssertionError("unreachable")


def _extract_math_text(elem: ET.Element) -> str:
    return "".join(node.text for node in elem.iter() if node.tag == f"{M_NS}t" and node.text)


def _extract_docx_para_text(p_elem: ET.Element) -> str:
    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        for child in node:
            tag = child.tag
            if tag == f"{W_NS}del":
                continue
            elif tag == f"{W_NS}ins":
                walk(child)
            elif tag == f"{W_NS}r":
                rpr = child.find(f"{W_NS}rPr")
                va = None
                if rpr is not None:
                    v = rpr.find(f"{W_NS}vertAlign")
                    if v is not None:
                        va = v.attrib.get(f"{W_NS}val")
                rtxt: list[str] = []
                for rc in child:
                    if rc.tag == f"{W_NS}t" and rc.text:
                        rtxt.append(rc.text)
                    elif rc.tag == f"{W_NS}tab":
                        rtxt.append("\t")
                    elif rc.tag == f"{W_NS}br":
                        rtxt.append(" ")
                s = "".join(rtxt)
                if s:
                    if va == "superscript":
                        s = f"^{{{s}}}"
                    elif va == "subscript":
                        s = f"_{{{s}}}"
                    parts.append(s)
            elif tag in (f"{M_NS}oMath", f"{M_NS}oMathPara"):
                parts.append(_extract_math_text(child))
            elif tag in (f"{W_NS}hyperlink", f"{W_NS}smartTag", f"{W_NS}sdt", f"{W_NS}sdtContent"):
                walk(child)

    walk(p_elem)
    return "".join(parts).strip()


def _detect_heading_level(text: str, style_name: str, p_index: int) -> int:
    sn = style_name.lower()
    if sn in ("title", "标题"):
        return 1
    m_style = re.search(r"(?:heading|标题)\s*(\d)", sn)
    if m_style:
        return min(int(m_style.group(1)) + 1, 4)

    if p_index == 1 and len(text) <= 100 and not text.endswith(("。", ".")):
        return 1
    if len(text) <= 65 and not text.endswith(("。", ".", "：", ":")):
        if re.match(r"^(?:\d+\s+\S+|附录\s*[A-Z]\b.*|Appendix\s+[A-Z]\b.*|参考文献|References)$", text, re.I):
            return 2
        if re.match(r"^(?:\d+\.\d+|[A-Z]\.\d+)\s+\S+", text):
            return 3
        if re.match(r"^\d+\.\d+\.\d+\s+\S+", text):
            return 4
    return 0


def _format_md_table(rows: list[list[str]], tbl_index: int) -> list[str]:
    if not rows:
        return []
    if len(rows) == 1 and len(rows[0]) == 1:
        cell = rows[0][0].strip()
        if any(k in cell for k in ("此处插入", "Insert Fig", "FIGURE")):
            return [f"> *[Figure Box T{tbl_index:02d}]* {cell}", ""]
    if len(rows) == 1 and len(rows[0]) == 2:
        left, right = rows[0][0].strip(), rows[0][1].strip()
        if re.match(r"^[\(（](?:[A-Z]\.)?\d+[a-z]?[\)）]$", right):
            return [f"> **Eq {right}**: `{left}`", ""]

    col_n = max(len(r) for r in rows)
    norm_rows = [
        [c.replace("|", r"\|").replace("\n", " ").strip() for c in (r + [""] * (col_n - len(r)))]
        for r in rows
    ]
    out = [
        f"<!-- Table T{tbl_index:02d} -->",
        "| " + " | ".join(norm_rows[0]) + " |",
        "| " + " | ".join(["---"] * col_n) + " |",
    ]
    for r in norm_rows[1:]:
        out.append("| " + " | ".join(r) + " |")
    out.append("")
    return out


def _parse_docx_to_blocks(docx_path: Path) -> tuple[list[tuple[str, Any]], str]:
    blocks: list[tuple[str, Any]] = []
    if HAS_PYTHON_DOCX:
        doc = python_docx.Document(str(docx_path))
        style_map = {s.style_id: (s.name or s.style_id) for s in doc.styles}
        children = list(doc.element.body)
        engine = f"python-docx {python_docx.__version__}"
    else:
        with zipfile.ZipFile(docx_path, "r") as z:
            root = ET.fromstring(z.read("word/document.xml"))
            style_map = {}
            if "word/styles.xml" in z.namelist():
                sroot = ET.fromstring(z.read("word/styles.xml"))
                for s in sroot.findall(f".//{W_NS}style"):
                    sid = s.attrib.get(f"{W_NS}styleId", "")
                    nm = s.find(f"{W_NS}name")
                    style_map[sid] = nm.attrib.get(f"{W_NS}val", sid) if nm is not None else sid
        body = root.find(f"{W_NS}body")
        if body is None:
            fail(f"Malformed docx (missing w:body): {docx_path}")
        children = list(body)
        engine = "stdlib-ooxml (python-docx fallback)"

    for child in children:
        if child.tag == f"{W_NS}p":
            txt = _extract_docx_para_text(child)
            if not txt:
                continue
            ps = child.find(f"{W_NS}pPr/{W_NS}pStyle")
            sid = ps.attrib.get(f"{W_NS}val", "Normal") if ps is not None else "Normal"
            blocks.append(("p", (txt, style_map.get(sid, sid), None)))
        elif child.tag == f"{W_NS}tbl":
            rows: list[list[str]] = []
            for tr in child.findall(f"{W_NS}tr"):
                row_cells: list[str] = []
                for tc in tr.findall(f"{W_NS}tc"):
                    c_paras = [_extract_docx_para_text(cp) for cp in tc.findall(f".//{W_NS}p")]
                    c_paras = [x for x in c_paras if x]
                    row_cells.append(" / ".join(c_paras))
                if any(row_cells):
                    rows.append(row_cells)
            if rows:
                blocks.append(("tbl", rows))
    return blocks, engine


def _strip_tex_comments(text: str) -> str:
    cleaned = []
    for ln in text.splitlines():
        # remove unescaped % comments
        ln2 = re.sub(r"(?<!\\)%.*$", "", ln)
        cleaned.append(ln2)
    return "\n".join(cleaned)


def _expand_tex_inputs(tex_path: Path, base_dir: Path, stack: list[Path]) -> str:
    resolved = tex_path.resolve()
    if resolved in stack:
        chain = " -> ".join(p.name for p in stack + [resolved])
        fail(f"Circular \\input/\\include detected in LaTeX source: {chain}")
    if not resolved.is_file():
        fail(f"Missing LaTeX input file referenced by manuscript: {tex_path}")

    raw = _strip_tex_comments(resolved.read_text(encoding="utf-8"))
    new_stack = stack + [resolved]

    def repl(m: re.Match[str]) -> str:
        rel = m.group(1).strip()
        cand = resolved.parent / rel
        if not cand.is_file() and cand.suffix != ".tex":
            cand = resolved.parent / f"{rel}.tex"
        if not cand.is_file():
            cand = base_dir / rel
            if not cand.is_file() and cand.suffix != ".tex":
                cand = base_dir / f"{rel}.tex"
        return "\n" + _expand_tex_inputs(cand, base_dir, new_stack) + "\n"

    return re.sub(r"\\(?:input|include)\{([^}]+)\}", repl, raw)


def _clean_tex_inline(text: str) -> str:
    s = text.strip()
    s = re.sub(r"\\(?:textbf|textit|emph|textrm|mathrm|text)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _parse_tex_tabular(body: str) -> list[list[str]]:
    b = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|cline\{[^}]*\})", "", body)
    raw_rows = [r.strip() for r in re.split(r"\\\\", b) if r.strip()]
    rows: list[list[str]] = []
    for rr in raw_rows:
        cells = [_clean_tex_inline(c) for c in re.split(r"(?<!\\)&", rr)]
        if any(cells):
            rows.append(cells)
    return rows


def _parse_tex_to_blocks(tex_path: Path) -> tuple[list[tuple[str, Any]], str]:
    full = _expand_tex_inputs(tex_path, tex_path.parent, [])
    blocks: list[tuple[str, Any]] = []

    m_title = re.search(r"\\title(?:\[[^\]]*\])?\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", full)
    if m_title:
        blocks.append(("p", (_clean_tex_inline(m_title.group(1)), "Title", 1)))

    m_doc = re.search(r"\\begin\{document\}(.*)\\end\{document\}", full, re.S)
    body = m_doc.group(1) if m_doc else full
    body = re.sub(r"\\maketitle\b", "", body)

    # Tokenize structured LaTeX environments and section commands in order
    token_pat = re.compile(
        r"(\\begin\{(?:equation\*?|align\*?|gather\*?)\}.*?\\end\{(?:equation\*?|align\*?|gather\*?)\}"
        r"|\\\[.*?\\\]"
        r"|\\begin\{tabular\}\{[^}]*\}.*?\\end\{tabular\}"
        r"|\\(?:section|subsection|subsubsection)\*?\{[^{}]*\}"
        r"|\\caption(?:\[[^\]]*\])?\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})",
        re.S,
    )

    eq_idx = 0

    def emit_prose(chunk: str) -> None:
        c = re.sub(r"\\(?:begin|end)\{(?:abstract|figure\*?|table\*?|center|itemize|enumerate)\}(?:\[[^\]]*\])?", "\n\n", chunk)
        c = re.sub(r"\\(?:centering|includegraphics(?:\[[^\]]*\])?\{[^}]*\}|bibliographystyle\{[^}]*\}|bibliography\{[^}]*\})", "", c)
        for para in re.split(r"\n\s*\n+", c):
            p = _clean_tex_inline(para)
            if p and not re.match(r"^\\[a-zA-Z]+$", p):
                blocks.append(("p", (p, "Normal", 0)))

    pos = 0
    for m in token_pat.finditer(body):
        if m.start() > pos:
            emit_prose(body[pos:m.start()])
        tok = m.group(0)
        if tok.startswith("\\section"):
            ht = _clean_tex_inline(re.sub(r"^\\section\*?\{(.*)\}$", r"\1", tok, flags=re.S))
            blocks.append(("p", (ht, "Heading 1", 2)))
        elif tok.startswith("\\subsection"):
            ht = _clean_tex_inline(re.sub(r"^\\subsection\*?\{(.*)\}$", r"\1", tok, flags=re.S))
            blocks.append(("p", (ht, "Heading 2", 3)))
        elif tok.startswith("\\subsubsection"):
            ht = _clean_tex_inline(re.sub(r"^\\subsubsection\*?\{(.*)\}$", r"\1", tok, flags=re.S))
            blocks.append(("p", (ht, "Heading 3", 4)))
        elif tok.startswith("\\caption"):
            cap = _clean_tex_inline(re.sub(r"^\\caption(?:\[[^\]]*\])?\{(.*)\}$", r"\1", tok, flags=re.S))
            blocks.append(("p", (f"[Caption] {cap}", "Normal", 0)))
        elif tok.startswith("\\begin{tabular}"):
            inner = re.sub(r"^\\begin\{tabular\}\{[^}]*\}(.*)\\end\{tabular\}$", r"\1", tok, flags=re.S)
            rows = _parse_tex_tabular(inner)
            if rows:
                blocks.append(("tbl", rows))
        else:
            eq_idx += 1
            eq_inner = re.sub(r"^\\begin\{[^}]+\}|\\end\{[^}]+\}$|^\\\[|\\\]$", "", tok).strip()
            eq_inner = re.sub(r"\\label\{[^}]*\}", "", eq_inner).strip()
            eq_inner = re.sub(r"\s+", " ", eq_inner)
            blocks.append(("eq", (f"(E{eq_idx})", eq_inner)))
        pos = m.end()
    if pos < len(body):
        emit_prose(body[pos:])

    return blocks, "stdlib-latex"


def _parse_md_to_blocks(md_path: Path) -> tuple[list[tuple[str, Any]], str]:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    blocks: list[tuple[str, Any]] = []
    i = 0
    n = len(lines)
    para_buf: list[str] = []

    def flush_para() -> None:
        nonlocal para_buf
        if para_buf:
            joined = " ".join(x.strip() for x in para_buf if x.strip()).strip()
            joined = re.sub(r"^\[P\d+\]\s*", "", joined)
            if joined:
                blocks.append(("p", (joined, "Normal", 0)))
            para_buf = []

    while i < n:
        ln = lines[i]
        stripped = ln.strip()
        if not stripped:
            flush_para()
            i += 1
            continue
        if stripped.startswith("```"):
            flush_para()
            fence = [ln]
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                fence.append(lines[i])
                i += 1
            if i < n:
                fence.append(lines[i])
                i += 1
            blocks.append(("raw", "\n".join(fence)))
            continue
        m_h = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m_h:
            flush_para()
            lvl = len(m_h.group(1))
            htxt = re.sub(r"^\[P\d+\]\s*", "", m_h.group(2).strip())
            blocks.append(("p", (htxt, f"Heading {lvl}", lvl)))
            i += 1
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            flush_para()
            t_rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                row_str = lines[i].strip().strip("|")
                cells = [c.strip() for c in row_str.split("|")]
                # skip separator row | --- | --- |
                if not all(re.match(r"^:?-{2,}:?$", c.replace(" ", "")) for c in cells if c):
                    t_rows.append(cells)
                i += 1
            if t_rows:
                blocks.append(("tbl", t_rows))
            continue
        para_buf.append(stripped)
        i += 1
    flush_para()
    return blocks, "stdlib-markdown"


def cmd_sync_mirror(args: argparse.Namespace) -> None:
    ws = Path(args.workspace).resolve()
    src_path, fmt = discover_active_manuscript(ws, args.main_tex)

    if fmt == "docx":
        blocks, engine = _parse_docx_to_blocks(src_path)
    elif fmt == "tex":
        blocks, engine = _parse_tex_to_blocks(src_path)
    elif fmt == "md":
        blocks, engine = _parse_md_to_blocks(src_path)
    else:
        fail(f"Unsupported format: {fmt}")

    body_lines: list[str] = []
    toc_entries: list[tuple[int, str, str]] = []
    p_cnt = 0
    t_cnt = 0
    data_t_cnt = 0

    for kind, payload in blocks:
        if kind == "p":
            txt, style_name, forced_lvl = payload
            p_cnt += 1
            pid = f"[P{p_cnt:03d}]"
            lvl = forced_lvl if forced_lvl is not None else _detect_heading_level(txt, style_name, p_cnt)
            if lvl > 0:
                body_lines.append(f"{'#' * lvl} {pid} {txt}")
                body_lines.append("")
                toc_entries.append((lvl, pid, txt))
            else:
                body_lines.append(f"{pid} {txt}")
                body_lines.append("")
        elif kind == "tbl":
            t_cnt += 1
            if len(payload) >= 2:
                data_t_cnt += 1
            body_lines.extend(_format_md_table(payload, t_cnt))
        elif kind == "eq":
            label, formula = payload
            body_lines.append(f"> **Eq {label}**: `{formula}`")
            body_lines.append("")
        elif kind == "raw":
            body_lines.append(payload)
            body_lines.append("")

    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    size_bytes = src_path.stat().st_size
    mirror_path = Path(args.output).resolve() if args.output else (ws / "00_AGY_Memory" / "03_MANUSCRIPT_MIRROR.md")

    header = [
        "<!-- READ-ONLY MIRROR: DO NOT EDIT THIS FILE DIRECTLY -->",
        f"# Read-Only Manuscript Mirror (`{src_path.name}`)",
        "",
        "> **READ-ONLY MIRROR — DO NOT EDIT DIRECTLY**: Auto-generated by `paper_ops.py sync-mirror`. "
        "Make approved changes only in `01_Manuscript_Active/` and re-run `sync-mirror`.",
        f"> - **Source Active Manuscript**: `01_Manuscript_Active/{src_path.name}` ({size_bytes:,} bytes, format: `{fmt}`)",
        f"> - **Generated At**: {now_str}",
        f"> - **Parser Engine**: {engine}",
        f"> - **Stats**: `{p_cnt}` numbered paragraphs (`[P001]`–`[P{p_cnt:03d}]`) | `{data_t_cnt}` data tables (`{t_cnt}` total table blocks)",
        "",
        "## Section & Paragraph Anchor TOC (Local Read Navigation)",
        "",
    ]
    for lvl, pid, htxt in toc_entries:
        indent = "  " * max(0, lvl - 2) if lvl >= 2 else ""
        header.append(f"{indent}- `{pid}` {htxt}")
    header.extend(["", "---", ""])

    mirror_path.parent.mkdir(parents=True, exist_ok=True)
    mirror_path.write_text("\n".join(header + body_lines).rstrip() + "\n", encoding="utf-8")

    print(f"[OK] Mirror synced: {mirror_path}")
    print(f"     Source : {src_path.name} ({fmt}, {size_bytes:,} B) via {engine}")
    print(f"     Counts : paragraphs={p_cnt}, data_tables={data_t_cnt}, total_tables={t_cnt}")


# =============================================================================
# 3. Subcommand: build-diff (Verified Red-Black Word Generator)
# =============================================================================
TOKEN_RE = re.compile(r"(~~.*?~~|\+\+.*?\+\+|\*\*.*?\*\*|\^\{[^}]+\}|_\{[^}]+\})")


def _reconstruct_from_diff(diff_text: str, mode: str) -> str:
    out: list[str] = []
    pos = 0
    for m in TOKEN_RE.finditer(diff_text):
        if m.start() > pos:
            out.append(diff_text[pos:m.start()])
        tok = m.group(0)
        if tok.startswith("~~") and tok.endswith("~~"):
            if mode == "old":
                out.append(tok[2:-2])
        elif tok.startswith("++") and tok.endswith("++"):
            if mode == "new":
                out.append(tok[2:-2])
        elif tok.startswith("**") and tok.endswith("**"):
            out.append(tok[2:-2])
        else:
            out.append(tok)
        pos = m.end()
    if pos < len(diff_text):
        out.append(diff_text[pos:])
    res = "".join(out)
    if "~~" in res or "++" in res:
        fail(f"Unbalanced diff markup detected in: {diff_text[:120]!r}")
    return res


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _make_rpr(
    color: str | None = None,
    bold: bool = False,
    strike: bool = False,
    underline: bool = False,
    size_half_pt: int = 20,
    vert_align: str | None = None,
    font_cn: str = "Microsoft YaHei",
    font_en: str = "Calibri",
) -> str:
    parts = [f'<w:rFonts w:ascii="{font_en}" w:hAnsi="{font_en}" w:eastAsia="{font_cn}" w:cs="{font_en}"/>']
    if bold:
        parts.append("<w:b/><w:bCs/>")
    if strike:
        parts.append("<w:strike/>")
    if underline:
        parts.append('<w:u w:val="single"/>')
    if color:
        parts.append(f'<w:color w:val="{color}"/>')
    parts.append(f'<w:sz w:val="{size_half_pt}"/><w:szCs w:val="{size_half_pt}"/>')
    if vert_align:
        parts.append(f'<w:vertAlign w:val="{vert_align}"/>')
    return "<w:rPr>" + "".join(parts) + "</w:rPr>"


def _parse_rich_runs(text: str, base_color: str = "1F2937", base_bold: bool = False, size_half_pt: int = 20) -> str:
    out: list[str] = []

    def emit(s: str, color: str, bold: bool, strike: bool, underline: bool) -> None:
        if not s:
            return
        for st in re.split(r"(\^\{[^}]+\}|_\{[^}]+\})", s):
            if not st:
                continue
            if st.startswith("^{") and st.endswith("}"):
                rpr = _make_rpr(color, bold, strike, underline, size_half_pt, "superscript")
                out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{escape(st[2:-1])}</w:t></w:r>')
            elif st.startswith("_{") and st.endswith("}"):
                rpr = _make_rpr(color, bold, strike, underline, size_half_pt, "subscript")
                out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{escape(st[2:-1])}</w:t></w:r>')
            else:
                rpr = _make_rpr(color, bold, strike, underline, size_half_pt, None)
                out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{escape(st)}</w:t></w:r>')

    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            emit(text[pos:m.start()], base_color, base_bold, False, False)
        tok = m.group(0)
        if tok.startswith("~~") and tok.endswith("~~"):
            emit(tok[2:-2], "DC2626", False, True, False)
        elif tok.startswith("++") and tok.endswith("++"):
            emit(tok[2:-2], "DC2626", True, False, True)
        elif tok.startswith("**") and tok.endswith("**"):
            emit(tok[2:-2], base_color, True, False, False)
        else:
            emit(tok, base_color, base_bold, False, False)
        pos = m.end()
    if pos < len(text):
        emit(text[pos:], base_color, base_bold, False, False)
    return "".join(out)


def _p_xml(
    text: str,
    color: str = "1F2937",
    bold: bool = False,
    size_half_pt: int = 20,
    before: int = 35,
    after: int = 65,
    line: int = 270,
    align: str = "left",
    keep_next: bool = False,
) -> str:
    ppr = [f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>']
    if align != "left":
        ppr.append(f'<w:jc w:val="{align}"/>')
    if keep_next:
        ppr.append("<w:keepNext/>")
    return f"<w:p><w:pPr>{''.join(ppr)}</w:pPr>{_parse_rich_runs(text, color, bold, size_half_pt)}</w:p>"


def _multi_p_xml(text: str, color: str = "1F2937", bold: bool = False, size_half_pt: int = 18) -> str:
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if not lines:
        return _p_xml("", color, bold, size_half_pt, before=20, after=30, line=255)
    return "".join(_p_xml(ln, color, bold, size_half_pt, before=20, after=35, line=255) for ln in lines)


def _h1_xml(title: str) -> str:
    return (
        '<w:p><w:pPr><w:spacing w:before="220" w:after="90" w:line="290" w:lineRule="auto"/><w:keepNext/>'
        '<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="4" w:color="1B365D"/></w:pBdr></w:pPr>'
        + _parse_rich_runs(title, "1B365D", True, 25)
        + "</w:p>"
    )


def _banner_box(title: str, paragraphs: list[str]) -> str:
    inner = [_p_xml(title, "1E40AF", True, 20, before=25, after=40)]
    for para in paragraphs:
        inner.append(_p_xml(para, "1F2937", False, 18, before=18, after=40, line=255))
    return (
        '<w:tbl><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="1E40AF"/>'
        '<w:left w:val="single" w:sz="24" w:space="0" w:color="1E40AF"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="1E40AF"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="1E40AF"/>'
        '</w:tblBorders><w:tblCellMar><w:top w:w="85" w:type="dxa"/><w:left w:w="145" w:type="dxa"/>'
        '<w:bottom w:w="85" w:type="dxa"/><w:right w:w="125" w:type="dxa"/></w:tblCellMar></w:tblPr>'
        '<w:tblGrid><w:gridCol w:w="9638"/></w:tblGrid><w:tr><w:tc>'
        '<w:tcPr><w:tcW w:w="9638" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="EFF6FF"/></w:tcPr>'
        + "".join(inner)
        + '</w:tc></w:tr></w:tbl><w:p><w:pPr><w:spacing w:before="0" w:after="60"/></w:pPr></w:p>'
    )


def _simple_table(headers: list[str], rows: list[list[str]], col_widths: list[int]) -> str:
    if sum(col_widths) != 9638:
        scale = 9638 / sum(col_widths)
        col_widths = [int(round(w * scale)) for w in col_widths]
        col_widths[-1] += 9638 - sum(col_widths)
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths)
    trs = []
    h_cells = [
        f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="1B365D"/></w:tcPr>'
        + _p_xml(txt, "FFFFFF", True, 17, before=22, after=22, line=235)
        + "</w:tc>"
        for txt, w in zip(headers, col_widths)
    ]
    trs.append(f'<w:tr><w:trPr><w:tblHeader/></w:trPr>{"".join(h_cells)}</w:tr>')
    for idx, r in enumerate(rows):
        fill = "FFFFFF" if idx % 2 == 0 else "F8FAFC"
        r_cells = [
            f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="{fill}"/></w:tcPr>'
            + _multi_p_xml(txt, "1F2937", False, 17)
            + "</w:tc>"
            for txt, w in zip(r, col_widths)
        ]
        trs.append(f'<w:tr><w:trPr><w:cantSplit/></w:trPr>{"".join(r_cells)}</w:tr>')
    return (
        '<w:tbl><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="1B365D"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="1B365D"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        '</w:tblBorders><w:tblCellMar><w:top w:w="55" w:type="dxa"/><w:left w:w="85" w:type="dxa"/>'
        '<w:bottom w:w="55" w:type="dxa"/><w:right w:w="85" w:type="dxa"/></w:tblCellMar></w:tblPr>'
        f'<w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>'
        '<w:p><w:pPr><w:spacing w:before="0" w:after="65"/></w:pPr></w:p>'
    )


def _diff_card_xml(card: dict[str, Any]) -> str:
    col1, col2 = 1780, 7858
    badge = card.get("badge_color", "991B1B")
    title = f"{card['id']} ｜ {card['location']} ｜ {card.get('change_type', 'Revision')}"
    trs = [
        '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
        f'<w:tc><w:tcPr><w:tcW w:w="9638" w:type="dxa"/><w:gridSpan w:val="2"/><w:shd w:val="clear" w:color="auto" w:fill="{badge}"/></w:tcPr>'
        + _p_xml(title, "FFFFFF", True, 18, before=26, after=26, line=235)
        + "</w:tc></w:tr>",
        '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
        f'<w:tc><w:tcPr><w:tcW w:w="{col1}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="F8FAFC"/></w:tcPr>'
        + _p_xml("Red-Black Diff", "1B365D", True, 17, before=22, after=22)
        + "</w:tc>"
        f'<w:tc><w:tcPr><w:tcW w:w="{col2}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="FFFFFF"/></w:tcPr>'
        + _multi_p_xml(card["diff"], "1F2937", False, 18)
        + "</w:tc></w:tr>",
    ]
    if card.get("clean") is not None:
        trs.append(
            '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
            f'<w:tc><w:tcPr><w:tcW w:w="{col1}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="F0FDF4"/></w:tcPr>'
            + _multi_p_xml("Clean Target\n(Copy-Ready)", "166534", True, 17)
            + "</w:tc>"
            f'<w:tc><w:tcPr><w:tcW w:w="{col2}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="F0FDF4"/></w:tcPr>'
            + _multi_p_xml(card["clean"], "14532D", False, 18)
            + "</w:tc></w:tr>"
        )
    if card.get("note"):
        trs.append(
            '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
            f'<w:tc><w:tcPr><w:tcW w:w="{col1}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="FFFBEB"/></w:tcPr>'
            + _p_xml("Notes & Anchor", "92400E", True, 17, before=20, after=20)
            + "</w:tc>"
            f'<w:tc><w:tcPr><w:tcW w:w="{col2}" w:type="dxa"/><w:shd w:val="clear" w:color="auto" w:fill="FFFBEB"/></w:tcPr>'
            + _multi_p_xml(card["note"], "78350F", False, 17)
            + "</w:tc></w:tr>"
        )
    return (
        '<w:tbl><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>'
        f'<w:top w:val="single" w:sz="8" w:space="0" w:color="{badge}"/>'
        f'<w:left w:val="single" w:sz="8" w:space="0" w:color="{badge}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{badge}"/>'
        f'<w:right w:val="single" w:sz="8" w:space="0" w:color="{badge}"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '</w:tblBorders><w:tblCellMar><w:top w:w="55" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
        '<w:bottom w:w="55" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="{col1}"/><w:gridCol w:w="{col2}"/></w:tblGrid>{"".join(trs)}</w:tbl>'
        '<w:p><w:pPr><w:spacing w:before="0" w:after="65"/></w:pPr></w:p>'
    )


def _write_docx_zip(body_elements: list[str], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>'
        "</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Microsoft YaHei" w:cs="Calibri"/>'
        '<w:sz w:val="20"/><w:szCs w:val="20"/>'
        "</w:rPr></w:rPrDefault></w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
        "</w:styles>"
    )
    settings_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>'
        "</w:settings>"
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n<w:body>\n'
        + "\n".join(body_elements)
        + '\n<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="720" w:footer="720" w:gutter="0"/>'
        "</w:sectPr>\n</w:body>\n</w:document>"
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        z.writestr("word/styles.xml", styles_xml)
        z.writestr("word/settings.xml", settings_xml)
        z.writestr("word/document.xml", document_xml)


def cmd_build_diff(args: argparse.Namespace) -> None:
    in_path = Path(args.input).resolve()
    if not in_path.is_file():
        fail(f"Input cards JSON not found: {in_path}")
    spec = json.loads(in_path.read_text(encoding="utf-8"))
    cards = spec.get("cards", [])
    if not cards:
        fail("Input JSON contains zero cards.")

    mirror_norm = ""
    if args.source_mirror:
        mp = Path(args.source_mirror).resolve()
        if not mp.is_file():
            fail(f"--source-mirror file not found: {mp}")
        mirror_norm = _norm_ws(mp.read_text(encoding="utf-8"))

    ban_words = [w.strip() for w in (args.ban_words or "").split(",") if w.strip()]

    # Strict validation BEFORE writing any docx
    for c in cards:
        cid = c.get("id", "<missing-id>")
        diff = c.get("diff", "")
        clean = c.get("clean")
        _reconstruct_from_diff(diff, "old")
        cleaned_diff = re.sub(r"\*\*［[^］]+］\*\*|\*\*\[[^\]]+\]\*\*", "", diff)
        recon_new = _reconstruct_from_diff(cleaned_diff, "new")
        if clean is not None:
            if _norm_ws(recon_new) != _norm_ws(clean) and _norm_ws(recon_new.replace("\n", "")) != _norm_ws(clean.replace("\n", "")):
                fail(f"[{cid}] Reconstructed new text does not match clean text:\n  RECON: {recon_new}\n  CLEAN: {clean}")
            if args.forbid_cn_semicolon and "；" in clean:
                fail(f"[{cid}] Forbidden Chinese semicolon '；' found in clean text: {clean[:120]}")
            for bw in ban_words:
                if bw in clean:
                    fail(f"[{cid}] Banned word {bw!r} found in clean text: {clean[:120]}")
            if mirror_norm:
                for seg in [s.strip() for s in clean.split("\n") if s.strip()]:
                    if _norm_ws(seg) not in mirror_norm:
                        fail(f"[{cid}] Clean segment not found verbatim in --source-mirror: {seg[:120]!r}")

    el: list[str] = [
        _p_xml(spec.get("title", "Red-Black Replacement Checklist"), "1B365D", True, 28, before=30, after=45, align="center"),
        _p_xml(spec.get("subtitle", ""), "475569", False, 19, before=0, after=110, align="center"),
    ]
    if spec.get("scope_notes"):
        el.append(_banner_box("Scope & Legend", spec["scope_notes"]))

    el.append(_h1_xml(f"Summary Table ({len(cards)} Revision Items)"))
    summary_rows = [[c["id"], c["location"], c.get("change_type", ""), c.get("summary", "")] for c in cards]
    el.append(_simple_table(["ID", "Location", "Type", "Summary"], summary_rows, [1100, 2600, 1500, 4438]))

    el.append(_h1_xml("Red-Black Replacement Cards"))
    for c in cards:
        el.append(_diff_card_xml(c))

    for tbl in spec.get("appendix_tables", []):
        el.append(_h1_xml(tbl.get("title", "Appendix Table")))
        el.append(_simple_table(tbl["headers"], tbl["rows"], tbl.get("col_widths", [2409] * len(tbl["headers"]))))

    out_path = Path(args.output).resolve()
    _write_docx_zip(el, out_path)

    # Validate output OOXML well-formedness & zero leftover markup
    with zipfile.ZipFile(out_path, "r") as z:
        for name in z.namelist():
            if name.endswith((".xml", ".rels")):
                ET.fromstring(z.read(name))
        root = ET.fromstring(z.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for idx, p in enumerate(root.findall(".//w:p", ns)):
        txt = "".join(t.text or "" for t in p.findall(".//w:t", ns))
        for bad_tok in ("~~", "++", "**", "_{", "^{"):
            if bad_tok in txt:
                fail(f"Post-build validation failed: leftover {bad_tok!r} in paragraph {idx}: {txt[:100]}")

    print(f"[OK] Built verified red-black docx: {out_path} ({out_path.stat().st_size:,} bytes, {len(cards)} cards)")


# =============================================================================
# 4. Subcommand: handoff
# =============================================================================
def cmd_handoff(args: argparse.Namespace) -> None:
    ws = Path(args.workspace).resolve()
    mem_dir = ws / "00_AGY_Memory"
    const_path = mem_dir / "00_CONSTITUTION.md"
    handoff_path = mem_dir / "01_HANDOFF.md"
    hist_dir = ws / "99_Archive" / "Handoff_History"

    if not const_path.is_file():
        fail(f"Missing constitution file: {const_path}")
    const_lines = len(const_path.read_text(encoding="utf-8").splitlines())
    if const_lines > args.max_constitution_lines:
        fail(f"00_CONSTITUTION.md exceeds limit: {const_lines} > {args.max_constitution_lines} lines")

    archived_to: str | None = None
    if handoff_path.is_file():
        hist_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M")
        cand = hist_dir / f"HANDOFF_{stamp}.md"
        seq = 1
        while cand.exists():
            cand = hist_dir / f"HANDOFF_{stamp}_{seq:02d}.md"
            seq += 1
        shutil.copy2(handoff_path, cand)
        archived_to = str(cand)

    active_handoff_lines = 0
    if args.new_handoff:
        new_src = Path(args.new_handoff).resolve()
        if not new_src.is_file():
            fail(f"--new-handoff file not found: {new_src}")
        new_text = new_src.read_text(encoding="utf-8")
        active_handoff_lines = len(new_text.splitlines())
        if active_handoff_lines > args.max_handoff_lines:
            fail(f"New handoff exceeds limit: {active_handoff_lines} > {args.max_handoff_lines} lines")
        handoff_path.write_text(new_text, encoding="utf-8")
    elif handoff_path.is_file():
        active_handoff_lines = len(handoff_path.read_text(encoding="utf-8").splitlines())
        if active_handoff_lines > args.max_handoff_lines:
            fail(f"Current 01_HANDOFF.md exceeds limit: {active_handoff_lines} > {args.max_handoff_lines} lines")

    report = {
        "command": "handoff",
        "workspace": str(ws),
        "archived_previous_handoff": archived_to,
        "constitution_lines": const_lines,
        "handoff_lines": active_handoff_lines,
        "limits": {
            "max_constitution_lines": args.max_constitution_lines,
            "max_handoff_lines": args.max_handoff_lines,
        },
    }
    write_json_if_requested(args.output, report)
    print(
        f"[OK] Handoff verified (constitution={const_lines}/{args.max_constitution_lines} lines, "
        f"handoff={active_handoff_lines}/{args.max_handoff_lines} lines)"
    )
    if archived_to:
        print(f"     Archived old handoff -> {archived_to}")


# =============================================================================
# 5. Subcommand: audit
# =============================================================================
def cmd_audit(args: argparse.Namespace) -> None:
    ws = Path(args.workspace).resolve()
    if not ws.is_dir():
        fail(f"Workspace directory not found: {ws}")

    errors: list[str] = []
    warnings: list[str] = []
    details: dict[str, Any] = {}

    # 1. Root zero-pollution & visible dirs
    root_files = sorted(p.name for p in ws.iterdir() if p.is_file())
    root_visible_dirs = sorted(p.name for p in ws.iterdir() if p.is_dir() and not p.name.startswith("."))
    if root_files:
        errors.append(f"Root zero-pollution violated; loose files at root: {root_files}")
    extra_dirs = [d for d in root_visible_dirs if d not in STANDARD_VISIBLE_DIRS]
    missing_dirs = [d for d in STANDARD_VISIBLE_DIRS if d not in root_visible_dirs]
    if extra_dirs:
        errors.append(f"Non-standard visible directories at root: {extra_dirs}")
    if missing_dirs:
        errors.append(f"Missing standard directories at root: {missing_dirs}")
    details["root_files"] = root_files
    details["root_visible_dirs"] = root_visible_dirs

    # 2. Word lock files anywhere
    locks = sorted(str(p.relative_to(ws)) for p in ws.rglob("~$*.docx"))
    if locks:
        errors.append(f"Detected Word lock file(s): {locks}")
    details["lock_files"] = locks

    # 3. Single active manuscript check
    active_ms: Path | None = None
    try:
        active_ms, fmt = discover_active_manuscript(ws, args.main_tex)
        details["active_manuscript"] = {"file": active_ms.name, "format": fmt, "bytes": active_ms.stat().st_size}
    except SystemExit:
        errors.append("Single active manuscript validation failed inside 01_Manuscript_Active/.")
        details["active_manuscript"] = None

    # 4. Line budgets for 00_CONSTITUTION.md & 01_HANDOFF.md
    for rel, limit in [
        ("00_AGY_Memory/00_CONSTITUTION.md", args.max_constitution_lines),
        ("00_AGY_Memory/01_HANDOFF.md", args.max_handoff_lines),
    ]:
        fp = ws / rel
        if not fp.is_file():
            errors.append(f"Missing required memory file: {rel}")
        else:
            cnt = len(fp.read_text(encoding="utf-8").splitlines())
            details[rel] = {"lines": cnt, "limit": limit}
            if cnt > limit:
                errors.append(f"{rel} exceeds line limit ({cnt} > {limit})")

    # 5. Ledger 8-column Markdown table check
    ledger_path = ws / "00_AGY_Memory" / "02_REVISION_LEDGER.md"
    if not ledger_path.is_file():
        errors.append("Missing 00_AGY_Memory/02_REVISION_LEDGER.md")
    else:
        tbl_lines = [ln.strip() for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("|")]
        col_sets = sorted({ln.count("|") - 1 for ln in tbl_lines})
        details["ledger"] = {"table_lines": len(tbl_lines), "column_counts": col_sets}
        if len(tbl_lines) < 2 or col_sets != [8]:
            errors.append(f"02_REVISION_LEDGER.md must contain a valid 8-column Markdown table (found columns={col_sets})")

    # 6. Mirror freshness & optional style scan
    mirror_path = ws / "00_AGY_Memory" / "03_MANUSCRIPT_MIRROR.md"
    if not mirror_path.is_file():
        warnings.append("00_AGY_Memory/03_MANUSCRIPT_MIRROR.md does not exist yet; run sync-mirror.")
    else:
        if active_ms is not None and mirror_path.stat().st_mtime < active_ms.stat().st_mtime:
            warnings.append("03_MANUSCRIPT_MIRROR.md is older than active manuscript; run sync-mirror to refresh.")
        mlines = mirror_path.read_text(encoding="utf-8").splitlines()
        # scan body after first '---' separator
        start = 0
        for idx, ln in enumerate(mlines):
            if ln.strip() == "---":
                start = idx + 1
                break
        body_lines = mlines[start:]
        if args.forbid_cn_semicolon:
            semi_hits = [idx + start + 1 for idx, ln in enumerate(body_lines) if "；" in ln]
            details["mirror_cn_semicolon_lines"] = semi_hits
            if semi_hits:
                errors.append(f"Forbidden Chinese semicolon '；' found in mirror body at lines: {semi_hits[:10]}")
        ban_words = [w.strip() for w in (args.ban_words or "").split(",") if w.strip()]
        if ban_words:
            ban_hits = [
                {"line": idx + start + 1, "word": bw}
                for idx, ln in enumerate(body_lines)
                for bw in ban_words
                if bw in ln
            ]
            details["mirror_banned_word_hits"] = ban_hits
            if ban_hits:
                errors.append(f"Banned word hits in mirror body: {ban_hits[:10]}")

    report = {
        "command": "audit",
        "workspace": str(ws),
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "details": details,
    }
    write_json_if_requested(args.output, report)

    status = "PASS" if not errors else "FAIL"
    print(f"[{status}] Audit complete: errors={len(errors)}, warnings={len(warnings)} -> {args.output}")
    for e in errors:
        sys.stderr.write(f"  [FAIL] {e}\n")
    for w in warnings:
        print(f"  [WARN] {w}")
    if errors:
        sys.exit(1)


# =============================================================================
# CLI Entrypoint
# =============================================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="paper_ops.py",
        description="Multi-format (.docx/.tex/.md) academic manuscript revision workflow CLI.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Bootstrap standard 5-dir workspace, rules, and memory templates.")
    p_init.add_argument("--workspace", required=True, help="Target paper workspace directory.")
    p_init.add_argument("--project", required=True, help="Short project identifier (e.g., P2_Combustion).")
    p_init.add_argument("--lang", choices=["cn", "en"], default="cn", help="Primary manuscript language.")
    p_init.add_argument("--format", choices=["docx", "tex", "md"], default="docx", help="Primary manuscript format.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing template files.")
    p_init.add_argument("--output", default=None, help="Optional JSON report path.")
    p_init.set_defaults(func=cmd_init)

    # sync-mirror
    p_sync = sub.add_parser("sync-mirror", help="Generate read-only numbered Markdown mirror from single active manuscript.")
    p_sync.add_argument("--workspace", required=True, help="Target paper workspace directory.")
    p_sync.add_argument("--main-tex", default=None, help="Explicit root .tex filename for multi-file LaTeX projects.")
    p_sync.add_argument("--output", default=None, help="Optional output path (default: 00_AGY_Memory/03_MANUSCRIPT_MIRROR.md).")
    p_sync.set_defaults(func=cmd_sync_mirror)

    # build-diff
    p_diff = sub.add_parser("build-diff", help="Build verified red-black replacement checklist (.docx) from JSON.")
    p_diff.add_argument("--input", required=True, help="Input JSON specification path.")
    p_diff.add_argument("--output", required=True, help="Output .docx file path.")
    p_diff.add_argument("--source-mirror", default=None, help="Optional 03_MANUSCRIPT_MIRROR.md path for verbatim clean check.")
    p_diff.add_argument("--forbid-cn-semicolon", action="store_true", help="Fail if any clean box contains '；'.")
    p_diff.add_argument("--ban-words", default="", help="Comma-separated banned words to reject in clean boxes.")
    p_diff.set_defaults(func=cmd_build_diff)

    # handoff
    p_ho = sub.add_parser("handoff", help="Archive current 01_HANDOFF.md and enforce line caps.")
    p_ho.add_argument("--workspace", required=True, help="Target paper workspace directory.")
    p_ho.add_argument("--new-handoff", default=None, help="Optional new handoff Markdown file to install after cap check.")
    p_ho.add_argument("--max-constitution-lines", type=int, default=150, help="Hard line cap for 00_CONSTITUTION.md.")
    p_ho.add_argument("--max-handoff-lines", type=int, default=80, help="Hard line cap for 01_HANDOFF.md.")
    p_ho.add_argument("--output", default=None, help="Optional JSON report path.")
    p_ho.set_defaults(func=cmd_handoff)

    # audit
    p_aud = sub.add_parser("audit", help="Run full workspace governance and style audit.")
    p_aud.add_argument("--workspace", required=True, help="Target paper workspace directory.")
    p_aud.add_argument("--output", required=True, help="Output JSON audit report path.")
    p_aud.add_argument("--main-tex", default=None, help="Explicit root .tex filename for multi-file LaTeX projects.")
    p_aud.add_argument("--forbid-cn-semicolon", action="store_true", help="Flag '；' in mirror body as an error.")
    p_aud.add_argument("--ban-words", default="", help="Comma-separated banned words to flag in mirror body.")
    p_aud.add_argument("--max-constitution-lines", type=int, default=150, help="Hard line cap for 00_CONSTITUTION.md.")
    p_aud.add_argument("--max-handoff-lines", type=int, default=80, help="Hard line cap for 01_HANDOFF.md.")
    p_aud.set_defaults(func=cmd_audit)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
