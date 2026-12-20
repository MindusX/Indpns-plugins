"""Mini-parseur Markdown (sous-ensemble sûr) → blocs structurés."""
import re

INLINE_RE = re.compile(r"(\*\*[^*\n]+?\*\*|`[^`\n]+?`|(?<![*\w])\*[^*\n]+?\*(?!\w)|_[^_\n]+?_(?!\w))")
IMG_RE = re.compile(r"^!\[([^\]]*)\]\(file:([A-Za-z0-9_-]{16,40})\)\s*$")


def inline(text):
    """Retourne une liste de (texte, style) ; style ∈ '', 'b', 'i', 'c'."""
    out, pos = [], 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], ""))
        t = m.group(0)
        if t.startswith("**"):
            out.append((t[2:-2], "b"))
        elif t.startswith("`"):
            out.append((t[1:-1], "c"))
        else:
            out.append((t[1:-1], "i"))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], ""))
    return out or [("", "")]


def _split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def _is_sep(line):
    return bool(re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", line)) and "-" in line


def parse(md):
    lines = str(md).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks, i, para = [], 0, []

    def flush():
        if para:
            blocks.append({"t": "p", "text": " ".join(s.strip() for s in para)})
            para.clear()

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            flush()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            blocks.append({"t": "code", "text": "\n".join(code)})
            i += 1
            continue
        if not s:
            flush(); i += 1; continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            flush(); blocks.append({"t": "h", "level": len(m.group(1)), "text": m.group(2).strip()}); i += 1; continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            flush(); blocks.append({"t": "hr"}); i += 1; continue
        m = IMG_RE.match(s)
        if m:
            flush(); blocks.append({"t": "img", "alt": m.group(1), "id": m.group(2)}); i += 1; continue
        if "|" in s and i + 1 < len(lines) and _is_sep(lines[i + 1]):
            flush()
            rows = [_split_row(s)]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_split_row(lines[i])); i += 1
            w = len(rows[0])
            rows = [(r + [""] * w)[:w] for r in rows]
            blocks.append({"t": "table", "rows": rows}); continue
        if re.match(r"^[-*+]\s+", s):
            flush(); items = []
            while i < len(lines) and re.match(r"^\s*[-*+]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*+]\s+", "", lines[i]).strip()); i += 1
            blocks.append({"t": "ul", "items": items}); continue
        if re.match(r"^\d+[.)]\s+", s):
            flush(); items = []
            while i < len(lines) and re.match(r"^\s*\d+[.)]\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+[.)]\s+", "", lines[i]).strip()); i += 1
            blocks.append({"t": "ol", "items": items}); continue
        if s.startswith(">"):
            flush(); q = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q.append(lines[i].strip().lstrip(">").strip()); i += 1
            blocks.append({"t": "quote", "text": " ".join(q)}); continue
        para.append(ln); i += 1
    flush()
    return blocks
