"""M2, step 1: read text from a policy PDF.

Digital pages use the PDF text layer (PyMuPDF). Pages with almost no text are
treated as scanned and sent to Tesseract OCR when it is installed. Clause
segmentation splits the text at numbered headings and keeps the page number
so explanations can cite "clause C-21, page 13"."""

from __future__ import annotations

import io
import re
import shutil
from dataclasses import dataclass

import pymupdf

MIN_TEXT_CHARS = 40


@dataclass
class Page:
    number: int
    text: str
    ocr: bool = False


@dataclass
class Segment:
    code: str
    title: str
    page: int
    text: str


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def _ocr_page(page: pymupdf.Page) -> str:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return ""
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img)


def read_pdf(data: bytes) -> list[Page]:
    pages: list[Page] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for i, p in enumerate(doc, 1):
            text = p.get_text("text")
            if len(text.strip()) < MIN_TEXT_CHARS and ocr_available():
                pages.append(Page(i, _ocr_page(p), ocr=True))
            else:
                pages.append(Page(i, text))
    return pages


# A heading looks like "C-21 Specific waiting periods", "4.2 Room rent", "Excl08 Cosmetic surgery".
HEADING = re.compile(
    r"^\s*(?P<code>(?:C|Clause)[-\s]?\d{1,3}|Excl\s?\d{1,3}|\d{1,2}(?:\.\d{1,2}){0,2})[.):\s]+"
    r"(?P<title>[A-Z][A-Za-z0-9 ,/&()'\-]{2,80})\s*$"
)


def _norm_code(raw: str, n: int) -> str:
    raw = raw.replace("Clause", "C").replace(" ", "")
    if raw.startswith("C") and not raw.startswith("C-"):
        raw = "C-" + raw[1:]
    if re.fullmatch(r"C-\d+", raw):
        return f"C-{int(raw[2:]):02d}"
    if raw.lower().startswith("excl"):
        return "Excl" + f"{int(re.sub(r'[^0-9]', '', raw)):02d}"
    return f"S-{raw}" if raw else f"S-{n:02d}"


def segment(pages: list[Page]) -> list[Segment]:
    segs: list[Segment] = []
    cur: Segment | None = None
    for pg in pages:
        for line in pg.text.splitlines():
            m = HEADING.match(line)
            if m and len(line) < 100:
                if cur and cur.text.strip():
                    segs.append(cur)
                cur = Segment(_norm_code(m.group("code"), len(segs) + 1), m.group("title").strip(), pg.number, "")
                continue
            if cur is None:
                cur = Segment("S-00", "Schedule and cover page", pg.number, "")
            cur.text += line.strip() + " "
    if cur and cur.text.strip():
        segs.append(cur)
    for s in segs:
        s.text = re.sub(r"\s+", " ", s.text).strip()
    # keep the first occurrence of each code
    seen, out = set(), []
    for s in segs:
        if s.code in seen:
            s.code = f"{s.code}.{sum(1 for x in out if x.code.startswith(s.code))}"
        seen.add(s.code)
        out.append(s)
    return out
