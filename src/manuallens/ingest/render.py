"""Render manual PDFs to page PNGs and write `pages.jsonl` (one PageRecord per page).

Run: uv run python -m manuallens.ingest.render
Resumable: pages whose PNG already exists are not re-rendered.
"""

from __future__ import annotations

import argparse
import json
import struct
from collections.abc import Iterable, Iterator
from pathlib import Path

import pymupdf
from pydantic import BaseModel

from manuallens.config import get_settings
from manuallens.ingest.download import pdf_path
from manuallens.ingest.manifest import ManualEntry, read_manifest

TEXT_LAYER_MIN_CHARS = 20


class PageRecord(BaseModel):
    """One rendered page. `page_number` is 1-based and matches the PDF's own page order."""

    manual_id: str
    model: str
    page_number: int
    image_path: str  # relative to the data directory, POSIX separators
    text: str
    width: int
    height: int
    has_text_layer: bool


def page_image_relpath(manual_id: str, page_number: int) -> str:
    """Zero-padded so files sort in page order: pages/<manual_id>/0007.png."""
    return f"pages/{manual_id}/{page_number:04d}.png"


def png_size(path: Path) -> tuple[int, int]:
    """Width and height from a PNG's IHDR chunk, without decoding the image."""
    with path.open("rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def render_manual(
    pdf: Path,
    entry: ManualEntry,
    data_dir: Path,
    dpi: int,
) -> Iterator[PageRecord]:
    """Render the selected pages of one manual, yielding a PageRecord per page."""
    with pymupdf.open(pdf) as doc:
        for page_number in entry.page_numbers(doc.page_count):
            page = doc[page_number - 1]
            rel = page_image_relpath(entry.manual_id, page_number)
            out = data_dir / rel
            if out.is_file():
                width, height = png_size(out)
            else:
                out.parent.mkdir(parents=True, exist_ok=True)
                pix = page.get_pixmap(dpi=dpi)
                tmp = out.with_name(out.stem + ".part.png")
                pix.save(tmp)
                tmp.replace(out)
                width, height = pix.width, pix.height
            text = page.get_text().strip()
            yield PageRecord(
                manual_id=entry.manual_id,
                model=entry.model,
                page_number=page_number,
                image_path=rel,
                text=text,
                width=width,
                height=height,
                has_text_layer=len(text) >= TEXT_LAYER_MIN_CHARS,
            )


def write_pages_jsonl(path: Path, records: Iterable[PageRecord]) -> int:
    """Write records atomically; returns how many were written."""
    tmp = path.with_suffix(".jsonl.part")
    n = 0
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r.model_dump(), ensure_ascii=False) + "\n")
            n += 1
    tmp.replace(path)
    return n


def read_pages_jsonl(path: Path) -> list[PageRecord]:
    with path.open(encoding="utf-8") as f:
        return [PageRecord.model_validate_json(line) for line in f if line.strip()]


def render_all(manifest_path: Path, pdf_dir: Path, data_dir: Path, dpi: int) -> list[PageRecord]:
    """Render every downloaded manual in manifest order. Missing PDFs are an error."""
    entries = read_manifest(manifest_path)
    missing = [e.manual_id for e in entries if not pdf_path(pdf_dir, e.manual_id).is_file()]
    if missing:
        raise FileNotFoundError(f"run the download step first; missing PDFs: {missing}")
    records: list[PageRecord] = []
    for entry in entries:
        recs = list(render_manual(pdf_path(pdf_dir, entry.manual_id), entry, data_dir, dpi))
        no_text = sum(not r.has_text_layer for r in recs)
        print(
            f"{entry.manual_id:28s} {len(recs):4d} pages  {no_text:3d} without text layer",
            flush=True,
        )
        records.extend(recs)
    return records


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=settings.manifest_path)
    parser.add_argument("--pdfs", type=Path, default=settings.pdf_dir)
    parser.add_argument("--data-dir", type=Path, default=settings.data_dir)
    parser.add_argument("--dpi", type=int, default=settings.render_dpi)
    args = parser.parse_args()
    records = render_all(args.manifest, args.pdfs, args.data_dir, args.dpi)
    out = args.data_dir / "pages.jsonl"
    n = write_pages_jsonl(out, records)
    no_text = sum(not r.has_text_layer for r in records)
    print(f"\n{n} pages from {len({r.manual_id for r in records})} manuals -> {out}")
    print(f"{no_text} pages ({no_text / max(n, 1):.1%}) have no text layer")


if __name__ == "__main__":
    main()
