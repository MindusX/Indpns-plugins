"""Lecture de PDF / DOCX / XLSX / PPTX / CSV / texte → texte pour le modèle."""
import csv
import io
import zipfile

from .errors import StudioError

MAX_OUT = 60_000


def detect(data, filename=""):
    n = (filename or "").lower()
    if data[:4] == b"%PDF":
        return "pdf"
    if data[:2] == b"PK":
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except zipfile.BadZipFile:
            raise StudioError("Corrupted file.")
        if any(x.startswith("word/") for x in names): return "docx"
        if any(x.startswith("xl/") for x in names): return "xlsx"
        if any(x.startswith("ppt/") for x in names): return "pptx"
        raise StudioError("Unsupported archive.")
    for ext in ("csv", "md", "txt", "html", "json"):
        if n.endswith("." + ext):
            return ext
    return "txt"


def _zip_guard(data):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise StudioError("Corrupted file.")
    if sum(i.file_size for i in z.infolist()) > 300 * 1024 * 1024:
        raise StudioError("File too large once decompressed.", "too_large")


def extract(data, filename="", max_chars=MAX_OUT):
    kind = detect(data, filename)
    out = []
    if kind == "pdf":
        from pypdf import PdfReader
        try:
            r = PdfReader(io.BytesIO(data))
            if r.is_encrypted:
                raise StudioError("Encrypted PDF: cannot read it.")
            for i, pg in enumerate(r.pages[:300], 1):
                out.append(f"--- page {i} ---\n{(pg.extract_text() or '').strip()}")
            pages = len(r.pages)
        except StudioError:
            raise
        except Exception:
            raise StudioError("Unreadable PDF.")
        meta = {"pages": pages}
    elif kind == "docx":
        _zip_guard(data)
        from docx import Document
        d = Document(io.BytesIO(data))
        for p in d.paragraphs:
            if p.text.strip():
                pre = "#" * int(p.style.name[-1]) + " " if p.style.name.startswith("Heading ") and p.style.name[-1].isdigit() else ""
                out.append(pre + p.text)
        for ti, t in enumerate(d.tables, 1):
            out.append(f"[table {ti}]")
            for row in t.rows:
                out.append(" | ".join(c.text.strip() for c in row.cells))
        meta = {"paragraphs": len(d.paragraphs), "tables": len(d.tables)}
    elif kind == "xlsx":
        _zip_guard(data)
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        meta = {"sheets": wb.sheetnames}
        for ws in wb.worksheets[:20]:
            out.append(f"--- sheet {ws.title} ---")
            for n, row in enumerate(ws.iter_rows(values_only=True)):
                if n >= 500:
                    out.append("… (truncated at 500 rows)"); break
                out.append(" | ".join("" if v is None else str(v) for v in row))
    elif kind == "pptx":
        _zip_guard(data)
        from pptx import Presentation
        p = Presentation(io.BytesIO(data))
        for i, s in enumerate(p.slides, 1):
            out.append(f"--- slide {i} ---")
            for sh in s.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip():
                    out.append(sh.text_frame.text.strip())
            if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip():
                out.append("[notes] " + s.notes_slide.notes_text_frame.text.strip())
        meta = {"slides": len(p.slides)}
    else:
        txt = data.decode("utf-8", errors="replace")
        if kind == "csv":
            rows = list(csv.reader(io.StringIO(txt)))[:500]
            txt = "\n".join(" | ".join(r) for r in rows)
        out.append(txt); meta = {}
    text = "\n".join(out)
    trunc = len(text) > max_chars
    return {"kind": kind, "text": text[:max_chars], "truncated": trunc, **meta}
