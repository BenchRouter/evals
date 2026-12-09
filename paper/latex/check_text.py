#!/usr/bin/env python3
"""Check the paper's prose, captions, and table rows against the built PDF."""

import argparse
import re
import string
import sys
import unicodedata
from pathlib import Path

import pymupdf


HERE = Path(__file__).resolve().parent
WINDOW = 8
ESCAPE_MARKERS = {char: chr(0xE000 + ord(char)) for char in string.punctuation}
DECODE_ESCAPES = str.maketrans({marker: char for char, marker in ESCAPE_MARKERS.items()})


def normalize(text):
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans({
        "’": "'", "‘": "'", "“": '"', "”": '"',
        "‐": "-", "‑": "-", "–": "-", "—": "-", "−": "-", "\u00ad": "",
    }))
    # A PDF line break can remove a printed or discretionary hyphen.
    text = re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)", "", text)
    text = re.sub(r"(?<=\w)-(?=\w)", "", text)
    return " ".join(text.split())


def protect_escapes(text, *, table=False):
    """Keep escaped punctuation out of the inline Markdown parser."""
    parts = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "`":
            end = text.find("`", index + 1)
            if end > index + 1:
                span = text[index:end + 1]
                parts.append(span.replace(r"\|", ESCAPE_MARKERS["|"]) if table else span)
                index = end + 1
                continue
        if char == "\\":
            marker = ESCAPE_MARKERS.get(text[index + 1:index + 2])
            if marker is not None:
                parts.append(marker)
                index += 2
                continue
        parts.append(char)
        index += 1
    return "".join(parts)


def strip_markup(text):
    text = protect_escapes(text)
    # Hold code spans aside so emphasis around them is stripped and asterisks inside them are kept.
    spans = []

    def hold(match):
        spans.append(match.group(1))
        return chr(0xF000 + len(spans) - 1)

    text = re.sub(r"`([^`]+)`", hold, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = text.translate({0xF000 + index: span for index, span in enumerate(spans)})
    return normalize(text.translate(DECODE_ESCAPES))


def read_markdown(path):
    prose, captions, tables = [], [], []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8").strip()):
        if block.startswith("!["):
            continue
        if block.startswith("|"):
            rows = [protect_escapes(line, table=True).strip("|").split("|") for line in block.splitlines()]
            tables.append([strip_markup(" ".join(cells)) for cells in rows[:1] + rows[2:]])
        elif re.match(r"\*(?:Figure|Table) \d+\.", block):
            captions.append(strip_markup(block[1:-1]))
        else:
            for paragraph in block.splitlines() if block.startswith("- ") else [block]:
                paragraph = re.sub(r"^(?:#{1,6} |- )", "", paragraph)
                prose.append(strip_markup(paragraph))
    return prose, captions, tables


def read_pdf(path):
    pages = []
    with pymupdf.open(path) as document:
        latex_pdf = any(
            "LMRoman" in font[3] for font in document[0].get_fonts()
        )
        for page in document:
            lines = []
            for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
                for line in block["lines"]:
                    # Matplotlib's vector figures can add searchable plot labels.
                    text = "".join(
                        span["text"] for span in line["spans"]
                        if not latex_pdf or not span["font"].replace(" ", "").startswith(
                            ("InterTight", "DejaVuSans")
                        )
                    ).strip()
                    if text == str(page.number + 1) and line["bbox"][1] > 0.92 * page.rect.height:
                        continue
                    if text:
                        lines.append(text)
            pages.append(normalize("\n".join(lines)))
    return pages


def missing_sequences(paragraph, pdf_windows, pdf_text):
    words = paragraph.split()
    if len(words) < WINDOW:
        if f" {paragraph} " not in pdf_text:
            yield paragraph
        return

    first_missing = None
    count = len(words) - WINDOW + 1
    for start in range(count):
        found = tuple(words[start:start + WINDOW]) in pdf_windows
        if not found and first_missing is None:
            first_missing = start
        elif found and first_missing is not None:
            yield " ".join(words[first_missing:start + WINDOW - 1])
            first_missing = None
    if first_missing is not None:
        yield " ".join(words[first_missing:])


def check_tables(pages, tables):
    mismatches = []
    for number, rows in enumerate(tables, start=1):
        caption = f" Table {number}. "
        for page in pages:
            before, found, _ = f" {page} ".partition(caption)
            if found:
                break
        else:
            mismatches.append(f"Table {number}: caption missing from PDF.")
            continue

        # The table is set immediately above its caption, in row order.
        region_size = sum(len(row.split()) for row in rows) + 32
        region = " " + " ".join(before.split()[-region_size:]) + " "
        for row_number, row in enumerate(rows, start=1):
            position = region.find(f" {row} ")
            if position == -1:
                mismatches.append(f"Table {number}, row {row_number}: {row}")
            else:
                region = region[position + len(row) + 1:]
    return mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, default=HERE / "paper-arxiv.pdf")
    parser.add_argument("--markdown", type=Path, default=HERE.parent / "paper.md")
    args = parser.parse_args()

    try:
        prose, captions, tables = read_markdown(args.markdown)
        pages = read_pdf(args.pdf)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1

    full_text = " " + " ".join(pages) + " "
    body_text = full_text
    # Remove floats so a top-of-page float does not interrupt a continued paragraph.
    for caption in captions:
        body_text = body_text.replace(f" {caption} ", " ")
    for rows in tables:
        body_text = body_text.replace(" " + " ".join(rows) + " ", " ")

    missing = []
    for paragraphs, text in ((prose, body_text), (captions, full_text)):
        words = text.split()
        windows = set(zip(*(words[offset:] for offset in range(WINDOW))))
        for paragraph in paragraphs:
            missing.extend(missing_sequences(paragraph, windows, text))

    # Order: each prose paragraph must start after the previous one in the PDF body text.
    out_of_order, cursor = [], 0
    for paragraph in prose:
        head = " " + " ".join(paragraph.split()[:WINDOW]) + " "
        position = body_text.find(head, cursor)
        if position == -1:
            if body_text.find(head) != -1:
                out_of_order.append(paragraph[:80])
            continue
        cursor = position + 1
    for paragraph in out_of_order:
        print(f"Out of order: {paragraph}")

    mismatches = check_tables(pages, tables)
    for sequence in missing:
        print(f"Missing outside tables: {sequence}")
    for mismatch in mismatches:
        print(mismatch)
    status = "FAIL" if missing or mismatches or out_of_order else "PASS"
    print(f"{status}: {len(missing)} missing sequences outside tables; "
          f"{len(mismatches)} table mismatches; {len(out_of_order)} paragraphs out of order.")
    return int(bool(missing or mismatches or out_of_order))


if __name__ == "__main__":
    sys.exit(main())
