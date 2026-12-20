"""Markdown → PDF / DOCX / HTML / MD."""
import html as _html
import io
import os

from .errors import StudioError
from .mdparse import inline, parse

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
MAX_CHARS = 400_000


def _image_bytes(store, owner, fid):
    try:
        m, data = store.read(fid, owner)
    except StudioError:
        raise StudioError(f"Image file:{fid} not found (it must be a file created by this plugin, e.g. via create_chart).", "not_found")
    if not m["mime"].startswith("image/"):
        raise StudioError(f"file:{fid} is not an image.")
    return data


# ---------------------------------------------------------------- PDF
def to_pdf(title, md, store=None, owner=None, author=""):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (HRFlowable, Image, ListFlowable, ListItem, Paragraph, Preformatted,
                                    SimpleDocTemplate, Spacer, Table, TableStyle)
    from reportlab.lib.utils import ImageReader

    for name, fn in (("DV", "DejaVuSans.ttf"), ("DV-B", "DejaVuSans-Bold.ttf"), ("DV-I", "DejaVuSans-Oblique.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, fn)))
    pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-B")

    body = ParagraphStyle("body", fontName="DV", fontSize=10, leading=15, alignment=TA_LEFT, spaceAfter=6)
    h = {1: ParagraphStyle("h1", parent=body, fontName="DV-B", fontSize=20, leading=25, spaceBefore=10, spaceAfter=8),
         2: ParagraphStyle("h2", parent=body, fontName="DV-B", fontSize=15, leading=20, spaceBefore=10, spaceAfter=6),
         3: ParagraphStyle("h3", parent=body, fontName="DV-B", fontSize=12, leading=16, spaceBefore=8, spaceAfter=4),
         4: ParagraphStyle("h4", parent=body, fontName="DV-B", fontSize=10.5, leading=14, spaceBefore=6, spaceAfter=3)}
    cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=12, spaceAfter=0)
    quote = ParagraphStyle("quote", parent=body, leftIndent=14, textColor=colors.HexColor("#475569"), fontName="DV-I")
    code = ParagraphStyle("code", fontName="DV", fontSize=8.5, leading=11, backColor=colors.HexColor("#f1f5f9"),
                          borderPadding=6, spaceAfter=8, leftIndent=4)

    def rich(text):
        out = ""
        for t, st in inline(text):
            t = _html.escape(t)
            out += {"b": f"<b>{t}</b>", "i": f"<i>{t}</i>", "c": f"<font backColor='#f1f5f9'>{t}</font>"}.get(st, t)
        return out

    story = []
    if title:
        story += [Paragraph(rich(title), ParagraphStyle("title", parent=h[1], fontSize=24, leading=30, spaceAfter=14)),
                  HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=10)]
    width = A4[0] - 4 * cm
    for b in parse(md):
        t = b["t"]
        if t == "h":
            story.append(Paragraph(rich(b["text"]), h[b["level"]]))
        elif t == "p":
            story.append(Paragraph(rich(b["text"]), body))
        elif t in ("ul", "ol"):
            items = [ListItem(Paragraph(rich(x), body), leftIndent=14) for x in b["items"]]
            story.append(ListFlowable(items, bulletType="bullet" if t == "ul" else "1", start="•" if t == "ul" else None,
                                      bulletFontName="DV", bulletFontSize=10, bulletFormat=None if t == "ul" else "%s.", leftIndent=14))
        elif t == "quote":
            story.append(Paragraph(rich(b["text"]), quote))
        elif t == "code":
            story.append(Preformatted(b["text"], code))
        elif t == "hr":
            story.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#cbd5e1"), spaceBefore=6, spaceAfter=8))
        elif t == "table":
            rows = [[Paragraph(rich(c) if r else f"<b>{_html.escape(c)}</b>", cell) for c in row] for r, row in
                    enumerate(b["rows"])]
            rows = [[Paragraph(f"<b>{_html.escape(c)}</b>", cell) for c in b["rows"][0]]] + \
                   [[Paragraph(rich(c), cell) for c in row] for row in b["rows"][1:]]
            tb = Table(rows, colWidths=[width / len(rows[0])] * len(rows[0]), repeatRows=1)
            tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")])]))
            story += [tb, Spacer(1, 8)]
        elif t == "img":
            if store is None:
                continue
            data = _image_bytes(store, owner, b["id"])
            iw, ih = ImageReader(io.BytesIO(data)).getSize()
            w = min(width, iw * 0.75)
            story += [Image(io.BytesIO(data), width=w, height=w * ih / iw), Spacer(1, 8)]
    if not story:
        raise StudioError("The document is empty.")
    buf = io.BytesIO()

    def footer(c, d):
        c.saveState(); c.setFont("DV", 8); c.setFillColor(colors.HexColor("#94a3b8"))
        c.drawRightString(A4[0] - 2 * cm, 1.1 * cm, str(d.page)); c.restoreState()

    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                      title=title or "Document", author=author or "").build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


# ---------------------------------------------------------------- DOCX
def to_docx(title, md, store=None, owner=None, author=""):
    from docx import Document
    from docx.shared import Cm, Pt

    d = Document()
    d.core_properties.title = title or ""
    d.core_properties.author = author or ""

    def runs(p, text):
        for t, st in inline(text):
            r = p.add_run(t)
            if st == "b":
                r.bold = True
            elif st == "i":
                r.italic = True
            elif st == "c":
                r.font.name = "Consolas"

    if title:
        d.add_heading(title, 0)
    for b in parse(md):
        t = b["t"]
        if t == "h":
            runs(d.add_heading("", min(b["level"], 4)), b["text"])
        elif t == "p":
            runs(d.add_paragraph(), b["text"])
        elif t in ("ul", "ol"):
            for x in b["items"]:
                runs(d.add_paragraph(style="List Bullet" if t == "ul" else "List Number"), x)
        elif t == "quote":
            p = d.add_paragraph(style="Intense Quote") if "Intense Quote" in [s.name for s in d.styles] else d.add_paragraph()
            runs(p, b["text"])
        elif t == "code":
            p = d.add_paragraph()
            r = p.add_run(b["text"]); r.font.name = "Consolas"; r.font.size = Pt(9)
        elif t == "hr":
            d.add_paragraph("―" * 30)
        elif t == "table":
            rows = b["rows"]
            tb = d.add_table(rows=len(rows), cols=len(rows[0]))
            tb.style = "Table Grid"
            for ri, row in enumerate(rows):
                for ci, c in enumerate(row):
                    cellp = tb.cell(ri, ci).paragraphs[0]
                    runs(cellp, c)
                    if ri == 0:
                        for r in cellp.runs:
                            r.bold = True
            d.add_paragraph()
        elif t == "img" and store is not None:
            d.add_picture(io.BytesIO(_image_bytes(store, owner, b["id"])), width=Cm(15))
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------- HTML / MD
def to_html(title, md, store=None, owner=None, author=""):
    import base64

    def rich(text):
        out = ""
        for t, st in inline(text):
            t = _html.escape(t)
            out += {"b": f"<strong>{t}</strong>", "i": f"<em>{t}</em>", "c": f"<code>{t}</code>"}.get(st, t)
        return out

    parts = []
    for b in parse(md):
        t = b["t"]
        if t == "h":
            parts.append(f"<h{b['level']}>{rich(b['text'])}</h{b['level']}>")
        elif t == "p":
            parts.append(f"<p>{rich(b['text'])}</p>")
        elif t in ("ul", "ol"):
            parts.append(f"<{t}>" + "".join(f"<li>{rich(x)}</li>" for x in b["items"]) + f"</{t}>")
        elif t == "quote":
            parts.append(f"<blockquote>{rich(b['text'])}</blockquote>")
        elif t == "code":
            parts.append(f"<pre><code>{_html.escape(b['text'])}</code></pre>")
        elif t == "hr":
            parts.append("<hr>")
        elif t == "table":
            r = b["rows"]
            parts.append("<table><thead><tr>" + "".join(f"<th>{_html.escape(c)}</th>" for c in r[0]) + "</tr></thead><tbody>" +
                         "".join("<tr>" + "".join(f"<td>{rich(c)}</td>" for c in row) + "</tr>" for row in r[1:]) + "</tbody></table>")
        elif t == "img" and store is not None:
            data = _image_bytes(store, owner, b["id"])
            parts.append(f'<img alt="{_html.escape(b["alt"])}" src="data:image/png;base64,{base64.b64encode(data).decode()}">')
    css = ("body{font:16px/1.6 system-ui,sans-serif;max-width:780px;margin:2rem auto;padding:0 1rem;color:#0f172a}"
           "table{border-collapse:collapse;width:100%}td,th{border:1px solid #cbd5e1;padding:.4rem .6rem;text-align:left}"
           "th{background:#e2e8f0}pre{background:#f1f5f9;padding:.8rem;overflow:auto}img{max-width:100%}"
           "blockquote{border-left:3px solid #cbd5e1;margin-left:0;padding-left:1rem;color:#475569}")
    return (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{_html.escape(title or 'Document')}</title><style>{css}</style></head><body>"
            + (f"<h1>{_html.escape(title)}</h1>" if title else "") + "".join(parts) + "</body></html>").encode("utf-8")


def to_md(title, md, **_):
    return ((f"# {title}\n\n" if title else "") + str(md)).encode("utf-8")


FORMATS = {"pdf": (to_pdf, "application/pdf"),
           "docx": (to_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
           "html": (to_html, "text/html"), "md": (to_md, "text/markdown")}


def render(fmt, title, content, store=None, owner=None, author=""):
    fmt = (fmt or "pdf").lower()
    if fmt not in FORMATS:
        raise StudioError(f"Unsupported format '{fmt}'. Use: {', '.join(FORMATS)}.")
    if not isinstance(content, str) or not content.strip():
        raise StudioError("'content' (Markdown text) is required.")
    if len(content) > MAX_CHARS:
        raise StudioError("Content too long.", "too_large")
    fn, mime = FORMATS[fmt]
    return fn(title, content, store=store, owner=owner, author=author), mime, fmt
