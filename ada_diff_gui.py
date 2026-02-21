#!/usr/bin/env python3
"""
Ada File Diff Comparator - GUI Application
===========================================
Double-click this file to run the application.
Compare Ada files between two folders and generate a full HTML change report.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import difflib
import html
import os
import sys
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

# ─────────────────────────────────────────────
# Data Structures
# ─────────────────────────────────────────────

@dataclass
class FileDiff:
    filename: str
    old_path: Optional[str]
    new_path: Optional[str]
    old_lines: list = field(default_factory=list)
    new_lines: list = field(default_factory=list)
    opcodes: list = field(default_factory=list)
    status: str = "modified"

    @property
    def stats(self) -> dict:
        added = deleted = 0
        for tag, i1, i2, j1, j2 in self.opcodes:
            if tag == "insert":
                added += j2 - j1
            elif tag == "delete":
                deleted += i2 - i1
            elif tag == "replace":
                deleted += i2 - i1
                added += j2 - j1
        return {"added": added, "deleted": deleted}

# ─────────────────────────────────────────────
# File Discovery
# ─────────────────────────────────────────────

ADA_EXTENSIONS = {".ada", ".adb", ".ads"}

def discover_files(folder: Path) -> dict:
    result = {}
    if not folder.exists():
        return result
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() in ADA_EXTENSIONS and path.is_file():
            rel = path.relative_to(folder)
            result[str(rel)] = path
    return result

def read_lines(path: Path) -> list:
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            return path.read_text(encoding=enc).splitlines(keepends=True)
        except UnicodeDecodeError:
            continue
    return []

# ─────────────────────────────────────────────
# Diff Engine
# ─────────────────────────────────────────────

def compute_diff(old_lines: list, new_lines: list) -> list:
    sm = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    return sm.get_opcodes()

# ─────────────────────────────────────────────
# Comparison Logic
# ─────────────────────────────────────────────

def compare_folders(old_folder: Path, new_folder: Path) -> list:
    old_files = discover_files(old_folder)
    new_files = discover_files(new_folder)
    all_keys  = sorted(set(old_files) | set(new_files))
    diffs     = []

    for key in all_keys:
        old_path = old_files.get(key)
        new_path = new_files.get(key)
        diff = FileDiff(
            filename=key,
            old_path=str(old_path) if old_path else None,
            new_path=str(new_path) if new_path else None,
        )
        if old_path and new_path:
            diff.old_lines = read_lines(old_path)
            diff.new_lines = read_lines(new_path)
            diff.opcodes   = compute_diff(diff.old_lines, diff.new_lines)
            s = diff.stats
            diff.status = "unchanged" if s["added"] == 0 and s["deleted"] == 0 else "modified"
        elif old_path:
            diff.old_lines = read_lines(old_path)
            diff.status    = "removed"
            diff.opcodes   = [("delete", 0, len(diff.old_lines), 0, 0)]
        else:
            diff.new_lines = read_lines(new_path)
            diff.status    = "added"
            diff.opcodes   = [("insert", 0, 0, 0, len(diff.new_lines))]
        diffs.append(diff)

    return diffs

# ─────────────────────────────────────────────
# HTML Report Builder
# ─────────────────────────────────────────────

def _safe_id(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s)

def _esc(s: str) -> str:
    return html.escape(s)

def _tag_label(tag: str) -> str:
    return {"replace": "Replace", "delete": "Delete", "insert": "Insert"}.get(tag, tag.capitalize())

def _tag_color(tag: str) -> str:
    return {"replace": "#d97706", "delete": "#dc2626", "insert": "#16a34a"}.get(tag, "#6b7280")

def build_change_cards(diff: FileDiff) -> str:
    """Build one card per diff hunk with full old/new code, line numbers, and remark textarea."""
    old_lines = diff.old_lines
    new_lines = diff.new_lines
    cards = []
    change_num = 0

    for tag, i1, i2, j1, j2 in diff.opcodes:
        if tag == "equal":
            continue
        change_num += 1
        uid = _safe_id(f"{diff.filename}_c{change_num}")

        # Gather data
        if tag == "replace":
            old_chunk = old_lines[i1:i2]
            new_chunk = new_lines[j1:j2]
            old_start, new_start = i1 + 1, j1 + 1
        elif tag == "delete":
            old_chunk = old_lines[i1:i2]
            new_chunk = []
            old_start, new_start = i1 + 1, None
        else:  # insert
            old_chunk = []
            new_chunk = new_lines[j1:j2]
            old_start, new_start = None, j1 + 1

        def fmt_code_rows(lines_chunk, start_ln, row_class):
            if not lines_chunk:
                return ""
            rows_html = ""
            for k, line in enumerate(lines_chunk):
                ln_num = start_ln + k
                code   = _esc(line.rstrip("\n\r"))
                rows_html += f'<tr><td class="tln">{ln_num}</td><td class="tcode">{code}</td></tr>'
            return f'<table class="codetable {row_class}">{rows_html}</table>'

        old_html = fmt_code_rows(old_chunk, old_start or 1, "old-table") if old_chunk else ""
        new_html = fmt_code_rows(new_chunk, new_start or 1, "new-table") if new_chunk else ""

        # Determine label strings
        old_ln_label = f"Line {old_start}" + (f"–{old_start + len(old_chunk) - 1}" if len(old_chunk) > 1 else "") if old_chunk else "—"
        new_ln_label = f"Line {new_start}" + (f"–{new_start + len(new_chunk) - 1}" if len(new_chunk) > 1 else "") if new_chunk else "—"

        color = _tag_color(tag)
        label = _tag_label(tag)

        # Build side-by-side or single-column layout
        if old_chunk and new_chunk:
            code_section = f"""
            <div class="code-cols">
              <div class="code-col">
                <div class="col-header old-header">
                  <span class="col-pill">OLD</span>
                  <span class="col-lineno">{_esc(old_ln_label)}</span>
                </div>
                {old_html}
              </div>
              <div class="code-col">
                <div class="col-header new-header">
                  <span class="col-pill">NEW</span>
                  <span class="col-lineno">{_esc(new_ln_label)}</span>
                </div>
                {new_html}
              </div>
            </div>"""
        elif old_chunk:
            code_section = f"""
            <div class="code-cols">
              <div class="code-col full-width">
                <div class="col-header old-header">
                  <span class="col-pill">REMOVED</span>
                  <span class="col-lineno">{_esc(old_ln_label)}</span>
                </div>
                {old_html}
              </div>
            </div>"""
        else:
            code_section = f"""
            <div class="code-cols">
              <div class="code-col full-width">
                <div class="col-header new-header">
                  <span class="col-pill">INSERTED</span>
                  <span class="col-lineno">{_esc(new_ln_label)}</span>
                </div>
                {new_html}
              </div>
            </div>"""

        cards.append(f"""
        <div class="change-card" id="card_{uid}">
          <div class="card-header" style="border-left: 5px solid {color}">
            <div class="card-title-row">
              <span class="change-badge" style="background:{color}">Change Type: {label}</span>
              <span class="change-index">#{change_num}</span>
            </div>
          </div>
          <div class="card-body">
            {code_section}
            <div class="remark-section">
              <label class="remark-label" for="rm_{uid}">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                Developer Remarks
              </label>
              <textarea
                id="rm_{uid}"
                class="remark-ta"
                rows="3"
                placeholder="Explain why this change was made, what it affects, and any important notes for reviewers..."
                oninput="saveRemark(this)"
                data-key="rm_{uid}"
              ></textarea>
            </div>
          </div>
        </div>""")

    if not cards:
        return '<p class="no-diff">No differences detected in this file.</p>'
    return "\n".join(cards)


def render_html(diffs: list, old_folder: str, new_folder: str,
                include_unchanged: bool = False,
                old_version: str = "", new_version: str = "") -> str:

    now      = datetime.now()
    date_str = now.strftime("%d %B %Y, %H:%M")

    if not old_version:
        old_version = Path(old_folder).name
    if not new_version:
        new_version = Path(new_folder).name

    modified  = sum(1 for d in diffs if d.status == "modified")
    added_f   = sum(1 for d in diffs if d.status == "added")
    removed   = sum(1 for d in diffs if d.status == "removed")
    unchanged = sum(1 for d in diffs if d.status == "unchanged")
    total_changes = sum(
        sum(1 for tag, *_ in d.opcodes if tag != "equal")
        for d in diffs if d.status != "unchanged"
    )

    # Build file sections
    file_sections_html = ""
    file_index = 0
    for diff in diffs:
        if diff.status == "unchanged" and not include_unchanged:
            continue
        file_index += 1
        st = diff.status
        status_color = {"modified": "#d97706", "added": "#16a34a", "removed": "#dc2626", "unchanged": "#6b7280"}.get(st, "#6b7280")
        status_bg    = {"modified": "#fef3c7", "added": "#dcfce7",  "removed": "#fee2e2",  "unchanged": "#f3f4f6"}.get(st, "#f3f4f6")
        s = diff.stats
        stats_str = ""
        if st == "modified":
            stats_str = f'<span class="stat-add">+{s["added"]} lines</span><span class="stat-del">−{s["deleted"]} lines</span>'
        elif st == "added":
            stats_str = f'<span class="stat-add">+{len(diff.new_lines)} lines</span>'
        elif st == "removed":
            stats_str = f'<span class="stat-del">−{len(diff.old_lines)} lines</span>'

        change_cards = build_change_cards(diff)

        file_sections_html += f"""
        <section class="file-section" id="file_{file_index}">
          <div class="file-header">
            <div class="file-header-left">
              <span class="file-num">File {file_index}</span>
              <div class="file-name-row">
                <svg class="file-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
                <span class="file-name">{_esc(diff.filename)}</span>
              </div>
            </div>
            <div class="file-header-right">
              {stats_str}
              <span class="file-status-badge" style="color:{status_color};background:{status_bg}">{st.upper()}</span>
            </div>
          </div>
          <div class="file-body">
            {change_cards}
          </div>
        </section>"""

    if not file_sections_html:
        file_sections_html = '<div class="empty-state">No changed files found between the two versions.</div>'

    # Build TOC
    toc_items = ""
    file_index = 0
    for diff in diffs:
        if diff.status == "unchanged" and not include_unchanged:
            continue
        file_index += 1
        st = diff.status
        dot_color = {"modified": "#d97706", "added": "#16a34a", "removed": "#dc2626", "unchanged": "#6b7280"}.get(st, "#6b7280")
        toc_items += f'<a href="#file_{file_index}" class="toc-item"><span class="toc-dot" style="background:{dot_color}"></span><span class="toc-fname">{_esc(diff.filename)}</span><span class="toc-st">{st}</span></a>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Ada Source Code Change Report — {_esc(old_version)} → {_esc(new_version)}</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;500;600;700&display=swap');

:root {{
  --bg:        #0f1117;
  --surface:   #1a1d27;
  --surface2:  #22263a;
  --border:    #2e3347;
  --text:      #e2e8f0;
  --muted:     #8892a4;
  --accent:    #3b82f6;
  --accent2:   #60a5fa;
  --green:     #16a34a;
  --red:       #dc2626;
  --amber:     #d97706;
  --green-bg:  #052e16;
  --red-bg:    #2a0a0a;
  --amber-bg:  #2a1a00;
  --mono:      'IBM Plex Mono', monospace;
  --sans:      'IBM Plex Sans', sans-serif;
  --radius:    8px;
}}

*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

body {{
  font-family: var(--sans);
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  font-size: 14px;
  line-height: 1.6;
}}

/* ── COVER / HEADER ── */
.cover {{
  background: linear-gradient(160deg, #0f1117 0%, #1a1d27 40%, #0a1628 100%);
  border-bottom: 1px solid var(--border);
  padding: 48px 60px 40px;
  position: relative;
  overflow: hidden;
}}
.cover::before {{
  content: '';
  position: absolute;
  top: -80px; right: -80px;
  width: 400px; height: 400px;
  background: radial-gradient(circle, rgba(59,130,246,0.12) 0%, transparent 70%);
  pointer-events: none;
}}
.cover-label {{
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 3px;
  text-transform: uppercase;
  color: var(--accent2);
  margin-bottom: 14px;
  font-family: var(--mono);
}}
.cover-title {{
  font-size: 2.1rem;
  font-weight: 700;
  color: #fff;
  line-height: 1.2;
  margin-bottom: 32px;
  letter-spacing: -0.5px;
}}
.cover-title span {{ color: var(--accent2); }}

.meta-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  max-width: 800px;
  margin-bottom: 36px;
}}
.meta-cell {{
  padding: 14px 20px;
  border-right: 1px solid var(--border);
  background: rgba(255,255,255,0.03);
}}
.meta-cell:last-child {{ border-right: none; }}
.meta-key {{
  font-size: 10px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 1.5px;
  color: var(--muted);
  font-family: var(--mono);
  margin-bottom: 4px;
}}
.meta-val {{
  font-size: 0.95rem;
  font-weight: 600;
  color: #fff;
}}
.meta-val.mono {{ font-family: var(--mono); font-size: 0.85rem; color: var(--accent2); }}

/* ── STATS BAR ── */
.stats-bar {{
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  align-items: center;
}}
.stat-chip {{
  display: flex;
  flex-direction: column;
  padding: 12px 22px;
  background: rgba(255,255,255,0.04);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  min-width: 100px;
}}
.stat-num {{
  font-size: 1.6rem;
  font-weight: 700;
  color: #fff;
  font-family: var(--mono);
  line-height: 1;
}}
.stat-lbl {{
  font-size: 11px;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 1px;
  margin-top: 4px;
}}
.stat-chip.s-mod .stat-num {{ color: #fbbf24; }}
.stat-chip.s-add .stat-num {{ color: #4ade80; }}
.stat-chip.s-rem .stat-num {{ color: #f87171; }}
.stat-chip.s-chg .stat-num {{ color: var(--accent2); }}

/* ── TOOLBAR ── */
.toolbar {{
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 60px;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 100;
  flex-wrap: wrap;
}}
.toolbar-title {{
  font-size: 0.8rem;
  color: var(--muted);
  font-family: var(--mono);
  flex: 1;
}}
.btn {{
  padding: 7px 16px;
  border-radius: 6px;
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  border: none;
  transition: all 0.15s;
  font-family: var(--sans);
  display: inline-flex;
  align-items: center;
  gap: 6px;
}}
.btn-primary {{ background: var(--accent); color: #fff; }}
.btn-primary:hover {{ background: #2563eb; }}
.btn-secondary {{ background: var(--surface2); color: var(--text); border: 1px solid var(--border); }}
.btn-secondary:hover {{ background: var(--border); }}
.btn-success {{ background: #15803d; color: #fff; }}
.btn-success:hover {{ background: #166534; }}

/* ── LAYOUT ── */
.layout {{ display: flex; min-height: calc(100vh - 200px); }}

/* ── TOC sidebar ── */
.toc {{
  width: 260px;
  flex-shrink: 0;
  background: var(--surface);
  border-right: 1px solid var(--border);
  padding: 24px 0;
  position: sticky;
  top: 52px;
  height: calc(100vh - 52px);
  overflow-y: auto;
}}
.toc-heading {{
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 2px;
  color: var(--muted);
  padding: 0 20px 12px;
  font-family: var(--mono);
}}
.toc-item {{
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 20px;
  text-decoration: none;
  color: var(--muted);
  font-size: 0.8rem;
  transition: all 0.15s;
  border-left: 2px solid transparent;
  font-family: var(--mono);
}}
.toc-item:hover {{
  background: var(--surface2);
  color: var(--text);
  border-left-color: var(--accent);
}}
.toc-dot {{
  width: 8px; height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}}
.toc-fname {{
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.75rem;
}}
.toc-st {{
  font-size: 9px;
  text-transform: uppercase;
  font-weight: 700;
  opacity: 0.6;
}}

/* ── MAIN CONTENT ── */
.content {{ flex: 1; padding: 36px 48px 60px; max-width: 1100px; }}

/* ── FILE SECTION ── */
.file-section {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  margin-bottom: 32px;
  overflow: hidden;
}}
.file-header {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 24px;
  background: var(--surface2);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
  gap: 10px;
}}
.file-header-left {{ display: flex; flex-direction: column; gap: 4px; }}
.file-num {{
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 2px;
  color: var(--muted);
  font-family: var(--mono);
}}
.file-name-row {{ display: flex; align-items: center; gap: 8px; }}
.file-icon {{ color: var(--muted); flex-shrink: 0; }}
.file-name {{
  font-family: var(--mono);
  font-size: 0.95rem;
  font-weight: 600;
  color: #fff;
}}
.file-header-right {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
.stat-add {{ background: rgba(22,163,74,0.15); color: #4ade80; padding: 4px 10px; border-radius: 20px; font-size: 0.78rem; font-weight: 700; font-family: var(--mono); }}
.stat-del {{ background: rgba(220,38,38,0.15); color: #f87171; padding: 4px 10px; border-radius: 20px; font-size: 0.78rem; font-weight: 700; font-family: var(--mono); }}
.file-status-badge {{
  padding: 4px 12px;
  border-radius: 6px;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 1px;
  font-family: var(--mono);
}}
.file-body {{ padding: 20px 24px; display: flex; flex-direction: column; gap: 20px; }}

/* ── CHANGE CARD ── */
.change-card {{
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
}}
.card-header {{
  padding: 12px 18px;
  background: rgba(255,255,255,0.02);
  border-bottom: 1px solid var(--border);
}}
.card-title-row {{ display: flex; align-items: center; gap: 10px; }}
.change-badge {{
  padding: 4px 14px;
  border-radius: 5px;
  font-size: 0.75rem;
  font-weight: 700;
  color: #fff;
  letter-spacing: 0.5px;
  font-family: var(--mono);
}}
.change-index {{
  font-size: 0.78rem;
  color: var(--muted);
  font-family: var(--mono);
  margin-left: auto;
}}
.card-body {{ padding: 18px; display: flex; flex-direction: column; gap: 16px; }}

/* ── CODE COLS ── */
.code-cols {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}}
.code-cols .full-width {{ grid-column: 1 / -1; }}
.code-col {{ display: flex; flex-direction: column; min-width: 0; }}
.col-header {{
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: 6px 6px 0 0;
  font-size: 0.75rem;
  border: 1px solid;
  border-bottom: none;
}}
.old-header {{ background: var(--red-bg); border-color: #7f1d1d; color: #fca5a5; }}
.new-header {{ background: var(--green-bg); border-color: #14532d; color: #86efac; }}
.col-pill {{
  font-weight: 700;
  font-size: 10px;
  letter-spacing: 1.5px;
  text-transform: uppercase;
  font-family: var(--mono);
}}
.col-lineno {{
  font-family: var(--mono);
  font-size: 0.78rem;
  opacity: 0.8;
}}

/* ── CODE TABLE ── */
.codetable {{
  width: 100%;
  border-collapse: collapse;
  font-family: var(--mono);
  font-size: 0.8rem;
  border: 1px solid;
  border-radius: 0 0 6px 6px;
  overflow: hidden;
}}
.old-table {{ border-color: #7f1d1d; background: var(--red-bg); }}
.new-table {{ border-color: #14532d; background: var(--green-bg); }}
.tln {{
  width: 44px;
  text-align: right;
  padding: 3px 10px 3px 8px;
  color: #6b7280;
  user-select: none;
  border-right: 1px solid;
  vertical-align: top;
  font-size: 0.72rem;
  line-height: 1.6;
}}
.old-table .tln {{ border-color: #7f1d1d; background: rgba(127,29,29,0.4); }}
.new-table .tln {{ border-color: #14532d; background: rgba(20,83,45,0.4); }}
.tcode {{
  padding: 3px 12px;
  white-space: pre-wrap;
  word-break: break-all;
  line-height: 1.6;
  vertical-align: top;
}}
.old-table .tcode {{ color: #fca5a5; }}
.new-table .tcode {{ color: #86efac; }}
.codetable tr {{ border-bottom: 1px solid; }}
.old-table tr {{ border-color: rgba(127,29,29,0.5); }}
.new-table tr {{ border-color: rgba(20,83,45,0.5); }}
.codetable tr:last-child {{ border-bottom: none; }}

/* ── REMARK SECTION ── */
.remark-section {{
  background: rgba(59,130,246,0.05);
  border: 1px solid rgba(59,130,246,0.2);
  border-radius: 8px;
  padding: 14px 16px;
}}
.remark-label {{
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--accent2);
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 1px;
  font-family: var(--mono);
}}
.remark-ta {{
  width: 100%;
  background: rgba(0,0,0,0.3);
  border: 1px solid rgba(59,130,246,0.25);
  border-radius: 6px;
  color: var(--text);
  font-family: var(--sans);
  font-size: 0.85rem;
  padding: 10px 14px;
  resize: vertical;
  line-height: 1.6;
  transition: border-color 0.2s;
}}
.remark-ta:focus {{
  outline: none;
  border-color: var(--accent);
  background: rgba(0,0,0,0.5);
}}
.remark-ta::placeholder {{ color: #4b5563; }}

/* ── PRINT / FINAL REPORT ── */
.no-diff {{ color: var(--muted); font-style: italic; padding: 12px; font-size: 0.85rem; }}
.empty-state {{ padding: 60px; text-align: center; color: var(--muted); font-size: 0.9rem; }}

/* ─────────────── FINAL REPORT OVERLAY ─────────────── */
#final-overlay {{
  display: none;
  position: fixed;
  inset: 0;
  background: #fff;
  z-index: 9999;
  overflow-y: auto;
  font-family: 'IBM Plex Sans', 'Segoe UI', Arial, sans-serif;
  color: #111;
}}
#final-overlay.visible {{ display: block; }}

.fr-cover {{
  background: #003087;
  color: white;
  padding: 40px 60px 36px;
  border-bottom: 6px solid #f59e0b;
}}
.fr-cover h1 {{
  font-size: 1.7rem;
  font-weight: 700;
  letter-spacing: 0.5px;
  margin-bottom: 6px;
}}
.fr-cover .fr-subtitle {{
  font-size: 0.95rem;
  opacity: 0.75;
  margin-bottom: 28px;
  font-family: monospace;
}}
.fr-meta-grid {{
  display: grid;
  grid-template-columns: repeat(4, auto);
  gap: 0;
  border: 1px solid rgba(255,255,255,0.2);
  border-radius: 8px;
  overflow: hidden;
  width: fit-content;
  max-width: 100%;
}}
.fr-meta-cell {{
  padding: 12px 22px;
  border-right: 1px solid rgba(255,255,255,0.15);
  background: rgba(255,255,255,0.06);
}}
.fr-meta-cell:last-child {{ border-right: none; }}
.fr-meta-key {{
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 1.5px;
  opacity: 0.6;
  margin-bottom: 3px;
  font-family: monospace;
}}
.fr-meta-val {{
  font-size: 0.95rem;
  font-weight: 700;
}}

.fr-summary {{
  display: flex;
  gap: 0;
  background: #f8fafc;
  border-bottom: 2px solid #e2e8f0;
}}
.fr-sum-cell {{
  flex: 1;
  padding: 16px 24px;
  border-right: 1px solid #e2e8f0;
  text-align: center;
}}
.fr-sum-cell:last-child {{ border-right: none; }}
.fr-sum-num {{
  font-size: 1.8rem;
  font-weight: 700;
  font-family: monospace;
  line-height: 1;
}}
.fr-sum-lbl {{
  font-size: 11px;
  color: #6b7280;
  text-transform: uppercase;
  letter-spacing: 1px;
  margin-top: 4px;
}}

.fr-body {{ padding: 40px 60px 60px; }}

.fr-file-block {{
  margin-bottom: 40px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  overflow: hidden;
  page-break-inside: avoid;
}}
.fr-file-hdr {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 22px;
  background: #f1f5f9;
  border-bottom: 2px solid #e2e8f0;
}}
.fr-file-name {{
  font-family: monospace;
  font-size: 1rem;
  font-weight: 700;
  color: #003087;
}}
.fr-file-meta {{ display: flex; align-items: center; gap: 10px; }}
.fr-badge {{
  padding: 3px 12px;
  border-radius: 5px;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 1px;
  font-family: monospace;
  text-transform: uppercase;
}}
.fr-badge-mod {{ background: #fef3c7; color: #92400e; }}
.fr-badge-add {{ background: #d1fae5; color: #065f46; }}
.fr-badge-rem {{ background: #fee2e2; color: #991b1b; }}
.fr-stat-add {{ color: #16a34a; font-weight: 700; font-family: monospace; font-size: 0.82rem; }}
.fr-stat-del {{ color: #dc2626; font-weight: 700; font-family: monospace; font-size: 0.82rem; }}

.fr-changes {{ padding: 20px 22px; display: flex; flex-direction: column; gap: 20px; }}

.fr-change {{
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  overflow: hidden;
}}
.fr-change-hdr {{
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  background: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
  border-left: 4px solid;
}}
.fr-type-pill {{
  font-size: 0.72rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 1px;
  padding: 3px 12px;
  border-radius: 4px;
  color: #fff;
  font-family: monospace;
}}
.fr-change-num {{
  font-size: 0.78rem;
  color: #6b7280;
  font-family: monospace;
  margin-left: auto;
}}

.fr-code-cols {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0;
  border-bottom: 1px solid #e2e8f0;
}}
.fr-code-cols.single {{ grid-template-columns: 1fr; }}
.fr-code-col {{ display: flex; flex-direction: column; }}
.fr-code-col + .fr-code-col {{ border-left: 1px solid #e2e8f0; }}
.fr-col-hdr {{
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 1px;
  font-family: monospace;
  border-bottom: 1px solid;
}}
.fr-col-hdr.old {{ background: #fff5f5; color: #991b1b; border-color: #fca5a5; }}
.fr-col-hdr.new {{ background: #f0fff4; color: #166534; border-color: #86efac; }}
.fr-lineno-tag {{
  background: rgba(0,0,0,0.08);
  padding: 1px 6px;
  border-radius: 3px;
  font-size: 10px;
}}

.fr-code-tbl {{
  width: 100%;
  border-collapse: collapse;
  font-family: monospace;
  font-size: 0.78rem;
}}
.fr-code-tbl td {{ padding: 2px 10px; vertical-align: top; line-height: 1.6; }}
.fr-ln {{ width: 36px; text-align: right; color: #9ca3af; border-right: 1px solid #f0f0f0; padding-right: 8px; user-select: none; }}
.fr-cd {{ white-space: pre-wrap; word-break: break-all; }}
.fr-code-tbl.old-tbl {{ background: #fff8f8; }}
.fr-code-tbl.new-tbl {{ background: #f8fff8; }}
.fr-code-tbl.old-tbl .fr-cd {{ color: #7f1d1d; }}
.fr-code-tbl.new-tbl .fr-cd {{ color: #14532d; }}
.fr-code-tbl tr {{ border-bottom: 1px solid rgba(0,0,0,0.04); }}

.fr-remark-block {{
  padding: 14px 18px;
  background: #f8fafc;
}}
.fr-remark-lbl {{
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 1.5px;
  color: #6b7280;
  margin-bottom: 6px;
  font-family: monospace;
}}
.fr-remark-text {{
  font-size: 0.87rem;
  color: #1e293b;
  line-height: 1.65;
  white-space: pre-wrap;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 5px;
  padding: 10px 14px;
  min-height: 48px;
}}
.fr-remark-empty {{
  color: #94a3b8;
  font-style: italic;
  font-size: 0.82rem;
}}

.fr-close-bar {{
  position: sticky;
  top: 0;
  background: #003087;
  padding: 10px 60px;
  display: flex;
  align-items: center;
  gap: 14px;
  z-index: 10;
  border-bottom: 3px solid #f59e0b;
}}
.fr-close-bar span {{
  color: rgba(255,255,255,0.7);
  font-size: 0.82rem;
  flex: 1;
  font-family: monospace;
}}

@media print {{
  .toolbar, .toc, .fr-close-bar {{ display: none !important; }}
  #final-overlay {{ position: static; }}
  .fr-file-block {{ page-break-inside: avoid; }}
  body {{ background: white; }}
}}
</style>
</head>
<body>

<!-- ══════════════════════════════════════════════════════
     MAIN INTERACTIVE VIEW
══════════════════════════════════════════════════════ -->
<div class="cover">
  <div class="cover-label">Ada Source Code Change Report</div>
  <h1 class="cover-title">Version <span>{_esc(old_version)}</span> → <span>{_esc(new_version)}</span></h1>
  <div class="meta-grid">
    <div class="meta-cell">
      <div class="meta-key">Generated On</div>
      <div class="meta-val">{date_str}</div>
    </div>
    <div class="meta-cell">
      <div class="meta-key">Old Version</div>
      <div class="meta-val mono">{_esc(old_version)}</div>
    </div>
    <div class="meta-cell">
      <div class="meta-key">New Version</div>
      <div class="meta-val mono">{_esc(new_version)}</div>
    </div>
    <div class="meta-cell">
      <div class="meta-key">Files Changed</div>
      <div class="meta-val mono">{modified + added_f + removed}</div>
    </div>
  </div>
  <div class="stats-bar">
    <div class="stat-chip s-chg"><div class="stat-num">{total_changes}</div><div class="stat-lbl">Total Changes</div></div>
    <div class="stat-chip s-mod"><div class="stat-num">{modified}</div><div class="stat-lbl">Modified Files</div></div>
    <div class="stat-chip s-add"><div class="stat-num">{added_f}</div><div class="stat-lbl">Added Files</div></div>
    <div class="stat-chip s-rem"><div class="stat-num">{removed}</div><div class="stat-lbl">Removed Files</div></div>
  </div>
</div>

<div class="toolbar">
  <span class="toolbar-title">Ada Diff Tool &nbsp;|&nbsp; Add your developer remarks below, then generate the final report.</span>
  <button class="btn btn-success" onclick="generateFinalReport()">&#9733; Generate Final Report</button>
  <button class="btn btn-secondary" onclick="exportDescriptions()">&#8595; Export Remarks (.txt)</button>
</div>

<div class="layout">
  <nav class="toc">
    <div class="toc-heading">Files Changed</div>
    {toc_items}
  </nav>
  <main class="content">
    {file_sections_html}
  </main>
</div>

<!-- ══════════════════════════════════════════════════════
     FINAL REPORT OVERLAY (generated on click)
══════════════════════════════════════════════════════ -->
<div id="final-overlay">
  <div class="fr-close-bar">
    <span>Ada Source Code Change Report — Final Version</span>
    <button class="btn btn-secondary" onclick="closeFinalReport()">&#8592; Back to Editor</button>
    <button class="btn btn-primary" onclick="window.print()">&#128438; Print / Save PDF</button>
  </div>
  <div id="final-content"></div>
</div>

<script>
/* ── Auto-save remarks ── */
function saveRemark(el) {{
  try {{ localStorage.setItem(el.dataset.key, el.value); }} catch(e) {{}}
}}
window.addEventListener('load', () => {{
  document.querySelectorAll('.remark-ta').forEach(el => {{
    try {{ const v = localStorage.getItem(el.dataset.key); if (v) el.value = v; }} catch(e) {{}}
  }});
}});

/* ── Export remarks as .txt ── */
function exportDescriptions() {{
  const lines = [];
  document.querySelectorAll('.remark-ta').forEach(el => {{
    if (el.value.trim()) lines.push('[' + el.id + ']\\n' + el.value.trim());
  }});
  if (!lines.length) {{ alert('No remarks entered yet.'); return; }}
  const blob = new Blob([lines.join('\\n\\n---\\n\\n')], {{type:'text/plain'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'ada_developer_remarks.txt';
  a.click();
}}

/* ── Generate Final Report ── */
function generateFinalReport() {{
  const date = "{date_str}";
  const oldV = "{_esc(old_version)}";
  const newV = "{_esc(new_version)}";
  const modified = {modified};
  const addedF   = {added_f};
  const removed  = {removed};
  const totalChg = {total_changes};

  // Collect all file sections from the live DOM
  const fileSections = document.querySelectorAll('.file-section');
  let fileBlocksHtml = '';
  let fileIdx = 0;

  fileSections.forEach(sec => {{
    fileIdx++;
    const fname    = sec.querySelector('.file-name').textContent;
    const statusEl = sec.querySelector('.file-status-badge');
    const status   = statusEl ? statusEl.textContent.trim() : '';
    const statAdd  = sec.querySelector('.stat-add') ? sec.querySelector('.stat-add').textContent : '';
    const statDel  = sec.querySelector('.stat-del') ? sec.querySelector('.stat-del').textContent : '';

    let badgeClass = 'fr-badge-mod';
    let borderColor = '#d97706';
    if (status === 'ADDED')   {{ badgeClass = 'fr-badge-add'; borderColor = '#16a34a'; }}
    if (status === 'REMOVED') {{ badgeClass = 'fr-badge-rem'; borderColor = '#dc2626'; }}

    const cards = sec.querySelectorAll('.change-card');
    let changesHtml = '';
    let changeIdx = 0;

    cards.forEach(card => {{
      changeIdx++;
      const badgeEl  = card.querySelector('.change-badge');
      const typeText = badgeEl ? badgeEl.textContent.trim() : 'Change';
      const typeLower = typeText.toLowerCase();
      let typeColor = '#d97706';
      if (typeLower.includes('insert')) typeColor = '#16a34a';
      if (typeLower.includes('delete')) typeColor = '#dc2626';

      // Code columns
      const codeCols   = card.querySelector('.code-cols');
      const isSingle   = codeCols ? codeCols.querySelectorAll('.code-col').length === 1 : true;
      const colEls     = codeCols ? codeCols.querySelectorAll('.code-col') : [];
      let codeHtml = '';

      colEls.forEach(col => {{
        const hdr      = col.querySelector('.col-header');
        const isOld    = hdr && hdr.classList.contains('old-header');
        const pill     = col.querySelector('.col-pill') ? col.querySelector('.col-pill').textContent : '';
        const lineno   = col.querySelector('.col-lineno') ? col.querySelector('.col-lineno').textContent : '';
        const tbl      = col.querySelector('.codetable');
        let rowsHtml   = '';

        if (tbl) {{
          tbl.querySelectorAll('tr').forEach(row => {{
            const ln   = row.querySelector('.tln') ? row.querySelector('.tln').textContent : '';
            const code = row.querySelector('.tcode') ? row.querySelector('.tcode').innerHTML : '';
            rowsHtml  += '<tr><td class="fr-ln">' + ln + '</td><td class="fr-cd">' + code + '</td></tr>';
          }});
        }}

        const hdrClass   = isOld ? 'old' : 'new';
        const tblClass   = isOld ? 'old-tbl' : 'new-tbl';
        codeHtml += `
          <div class="fr-code-col">
            <div class="fr-col-hdr ${{hdrClass}}">
              <span>${{pill}}</span>
              <span class="fr-lineno-tag">${{lineno}}</span>
            </div>
            <table class="fr-code-tbl ${{tblClass}}"><tbody>${{rowsHtml}}</tbody></table>
          </div>`;
      }});

      // Remark
      const ta = card.querySelector('.remark-ta');
      const remarkVal = ta ? ta.value.trim() : '';
      const remarkHtml = remarkVal
        ? '<div class="fr-remark-text">' + remarkVal.replace(/</g,'&lt;').replace(/>/g,'&gt;') + '</div>'
        : '<div class="fr-remark-text fr-remark-empty">No developer remark provided for this change.</div>';

      changesHtml += `
        <div class="fr-change">
          <div class="fr-change-hdr" style="border-left-color:${{typeColor}}">
            <span class="fr-type-pill" style="background:${{typeColor}}">${{typeText}}</span>
            <span class="fr-change-num">Change #${{changeIdx}}</span>
          </div>
          <div class="fr-code-cols ${{isSingle ? 'single' : ''}}">${{codeHtml}}</div>
          <div class="fr-remark-block">
            <div class="fr-remark-lbl">&#9998; Developer Remarks</div>
            ${{remarkHtml}}
          </div>
        </div>`;
    }});

    if (!changesHtml) changesHtml = '<p style="padding:14px;color:#94a3b8;font-style:italic;">No code changes in this file.</p>';

    fileBlocksHtml += `
      <div class="fr-file-block">
        <div class="fr-file-hdr">
          <span class="fr-file-name">&#128196; ${{fname}}</span>
          <div class="fr-file-meta">
            ${{statAdd ? '<span class="fr-stat-add">' + statAdd + '</span>' : ''}}
            ${{statDel ? '<span class="fr-stat-del">' + statDel + '</span>' : ''}}
            <span class="fr-badge ${{badgeClass}}">${{status}}</span>
          </div>
        </div>
        <div class="fr-changes">${{changesHtml}}</div>
      </div>`;
  }});

  const html = `
    <div class="fr-cover">
      <h1>ADA SOURCE CODE CHANGE REPORT</h1>
      <div class="fr-subtitle">Version ${{oldV}} &rarr; ${{newV}}</div>
      <div class="fr-meta-grid">
        <div class="fr-meta-cell"><div class="fr-meta-key">Generated On</div><div class="fr-meta-val">${{date}}</div></div>
        <div class="fr-meta-cell"><div class="fr-meta-key">Old Version</div><div class="fr-meta-val">${{oldV}}</div></div>
        <div class="fr-meta-cell"><div class="fr-meta-key">New Version</div><div class="fr-meta-val">${{newV}}</div></div>
        <div class="fr-meta-cell"><div class="fr-meta-key">Total Changes</div><div class="fr-meta-val">${{totalChg}}</div></div>
      </div>
    </div>
    <div class="fr-summary">
      <div class="fr-sum-cell"><div class="fr-sum-num" style="color:#d97706">${{modified}}</div><div class="fr-sum-lbl">Modified Files</div></div>
      <div class="fr-sum-cell"><div class="fr-sum-num" style="color:#16a34a">${{addedF}}</div><div class="fr-sum-lbl">Added Files</div></div>
      <div class="fr-sum-cell"><div class="fr-sum-num" style="color:#dc2626">${{removed}}</div><div class="fr-sum-lbl">Removed Files</div></div>
      <div class="fr-sum-cell"><div class="fr-sum-num" style="color:#3b82f6">${{totalChg}}</div><div class="fr-sum-lbl">Code Changes</div></div>
    </div>
    <div class="fr-body">${{fileBlocksHtml}}</div>`;

  document.getElementById('final-content').innerHTML = html;
  document.getElementById('final-overlay').classList.add('visible');
  document.getElementById('final-overlay').scrollTop = 0;
}}

function closeFinalReport() {{
  document.getElementById('final-overlay').classList.remove('visible');
}}
</script>
</body>
</html>"""


# ─────────────────────────────────────────────
# GUI Application
# ─────────────────────────────────────────────

class AdaDiffApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Ada Source Code Change Report Generator")
        self.root.geometry("700x580")
        self.root.resizable(True, True)

        self.old_folder  = tk.StringVar()
        self.new_folder  = tk.StringVar()
        self.old_version = tk.StringVar(value="v1.2")
        self.new_version = tk.StringVar(value="v1.3")

        self.create_widgets()

    def create_widgets(self):
        title_frame = tk.Frame(self.root, bg="#003087", height=60)
        title_frame.pack(fill=tk.X)
        title_frame.pack_propagate(False)
        tk.Label(
            title_frame,
            text="  Ada Source Code Change Report Generator",
            font=("Arial", 14, "bold"),
            bg="#003087", fg="white"
        ).pack(expand=True)

        content = tk.Frame(self.root, padx=30, pady=20)
        content.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            content,
            text="Select two folders to compare Ada source files (.ada, .adb, .ads)",
            font=("Arial", 10), fg="#555"
        ).pack(pady=(0, 12))

        self._folder_row(content, "Old Folder:", self.old_folder, self.select_old_folder)
        self._folder_row(content, "New Folder:", self.new_folder, self.select_new_folder)

        ver_frame = tk.Frame(content)
        ver_frame.pack(fill=tk.X, pady=6)
        tk.Label(ver_frame, text="Old Version:", width=12, anchor="w").pack(side=tk.LEFT)
        tk.Entry(ver_frame, textvariable=self.old_version, width=12).pack(side=tk.LEFT, padx=(0, 20))
        tk.Label(ver_frame, text="New Version:", anchor="w").pack(side=tk.LEFT)
        tk.Entry(ver_frame, textvariable=self.new_version, width=12).pack(side=tk.LEFT)

        opts = tk.LabelFrame(content, text="Options", padx=15, pady=10)
        opts.pack(fill=tk.X, pady=12)
        self.include_unchanged = tk.BooleanVar(value=False)
        tk.Checkbutton(opts, text="Include unchanged files in report",
                       variable=self.include_unchanged).pack(anchor=tk.W)

        self.progress_label = tk.Label(content, text="", fg="#666")
        self.progress_label.pack()
        self.progress_bar = ttk.Progressbar(content, mode='indeterminate')

        self.compare_btn = tk.Button(
            content,
            text="  GENERATE CHANGE REPORT",
            command=self.generate_report,
            font=("Arial", 13, "bold"),
            bg="#0057b7", fg="white",
            padx=30, pady=12,
            cursor="hand2", relief=tk.RAISED, bd=3
        )
        self.compare_btn.pack(pady=20)

    def _folder_row(self, parent, label, var, cmd):
        frame = tk.Frame(parent)
        frame.pack(fill=tk.X, pady=6)
        tk.Label(frame, text=label, width=12, anchor="w").pack(side=tk.LEFT)
        tk.Entry(frame, textvariable=var, state="readonly").pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        tk.Button(frame, text="Browse...", command=cmd, width=12).pack(side=tk.LEFT)

    def select_old_folder(self):
        folder = filedialog.askdirectory(title="Select Old Folder")
        if folder:
            self.old_folder.set(folder)

    def select_new_folder(self):
        folder = filedialog.askdirectory(title="Select New Folder")
        if folder:
            self.new_folder.set(folder)

    def generate_report(self):
        old_path = self.old_folder.get()
        new_path = self.new_folder.get()
        if not old_path or not new_path:
            messagebox.showerror("Error", "Please select both folders before comparing.")
            return

        self.progress_label.config(text="Comparing Ada files...")
        self.progress_bar.pack(fill=tk.X, pady=5)
        self.progress_bar.start(10)
        self.compare_btn.config(state=tk.DISABLED)
        self.root.update()

        try:
            diffs = compare_folders(Path(old_path), Path(new_path))
            html_content = render_html(
                diffs, old_path, new_path,
                include_unchanged=self.include_unchanged.get(),
                old_version=self.old_version.get(),
                new_version=self.new_version.get(),
            )
            output_path = Path.home() / f"ada_change_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            output_path.write_text(html_content, encoding="utf-8")

            self.progress_bar.stop()
            self.progress_bar.pack_forget()
            self.progress_label.config(text="Report ready!")
            self.compare_btn.config(state=tk.NORMAL)

            if messagebox.askyesno("Done", f"Report generated:\n{output_path}\n\nOpen now?"):
                webbrowser.open(output_path.as_uri())
            self.progress_label.config(text="")

        except Exception as e:
            self.progress_bar.stop()
            self.progress_bar.pack_forget()
            self.progress_label.config(text="")
            self.compare_btn.config(state=tk.NORMAL)
            messagebox.showerror("Error", str(e))


def main():
    root = tk.Tk()
    app = AdaDiffApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()