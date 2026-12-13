"""Secondary_Files/docs/final_report.md → 5_Report_and_Presentation/final_report.pdf (printed by Chromium) and 5_Report_and_Presentation/final_report.docx (Word).

Run through `python -m src.build_docs --files`. Both files are made from the rendered Markdown, so they hold the same numbers.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import mistune

from . import style
from .paths import DOCS, WORK_DOCS

SOURCE = WORK_DOCS / "final_report.md"
TITLE = "Pakistan's Remittances and Macroeconomic Performance Compared with South Asia"
NAVY = style.SEQ_BLUE[-1]
CSS = f"""
@page {{ size: A4; margin: 20mm 19mm 19mm; }}
body {{ font: 10.5pt/1.5 'Segoe UI', Arial, sans-serif; color: {style.INK['primary']}; }}
h1 {{ font-size: 21pt; line-height: 1.2; color: {NAVY}; margin: 0 0 8pt; }}
h2 {{ font-size: 15pt; color: {NAVY}; margin: 20pt 0 6pt; }} h3 {{ font-size: 12pt; margin: 14pt 0 4pt; }}
h1, h2, h3 {{ break-after: avoid; }} p, li {{ orphans: 3; widows: 3; }}
table {{ border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9.2pt; }}
th, td {{ border-bottom: 0.6pt solid {style.INK['grid']}; padding: 3.5pt 6pt; text-align: left; vertical-align: top; }}
th {{ border-bottom: 1pt solid {NAVY}; }} tr {{ break-inside: avoid; }}
figure {{ margin: 9pt 0; break-inside: avoid; }} img {{ max-width: 100%; max-height: 94mm; display: block; margin: 0 auto; }}
figcaption {{ font-size: 8.8pt; color: {style.INK['secondary']}; margin-top: 3pt; }}
code {{ font: 9pt Consolas, monospace; }} a {{ color: {NAVY}; overflow-wrap: anywhere; }}
"""


def _html() -> str:
    """Report as HTML with numbered figures and absolute picture addresses."""
    body = mistune.create_markdown(plugins=["table"])(SOURCE.read_text(encoding="utf-8"))
    n = iter(range(1, 100))
    body = re.sub(r'<p><img src="([^"]+)" alt="([^"]*)"\s*/?></p>',
                  lambda m: f'<figure><img src="{(WORK_DOCS / m[1]).resolve().as_uri()}" alt="{m[2]}"><figcaption>Figure {next(n)}. {m[2]}</figcaption></figure>', body)
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{CSS}</style></head><body>{body}</body></html>'


def write_pdf() -> Path:
    """Print the report to A4 with page numbers."""
    from playwright.sync_api import sync_playwright
    page_file, out = WORK_DOCS / "_report.html", DOCS / "final_report.pdf"
    page_file.write_text(_html(), encoding="utf-8")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            page = browser.new_page()
            page.goto(page_file.as_uri(), wait_until="load")
            page.pdf(path=out, prefer_css_page_size=True, print_background=True, tagged=True, outline=True, display_header_footer=True, header_template="<span></span>",
                     footer_template='<div style="font:8px Segoe UI,Arial;width:100%;text-align:center;color:#666"><span class="pageNumber"></span> / <span class="totalPages"></span></div>')
            browser.close()
    finally:
        page_file.unlink()
    return out


def _runs(paragraph, tokens, bold=False, italic=False) -> None:
    """Inline Markdown (bold, italic, code, links) as Word runs."""
    for t in tokens or []:
        kind = t["type"]
        if kind in ("strong", "emphasis", "link"):
            _runs(paragraph, t["children"], bold or kind == "strong", italic or kind == "emphasis")
        elif kind in ("softbreak", "linebreak"):
            paragraph.add_run(" ") if kind == "softbreak" else paragraph.add_run().add_break()
        else:
            run = paragraph.add_run(html.unescape(t.get("raw", "")))
            run.bold, run.italic = bold or None, italic or None
            if kind == "codespan":
                run.font.name = "Consolas"


def write_docx() -> Path:
    """Word version with real headings, lists, tables, captions and picture descriptions."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
    from PIL import Image

    doc, out, figure = Document(), DOCS / "final_report.docx", 0
    doc.core_properties.title, doc.core_properties.author = TITLE, "Jihad bil Data"
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.2)
    section.top_margin = section.bottom_margin = Cm(2)
    width, height = section.page_width - section.left_margin - section.right_margin, Cm(9.6)
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Segoe UI", Pt(10.5)
    for name in ("Title", "Heading 1", "Heading 2"):
        st = doc.styles[name]
        st.font.name, st.font.color.rgb = "Segoe UI", RGBColor.from_string(NAVY.lstrip("#").upper())
        st.element.rPr.rFonts.set(qn("w:asciiTheme"), ""), st.element.rPr.rFonts.attrib.pop(qn("w:asciiTheme"), None)
    doc.styles["Title"].font.size = Pt(22)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        el = OxmlElement("w:fldChar" if kind else "w:instrText")
        el.set(qn("w:fldCharType"), kind) if kind else setattr(el, "text", text)
        footer.add_run()._r.append(el)

    for t in mistune.create_markdown(renderer="ast", plugins=["table"])(SOURCE.read_text(encoding="utf-8")):
        kind, kids = t["type"], t.get("children")
        if kind == "heading":
            level = t["attrs"]["level"]
            _runs(doc.add_paragraph(style="Title" if level == 1 else f"Heading {level - 1}"), kids)
        elif kind == "paragraph" and len(kids) == 1 and kids[0]["type"] == "image":
            figure += 1
            path, alt = (WORK_DOCS / kids[0]["attrs"]["url"]).resolve(), "".join(c.get("raw", "") for c in kids[0]["children"])
            w, h = Image.open(path).size
            p = doc.add_paragraph()
            p.alignment, p.paragraph_format.keep_with_next = WD_ALIGN_PARAGRAPH.CENTER, True
            shape = p.add_run().add_picture(str(path), width=int(min(width, height * w / h)))
            shape._inline.docPr.set("descr", alt)
            doc.add_paragraph(f"Figure {figure}. {alt}", style="Caption")
        elif kind == "paragraph":
            _runs(doc.add_paragraph(), kids)
        elif kind == "list":
            for item in kids:
                p = doc.add_paragraph(style="List Number" if t["attrs"]["ordered"] else "List Bullet")
                for block in item["children"]:
                    _runs(p, block.get("children"))
        elif kind == "table":
            head, body = kids[0]["children"], kids[1]["children"]
            table = doc.add_table(rows=0, cols=len(head), style="Table Grid")
            text = lambda c: "".join(x.get("raw", "") or "".join(y.get("raw", "") for y in x.get("children", [])) for x in c["children"])
            longest = [min(42, max(8, *(len(text(r[k])) for r in [head] + [b["children"] for b in body]))) for k in range(len(head))]
            table.autofit, widths = False, [int(width * n / sum(longest)) for n in longest]      # columns follow the longest text
            for i, cells in enumerate([head] + [r["children"] for r in body]):
                row = table.add_row()
                row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
                if i == 0:
                    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
                for cell, c, w in zip(row.cells, cells, widths):
                    cell.width = w
                    cell.paragraphs[0].paragraph_format.keep_with_next = i < min(2, len(body))
                    cell.paragraphs[0].paragraph_format.space_after = Pt(2)
                    _runs(cell.paragraphs[0], c["children"], bold=i == 0)
                    for r in cell.paragraphs[0].runs:
                        r.font.size = Pt(9)
                    if c["attrs"]["align"] == "right":
                        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            doc.add_paragraph()
        elif kind != "blank_line":
            raise ValueError(f"Markdown element not handled: {kind}")
    doc.save(out)
    return out
