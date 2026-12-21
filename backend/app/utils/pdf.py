"""Text of a paper (PDF), in reading order.

PyMuPDF Layout says what each region of a page is (heading, table, caption...). The
order of the text is decided here, from the geometry alone, so it doesn't depend on the
model or on how the PDF was written: a page is read column by column, and whatever
spans both columns splits the page into parts which are read one after another.
"""

import json
import threading
from dataclasses import dataclass

import pymupdf
import pymupdf4llm

from .words import is_references_heading

# Neither MuPDF nor the layout model may be used from two threads at once.
_LOCK = threading.Lock()

# How far over the middle of a page a line must reach to count as spanning both columns.
_MIDDLE_MARGIN = 3
_ITALIC, _BOLD = 2, 16
# Up to this long, what stands before a line on the same row is its bullet or number.
_MARK_LENGTH = 6
# Invisible characters which word processors put into the text, e.g. after "V.".
_INVISIBLE = str.maketrans("", "", "\u200b\u200c\u200d\u2060\ufeff")

# Not part of the paper's own text for the word limits.
_NOT_COUNTED = {"table", "caption", "picture", "page-header", "page-footer"}
_HEADINGS = {"title": "# ", "section-header": "## "}


@dataclass
class _Piece:
    """A line of text, or a whole table."""

    rect: pymupdf.Rect
    kind: str  # the layout class of its region
    text: str  # as markdown
    plain: str
    group: tuple  # lines of one paragraph share it


@dataclass
class PaperText:
    markdown: str  # everything, for the AI and for storing
    countable: str  # without tables, captions, pictures and running headers


def extract_paper(file_bytes: bytes) -> PaperText:
    with _LOCK:
        with pymupdf.open(stream=file_bytes, filetype="pdf") as document:
            layout = json.loads(pymupdf4llm.to_json(document, use_ocr=False))
        # Opened again, because the layout analysis may change the document it reads.
        with pymupdf.open(stream=file_bytes, filetype="pdf") as document:
            pieces = []
            for number, page in enumerate(document):
                found = _pieces(page, number, layout["pages"][number]["boxes"])
                pieces += _in_reading_order(found, page.rect.width / 2)
    return PaperText(
        markdown=_join(pieces, markdown=True),
        countable=_join(
            [
                piece
                for piece in pieces
                # The references heading is kept even if the model took it for something else.
                if piece.kind not in _NOT_COUNTED or is_references_heading(piece.plain)
            ],
            markdown=False,
        ),
    )


def _rect(box: dict) -> pymupdf.Rect:
    return pymupdf.Rect(box["x0"], box["y0"], box["x1"], box["y1"])


def _centre(rect) -> pymupdf.Point:
    return pymupdf.Point((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)


def _region_of(point: pymupdf.Point, boxes: list) -> int | None:
    """The smallest region that contains the point."""
    inside = [i for i, box in enumerate(boxes) if _rect(box).contains(point)]
    return min(inside, key=lambda i: _rect(boxes[i]).get_area(), default=None)


def _styled(words: list, spans: list) -> str:
    """The words with *italic* and **bold** marked, as the rules may be about them."""
    runs = []
    for word in words:
        x, y = _centre(word)
        flags = next(
            (flags for (x0, y0, x1, y1), flags in spans if x0 <= x <= x1 and y0 <= y <= y1), 0
        )
        mark = "*" * (bool(flags & _ITALIC) + 2 * bool(flags & _BOLD))
        if runs and runs[-1][0] == mark:
            runs[-1][1].append(word[4])
        else:
            runs.append((mark, [word[4]]))
    return " ".join(mark + " ".join(texts) + mark for mark, texts in runs)


def _pieces(page: pymupdf.Page, page_number: int, boxes: list) -> list[_Piece]:
    spans = [
        (span["bbox"], span["flags"])
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
    ]
    lines, tables = {}, {}
    for word in page.get_text("words"):
        word = (*word[:4], word[4].translate(_INVISIBLE), *word[5:])
        if not word[4]:
            continue
        region = _region_of(_centre(word), boxes)
        if region is not None and boxes[region].get("table"):
            tables.setdefault(region, []).append(word)
        else:
            lines.setdefault((word[5], word[6], region), []).append(word)

    pieces = []
    for (block, _, region), words in lines.items():
        kind = boxes[region]["boxclass"] if region is not None else "text"
        pieces.append(
            _Piece(
                rect=_bounds(words),
                kind=kind,
                text=_styled(words, spans),
                plain=" ".join(word[4] for word in words),
                group=(page_number, block, region),
            )
        )
    for region, words in tables.items():
        plain = " ".join(word[4] for word in words)
        pieces.append(
            _Piece(
                rect=_bounds(words),
                kind="table",
                text=(boxes[region]["table"].get("markdown") or plain).strip(),
                plain=plain,
                group=(page_number, "table", region),
            )
        )
    return pieces


def _bounds(words: list) -> pymupdf.Rect:
    return pymupdf.Rect(
        min(w[0] for w in words),
        min(w[1] for w in words),
        max(w[2] for w in words),
        max(w[3] for w in words),
    )


def _in_reading_order(pieces: list[_Piece], middle: float) -> list[_Piece]:
    # Running headers go first and footnotes and footers last, so that they don't break
    # a sentence which goes on in the next column.
    first = [p for p in pieces if p.kind == "page-header"]
    last = [p for p in pieces if p.kind in ("footnote", "page-footer")]
    pieces = [p for p in pieces if p not in first and p not in last]
    full = sorted(
        (
            p
            for p in pieces
            if p.rect.x0 < middle - _MIDDLE_MARGIN and p.rect.x1 > middle + _MIDDLE_MARGIN
        ),
        key=lambda p: (p.rect.y0, p.rect.x0),
    )
    waiting = [p for p in pieces if p not in full]
    ordered = []
    for separator in full + [None]:
        above = [p for p in waiting if separator is None or _comes_before(p, separator)]
        waiting = [p for p in waiting if p not in above]
        for column in (False, True):
            ordered += _top_down([p for p in above if (p.rect.x0 >= middle - _MIDDLE_MARGIN) == column])
        if separator:
            ordered.append(separator)
    return first + ordered + last


def _comes_before(piece: _Piece, separator: _Piece) -> bool:
    y = _centre(piece.rect).y
    # Also what is left of it on the same row, such as the bullet of a long line.
    return y < separator.rect.y0 or (
        y < separator.rect.y1 and piece.rect.x1 <= separator.rect.x0
    )


def _is_mark_of(mark: _Piece, line: _Piece) -> bool:
    return (
        len(mark.plain) <= _MARK_LENGTH
        and mark.rect.x1 <= line.rect.x0
        and mark.rect.y0 < _centre(line.rect).y < mark.rect.y1
    )


def _top_down(column: list[_Piece]) -> list[_Piece]:
    # By paragraph, not by line: the parts of a formula stay as they were written.
    groups: dict = {}
    for piece in column:
        groups.setdefault(piece.group, []).append(piece)
    return [
        piece
        for group in sorted(groups.values(), key=lambda g: min((p.rect.y0, p.rect.x0) for p in g))
        for piece in group
    ]


def _join(pieces: list[_Piece], markdown: bool) -> str:
    """Lines of a paragraph on consecutive lines, paragraphs separated by an empty one."""
    parts, previous = [], None
    for piece in pieces:
        text = piece.text if markdown else piece.plain
        if previous and _is_mark_of(previous, piece):
            parts.append(" " + text)
        elif previous and previous.group == piece.group:
            parts.append("\n" + text)
        else:
            heading = _HEADINGS.get(piece.kind, "") if markdown else ""
            parts.append(("\n\n" if parts else "") + heading + text)
        previous = piece
    return "".join(parts).replace("\x00", "")
