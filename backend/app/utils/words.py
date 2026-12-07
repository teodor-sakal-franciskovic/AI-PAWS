"""Word counting and word limits of an assignment."""

import re

from ..exceptions import ApiError

# PDF extraction isn't exact, so a PDF may miss the limits by this much.
PDF_TOLERANCE_PERCENT = 10

# Section number in front of a heading: "5.", "2.1", "V."
_SECTION_NUMBER = re.compile(r"^(?:\d+(?:\.\d+)*|[IVXL]+)\.?[ \t]+")


def _heading_names(pattern: str) -> re.Pattern:
    # Headings are compared without spaces, because extraction splits words written in
    # small capitals ("L ITERATURA").
    return re.compile(pattern.replace(" ", ""))


_REFERENCES_HEADING = _heading_names(
    r"literatura(?: i izvori)?"
    r"|(?:popis|spisak)(?: korišćene| korištene| korišćenih| korištenih| citirane)?"
    r" (?:literature|literatura|izvora|referenci)"
    r"|(?:korišćena|korištena|citirana) literatura"
    r"|(?:korišćeni|korišteni) izvori|izvori(?: i literatura)?"
    r"|references?(?: list)?|bibliografija|bibliography|works cited"
    r"|литература|списак литературе|извори"
)

_FIRST_REFERENCE = re.compile(r"[\s*_]*\[1\]")

_LISTED = r"(?:slika|tabela|tablica|grafikona|grafika|dijagrama|figures|tables|слика|табела)"
_LIST_OF_FIGURES_HEADING = _heading_names(
    rf"(?:spisak|popis|lista|list of|списак) {_LISTED}(?: (?:i|and) {_LISTED})?"
)

# "Slika 1", "TABELA 2.1", "Table IV". Capitalised, as captions are; capitals may be
# split ("T ABELA") like in headings.
_CAPTION_START = re.compile(
    r"^[ \t#>*_]*(?:Slika|S ?LIKA|Sl\.|Tabela|T ?ABELA|Tablica|Grafik|Grafikon|Dijagram"
    r"|Figure|F ?IGURE|Fig\.|Table|T ?ABLE|Chart|Слика|Табела)"
    r"[ \t*_]*(?:\d+(?:\.\d+)*|[IVXL]+(?![^\W\d_]))"
)
_CAPTION_PUNCTUATION = re.compile(r"[ \t*_]*[.:\-–—](?=[ \t*_\r]|$)")
_DOT_LEADERS = re.compile(r"\.{4,}|(?:\. ){4,}|…")


def count_words(text: str) -> int:
    """A word is anything between whitespace that contains a letter or a digit."""
    return sum(1 for token in text.split() if any(char.isalnum() for char in token))


def _is_heading(line: str, names: re.Pattern) -> bool:
    """Whether the whole line is one of the headings, numbered or not."""
    text = line.replace("*", "").replace("_", "").lstrip(" \t#>").rstrip(" \t\r:")
    # Both readings are tried: in "I ZVORI" the I is not a section number.
    for candidate in (text, _SECTION_NUMBER.sub("", text)):
        if candidate[:1].isupper() and names.fullmatch("".join(candidate.split()).casefold()):
            return True
    return False


def is_references_heading(line: str) -> bool:
    return _is_heading(line, _REFERENCES_HEADING)


def without_references(text: str) -> str:
    """The text before the reference list.

    A heading counts if it is in the second half or the list starting with [1] follows,
    so a table of contents that names the references doesn't cut away the whole paper.
    """
    start, cut = 0, len(text)
    for line in text.split("\n"):
        end = start + len(line) + 1
        if is_references_heading(line) and (
            start > len(text) / 2 or _FIRST_REFERENCE.match(text, end)
        ):
            cut = start
        start = end
    return text[:cut]


def _caption_title(line: str, starts_paragraph: bool) -> str | None:
    """What follows the number if the line is a caption, otherwise None."""
    match = _CAPTION_START.match(line)
    if not match:
        return None
    rest = line[match.end() :]
    punctuation = _CAPTION_PUNCTUATION.match(rest)
    if punctuation:
        return rest[punctuation.end() :].strip(" \t\r*_")
    # Without punctuation ("Slika 1 Dijagram toka") a caption is told from a sentence
    # ("Slika 1 prikazuje") by standing on its own and going on with a capital.
    title = rest.strip(" \t\r*_")
    if starts_paragraph and (not title or (rest[0] in " \t*_" and title[0].isupper())):
        return title
    return None


def without_tables_and_captions(markdown_text: str) -> str:
    """Without tables, captions of figures and tables, and the lists of them."""
    kept = []
    in_list = False
    title_may_follow = False
    starts_paragraph = True
    for line in markdown_text.split("\n"):
        row = line.strip()
        if _is_heading(line, _LIST_OF_FIGURES_HEADING):
            in_list = True
            continue
        if in_list:
            if not row or _CAPTION_START.match(line) or _DOT_LEADERS.search(line):
                continue
            in_list = False
            starts_paragraph = True
        if title_may_follow and row:
            title_may_follow = False
            # "TABLE I" can stand alone, with the title in capitals under it.
            if row.strip("*_# ").isupper():
                starts_paragraph = True
                continue
        # Extraction writes every table row as |a|b|.
        if row.startswith("|") and row.endswith("|"):
            starts_paragraph = True
            continue
        title = _caption_title(line, starts_paragraph)
        if title is not None:
            title_may_follow = not title
            starts_paragraph = True
            continue
        kept.append(line)
        starts_paragraph = not row
    return "\n".join(kept)


def count_pdf_words(paper_text: str) -> int:
    # A word split at the end of a line ("stra-\nnica") is one word.
    paper_text = re.sub(r"(?<=[^\W\d_])-\n(?=[a-zčćšžđ])", "", paper_text)
    return count_words(without_tables_and_captions(without_references(paper_text)))


def check_pdf_word_limits(
    markdown_text: str, min_words: int | None, max_words: int | None
) -> int:
    """Raises 400 WORD_COUNT_OUT_OF_RANGE; returns the number of counted words."""
    words = count_pdf_words(markdown_text)
    too_short = min_words is not None and words * 100 < min_words * (
        100 - PDF_TOLERANCE_PERCENT
    )
    too_long = max_words is not None and words * 100 > max_words * (
        100 + PDF_TOLERANCE_PERCENT
    )
    if too_short or too_long:
        raise ApiError(
            400,
            "WORD_COUNT_OUT_OF_RANGE",
            "The paper is too short." if too_short else "The paper is too long.",
            data={
                "word_count": words,
                "min_words": min_words,
                "max_words": max_words,
                "tolerance_percent": PDF_TOLERANCE_PERCENT,
            },
        )
    return words
