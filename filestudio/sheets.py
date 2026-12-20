"""Tableur (xlsx / csv), présentations (pptx), graphiques (png)."""
import csv
import io
import re

from .errors import StudioError

MAX_ROWS = 100_000
MAX_SHEETS = 20
MAX_SLIDES = 100
BAD_FORMULA = re.compile(r"WEBSERVICE|FILTERXML|DDE|EXEC|CALL\(|REGISTER|RTD|HYPERLINK|\[[^\]]+\]|'?[A-Za-z]:\\|https?:|file:", re.I)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def _cell(v, allow_formulas):
    if isinstance(v, str) and v.startswith("="):
        if not allow_formulas:
            return "'" + v
        if BAD_FORMULA.search(v):
            raise StudioError("This formula is not allowed (external references / dangerous functions).")
        return v
    if isinstance(v, (int, float, bool)) or v is None:
        return v
    if isinstance(v, str):
        return v[:32000]
    return str(v)[:32000]


def _sheets(args):
    sheets = args.get("sheets")
    if not sheets and args.get("rows") is not None:
        sheets = [{"name": "Sheet1", "headers": args.get("headers"), "rows": args["rows"]}]
    if not isinstance(sheets, list) or not sheets:
        raise StudioError("Provide 'sheets': [{name, headers, rows}].")
    if len(sheets) > MAX_SHEETS:
        raise StudioError(f"Too many sheets (max {MAX_SHEETS}).")
    return sheets


def to_xlsx(args):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    allow = bool(args.get("allow_formulas", True))
    wb = Workbook(); wb.remove(wb.active)
    total = 0
    for i, sh in enumerate(_sheets(args)):
        name = re.sub(r"[\[\]\*\?/\\:]", "", str(sh.get("name") or f"Sheet{i + 1}"))[:31] or f"Sheet{i + 1}"
        ws = wb.create_sheet(name)
        headers, rows = sh.get("headers"), sh.get("rows") or []
        if not isinstance(rows, list) or (headers is not None and not isinstance(headers, list)):
            raise StudioError("'headers' and 'rows' must be lists.")
        total += len(rows)
        if total > MAX_ROWS:
            raise StudioError(f"Too many rows (max {MAX_ROWS}).", "too_large")
        if headers:
            ws.append([str(h) for h in headers])
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F2937")
            ws.freeze_panes = "A2"
        for r in rows:
            if not isinstance(r, list):
                raise StudioError("Each row must be a list of values.")
            ws.append([_cell(v, allow) for v in r])
        for ci in range(1, ws.max_column + 1):
            mx = max((len(str(c.value)) for c in ws[get_column_letter(ci)][:200] if c.value is not None), default=8)
            ws.column_dimensions[get_column_letter(ci)].width = min(max(mx + 2, 8), 60)
    buf = io.BytesIO(); wb.save(buf)
    return buf.getvalue(), XLSX


def to_csv(args):
    sh = _sheets(args)[0]
    buf = io.StringIO(); w = csv.writer(buf)
    if sh.get("headers"):
        w.writerow(sh["headers"])
    for r in sh.get("rows") or []:
        w.writerow([("'" + v) if isinstance(v, str) and v[:1] in "=+-@" and len(v) > 1 and not _num(v) else v for v in r])
    return buf.getvalue().encode("utf-8-sig"), "text/csv"


def _num(s):
    try:
        float(s); return True
    except ValueError:
        return False


def to_pptx(title, slides, store=None, owner=None):
    from pptx import Presentation
    from pptx.util import Inches, Pt

    if not isinstance(slides, list) or not slides:
        raise StudioError("Provide 'slides': [{title, bullets, notes, image_file_id}].")
    if len(slides) > MAX_SLIDES:
        raise StudioError(f"Too many slides (max {MAX_SLIDES}).")
    p = Presentation(); p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    if title:
        s = p.slides.add_slide(p.slide_layouts[0])
        s.shapes.title.text = title
        if len(s.placeholders) > 1:
            s.placeholders[1].text = ""
    for sd in slides:
        if not isinstance(sd, dict):
            raise StudioError("Each slide must be an object.")
        img = sd.get("image_file_id")
        s = p.slides.add_slide(p.slide_layouts[5 if img and not sd.get("bullets") else 1])
        s.shapes.title.text = str(sd.get("title", ""))[:200]
        bullets = sd.get("bullets") or []
        if img:
            data = None
            try:
                m, data = store.read(img, owner)
            except (StudioError, AttributeError):
                raise StudioError(f"Image file {img} not found.", "not_found")
            pic = s.shapes.add_picture(io.BytesIO(data), Inches(7.2), Inches(1.7), width=Inches(5.6))
        if bullets and len(s.placeholders) > 1:
            body = s.placeholders[1]
            if img:
                body.left, body.width = Inches(0.7), Inches(6.2)
            tf = body.text_frame; tf.clear()
            for j, b in enumerate(bullets):
                para = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                para.text = str(b)[:500]
                para.font.size = Pt(22)
        elif len(s.placeholders) > 1 and not bullets:
            s.placeholders[1]._element.getparent().remove(s.placeholders[1]._element)
        if sd.get("notes"):
            s.notes_slide.notes_text_frame.text = str(sd["notes"])[:5000]
    buf = io.BytesIO(); p.save(buf)
    return buf.getvalue(), PPTX


def to_chart(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    kind = (args.get("type") or "bar").lower()
    if kind not in ("bar", "hbar", "line", "pie", "scatter"):
        raise StudioError("type must be one of: bar, hbar, line, pie, scatter.")
    series = args.get("series")
    labels = args.get("labels") or []
    if not isinstance(series, list) or not series:
        raise StudioError("Provide 'series': [{name, values}] (scatter: [{name, points:[[x,y],...]}]).")
    if sum(len(s.get("values") or s.get("points") or []) for s in series) > 5000:
        raise StudioError("Too many data points (max 5000).", "too_large")
    colors = ["#2563eb", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#06b6d4", "#ec4899", "#64748b"]
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
    try:
        if kind == "pie":
            vals = [float(v) for v in series[0]["values"]]
            ax.pie(vals, labels=[str(l) for l in labels] or None, autopct="%1.0f%%", colors=colors, startangle=90)
            ax.axis("equal")
        elif kind == "scatter":
            for i, s in enumerate(series):
                pts = s.get("points") or []
                ax.scatter([float(p[0]) for p in pts], [float(p[1]) for p in pts], color=colors[i % 8], label=s.get("name"))
        else:
            n = len(series); x = list(range(len(labels) or len(series[0]["values"])))
            w = 0.8 / n
            for i, s in enumerate(series):
                v = [float(a) for a in s["values"]]
                if kind == "line":
                    ax.plot(x[:len(v)], v, marker="o", color=colors[i % 8], label=s.get("name"))
                elif kind == "bar":
                    ax.bar([a - 0.4 + w * (i + .5) for a in x[:len(v)]], v, w, color=colors[i % 8], label=s.get("name"))
                else:
                    ax.barh([a - 0.4 + w * (i + .5) for a in x[:len(v)]], v, w, color=colors[i % 8], label=s.get("name"))
            ticks = [str(l) for l in labels] or [str(a + 1) for a in x]
            (ax.set_yticks if kind == "hbar" else ax.set_xticks)(x)
            (ax.set_yticklabels if kind == "hbar" else ax.set_xticklabels)(ticks)
        if kind != "pie":
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            ax.grid(alpha=.25)
            if args.get("x_label"): ax.set_xlabel(str(args["x_label"]))
            if args.get("y_label"): ax.set_ylabel(str(args["y_label"]))
            if any(s.get("name") for s in series) and len(series) > 1:
                ax.legend(frameon=False)
        if args.get("title"):
            ax.set_title(str(args["title"])[:150], fontweight="bold")
        fig.tight_layout()
        buf = io.BytesIO(); fig.savefig(buf, format="png")
    except (KeyError, TypeError, ValueError, IndexError):
        raise StudioError("Invalid chart data: values must be numbers and every series needs 'values' (or 'points').")
    finally:
        plt.close(fig)
    return buf.getvalue(), "image/png"
