"""Download every manual in the manifest: verify the %PDF header, skip existing files.

Run: uv run python -m manuallens.ingest.download
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
from pathlib import Path

import httpx

from manuallens.config import get_settings
from manuallens.ingest.manifest import ManualEntry, read_manifest, write_manifest

log = logging.getLogger(__name__)

USER_AGENT = "ManualLens/0.1 (manual corpus builder)"
PDF_MAGIC = b"%PDF"


class NotAPdfError(RuntimeError):
    """The server answered, but not with a PDF (e.g. an HTML error page)."""


def pdf_path(pdf_dir: Path, manual_id: str) -> Path:
    return pdf_dir / f"{manual_id}.pdf"


def is_valid_pdf(path: Path) -> bool:
    """A file counts as downloaded only if it exists and starts with %PDF."""
    if not path.is_file() or path.stat().st_size < len(PDF_MAGIC):
        return False
    with path.open("rb") as f:
        return f.read(len(PDF_MAGIC)) == PDF_MAGIC


def download_one(entry: ManualEntry, pdf_dir: Path, client: httpx.Client) -> bool:
    """Download one manual. Returns True if it was fetched, False if it was already there.

    The file is written to a temporary name first and renamed only after the
    header check passes, so an interrupted download never looks complete.
    """
    target = pdf_path(pdf_dir, entry.manual_id)
    if is_valid_pdf(target):
        return False
    pdf_dir.mkdir(parents=True, exist_ok=True)
    response = client.get(entry.source_url)
    response.raise_for_status()
    data = response.content
    if not data.startswith(PDF_MAGIC):
        raise NotAPdfError(
            f"{entry.manual_id}: expected a PDF from {entry.source_url}, "
            f"got {response.headers.get('content-type', 'unknown')}"
        )
    tmp = target.with_suffix(".pdf.part")
    tmp.write_bytes(data)
    tmp.replace(target)
    return True


def download_all(
    manifest_path: Path,
    pdf_dir: Path,
    client: httpx.Client,
    today: dt.date | None = None,
) -> dict[str, str]:
    """Download every manual; record the date on new downloads. Returns id -> status."""
    entries = read_manifest(manifest_path)
    stamp = (today or dt.date.today()).isoformat()
    status: dict[str, str] = {}
    changed = False
    for entry in entries:
        try:
            fetched = download_one(entry, pdf_dir, client)
        except (httpx.HTTPError, NotAPdfError) as exc:
            status[entry.manual_id] = f"failed: {exc}"
            log.error("download failed for %s: %s", entry.manual_id, exc)
            continue
        status[entry.manual_id] = "downloaded" if fetched else "exists"
        if fetched:
            entry.downloaded_on = stamp
            changed = True
    if changed:
        write_manifest(manifest_path, entries)
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    settings = get_settings()
    parser.add_argument("--manifest", type=Path, default=settings.manifest_path)
    parser.add_argument("--out", type=Path, default=settings.pdf_dir)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines print signed URLs
    headers = {"User-Agent": USER_AGENT}
    with httpx.Client(headers=headers, follow_redirects=True, timeout=180) as client:
        status = download_all(args.manifest, args.out, client)
    for manual_id, state in status.items():
        print(f"{manual_id:28s} {state}")
    failed = [m for m, s in status.items() if s.startswith("failed")]
    print(f"\n{len(status) - len(failed)}/{len(status)} manuals available in {args.out}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
