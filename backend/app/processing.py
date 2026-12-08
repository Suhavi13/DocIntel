"""Turning a PDF into searchable chunks: extract text per page, then split it.

Kept free of any database or queue code, so it's easy to unit-test on its own.
"""
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class ProcessingError(Exception):
    """A problem with the document itself. Retrying won't help, so we fail immediately."""


@dataclass
class TextChunk:
    page_number: int  # 1-based
    text: str


def extract_pages(path: Path) -> list[str]:
    """Returns the text of each page (index 0 = page 1)."""
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ProcessingError("This PDF is password-protected")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfReadError as e:
        raise ProcessingError(f"This file couldn't be read as a PDF ({e})") from e
    return pages


def clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"-\n(\w)", r"\1", text)  # re-join words hyphenated across lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_text(text: str, size: int, overlap: int) -> list[str]:
    """Splits text into ~`size`-character pieces that overlap by ~`overlap` characters.

    We cut at a paragraph, sentence or word boundary near the limit rather than
    mid-word. The overlap means a sentence that straddles two chunks still
    appears whole in at least one of them, which helps search.
    """
    if len(text) <= size:
        return [text] if text else []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[start:end]
            for sep in ("\n\n", ". ", "\n", " "):
                cut = window.rfind(sep)
                if cut > size // 2:  # only accept a boundary in the second half
                    end = start + cut + len(sep)
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        # Step back by `overlap`, then forward to the next word start.
        next_start = max(end - overlap, start + 1)
        space = text.find(" ", next_start)
        start = space + 1 if 0 <= space < end else next_start
    return chunks


def chunk_pages(pages: list[str], size: int, overlap: int) -> list[TextChunk]:
    """Chunks never cross a page boundary, so every chunk maps to exactly one
    page. That's what makes our citations ("page 4") precise."""
    out = []
    for i, raw in enumerate(pages, start=1):
        for piece in split_text(clean(raw), size, overlap):
            out.append(TextChunk(page_number=i, text=piece))
    return out
