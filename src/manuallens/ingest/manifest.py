"""Read and write `data/manifest.csv`, the committed list of manuals."""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import BaseModel, field_validator

FIELDS = [
    "manual_id",
    "title",
    "brand",
    "model",
    "category",
    "source_url",
    "downloaded_on",
    "pages",
]


class ManualEntry(BaseModel):
    """One manual. `pages` optionally limits rendering to a range such as "1-41"."""

    manual_id: str
    title: str
    brand: str
    model: str
    category: str
    source_url: str
    downloaded_on: str = ""
    pages: str = ""

    @field_validator("manual_id")
    @classmethod
    def _safe_id(cls, value: str) -> str:
        if not value or not all(c.isalnum() or c == "_" for c in value) or value != value.lower():
            raise ValueError(f"manual_id must be lowercase letters, digits or _: {value!r}")
        return value

    def page_numbers(self, page_count: int) -> list[int]:
        """1-based page numbers to use, honouring `pages` (e.g. "1-41", "3,5-7")."""
        return parse_page_range(self.pages, page_count)


def parse_page_range(spec: str, page_count: int) -> list[int]:
    """Parse "1-41" or "1,3,5-7" into sorted 1-based page numbers; empty means all pages."""
    if not spec.strip():
        return list(range(1, page_count + 1))
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            lo, hi = int(lo_s), int(hi_s)
        else:
            lo = hi = int(part)
        if lo < 1 or hi < lo or hi > page_count:
            raise ValueError(f"page range {part!r} is outside 1..{page_count}")
        pages.update(range(lo, hi + 1))
    return sorted(pages)


def read_manifest(path: Path) -> list[ManualEntry]:
    """Load the manifest; manual_ids must be unique."""
    with path.open(newline="", encoding="utf-8") as f:
        entries = [
            ManualEntry(**{k: (v or "") for k, v in row.items()}) for row in csv.DictReader(f)
        ]
    ids = [e.manual_id for e in entries]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate manual_id in manifest: {sorted(dupes)}")
    return entries


def write_manifest(path: Path, entries: list[ManualEntry]) -> None:
    """Write the manifest back with a stable column order and LF line endings."""
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for e in entries:
            writer.writerow(e.model_dump())
