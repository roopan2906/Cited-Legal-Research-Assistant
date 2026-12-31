"""
Printable research-note export (Day 3).

Builds a clean, browser-printable HTML report for a research thread. The
HTML is self-contained (inline CSS) and includes: project title, thread
title, export date, research questions, generated answers, verified
citations, pinned sections and document references. Refusal status is
preserved exactly as stored.

PDF export is achieved by printing this HTML to PDF from the browser
(browser print dialogs), which keeps the server dependency-free while
producing properly paginated output with page numbering support.
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models import Answer, Thread


def _e(text) -> str:
    return html.escape(str(text) if text is not None else "")


def _build_section_block(title: str, lines) -> str:
    body = "\n".join(f"      <p>{line}</p>" for line in lines if line)
    return f"    <section class=\"cite\">\n      <h4>{_e(title)}</h4>\n{body}\n    </section>"


def export_thread_html(db: Session, thread_id: int) -> Optional[str]:
    """Return a full HTML research note for the thread, or None if not found."""
    thread = db.query(Thread).filter(Thread.id == thread_id).first()
    if not thread:
        return None

    export_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    answers = (
        db.query(Answer)
        .filter(Answer.thread_id == thread.id)
        .order_by(Answer.id.asc())
        .all()
    )

    # Collect document references used by citations/pins.
    doc_refs = set()

    answers_html = []
    for a in answers:
        cites = []
        try:
            cites = json.loads(a.citations_json or "[]")
        except Exception:
            cites = []
        for c in cites:
            if c.get("document_title"):
                doc_refs.add(c["document_title"])

        badge = (
            '<span class="refused-badge">Insufficient evidence (refused)</span>'
            if a.refused
            else '<span class="ok-badge">Verified answer</span>'
        )
        cite_blocks = []
        if cites:
            for c in cites:
                cite_blocks.append(
                    _build_section_block(
                        c.get("citation_label", "Citation"),
                        [
                            c.get("heading", ""),
                            c.get("excerpt", ""),
                        ],
                    )
                )
        cite_html = "\n".join(cite_blocks) if cite_blocks else "      <p class=\"muted\">No verified citations.</p>"
        answers_html.append(
            f"""
    <div class="answer">
      <h3>Q: {_e(a.question)}</h3>
      <p class="badge-row">{badge}</p>
      <div class="answer-text">{_e(a.answer_text)}</div>
      <h4>Verified Citations</h4>
      {cite_html}
    </div>"""
        )

    # Pinned sections.
    pinned_html_lines = []
    for s in thread.pinned_sections:
        doc_refs.add(s.document.title)
        pinned_html_lines.append(
            _build_section_block(
                s.citation_label,
                [s.heading or "", (s.body or "")[:1200]],
            )
        )
    pinned_html = "\n".join(pinned_html_lines) if pinned_html_lines else "      <p class=\"muted\">No pinned sections.</p>"

    doc_refs_html = "\n".join(f"      <li>{_e(d)}</li>" for d in sorted(doc_refs)) or "      <li class=\"muted\">None</li>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Research Note — {_e(thread.title)}</title>
<style>
  @page {{ size: A4; margin: 2cm; }}
  body {{ font-family: Georgia, 'Times New Roman', serif; color: #1f2937; line-height: 1.6; font-size: 11pt; }}
  .doc-title {{ text-align: center; font-size: 18pt; margin-bottom: 4pt; }}
  .doc-sub {{ text-align: center; color: #6b7280; margin-top: 0; }}
  .meta {{ border-top: 2px solid #1d4ed8; border-bottom: 1px solid #e5e7eb; padding: 8pt 0; margin-bottom: 16pt; }}
  h2 {{ color: #1d4ed8; border-bottom: 1px solid #e5e7eb; padding-bottom: 4pt; margin-top: 20pt; }}
  h3 {{ margin-bottom: 4pt; }}
  h4 {{ margin-bottom: 2pt; color: #374151; }}
  .answer {{ margin-bottom: 18pt; page-break-inside: avoid; }}
  .answer-text {{ white-space: pre-wrap; }}
  .badge-row {{ margin: 2pt 0 6pt; }}
  .ok-badge, .refused-badge {{ font-size: 9pt; padding: 2pt 8pt; border-radius: 999px; }}
  .ok-badge {{ background: #ecfdf5; color: #065f46; }}
  .refused-badge {{ background: #fef2f2; color: #991b1b; }}
  .cite {{ background: #f9fafb; border-left: 3px solid #bfdbfe; padding: 6pt 10pt; margin: 6pt 0; }}
  .cite p {{ margin: 2pt 0; font-size: 10pt; }}
  .muted {{ color: #6b7280; }}
  .footer {{ margin-top: 24pt; border-top: 1px solid #e5e7eb; padding-top: 6pt; font-size: 9pt; color: #6b7280; }}
</style>
</head>
<body>
  <div class="doc-title">Cited Legal Research Assistant</div>
  <p class="doc-sub">Research Note — Indian IT &amp; Data Protection Law</p>

  <div class="meta">
    <h2 style="margin-top:0">Research Thread</h2>
    <p><strong>Title:</strong> {_e(thread.title)}</p>
    <p><strong>Thread ID:</strong> {thread.id}</p>
    <p><strong>Export date:</strong> {export_date}</p>
  </div>

  <h2>Research Questions &amp; Answers</h2>
  {''.join(answers_html) if answers_html else '  <p class="muted">No questions in this thread.</p>'}

  <h2>Pinned Legal Sections</h2>
  {pinned_html}

  <h2>Document References</h2>
  <ul>
{doc_refs_html}
  </ul>

  <div class="footer">
    Generated by the Cited Legal Research Assistant. Only verified citations are presented
    as verified. Refusals preserve their original refusal status. This report contains no
    fabricated legal content.
  </div>
</body>
</html>"""
