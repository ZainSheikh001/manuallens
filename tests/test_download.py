import datetime as dt
from pathlib import Path

import httpx
import pytest

from manuallens.ingest.download import (
    NotAPdfError,
    download_all,
    download_one,
    is_valid_pdf,
    pdf_path,
)
from manuallens.ingest.manifest import ManualEntry, read_manifest, write_manifest

PDF_BYTES = b"%PDF-1.7\n% tiny fake pdf body\n%%EOF\n"


def _entry(manual_id: str = "acme_x1", url: str = "https://example.test/x1.pdf") -> ManualEntry:
    return ManualEntry(
        manual_id=manual_id,
        title="Acme X1 Service Manual",
        brand="Acme",
        model="X1",
        category="air_conditioner",
        source_url=url,
    )


def _client(routes: dict[str, tuple[int, bytes, str]], calls: list[str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        status, body, ctype = routes[str(request.url)]
        return httpx.Response(status, content=body, headers={"content-type": ctype})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_writes_valid_pdf(tmp_path):
    calls: list[str] = []
    client = _client({"https://example.test/x1.pdf": (200, PDF_BYTES, "application/pdf")}, calls)
    assert download_one(_entry(), tmp_path, client) is True
    target = pdf_path(tmp_path, "acme_x1")
    assert target.read_bytes() == PDF_BYTES
    assert is_valid_pdf(target)
    assert not list(tmp_path.glob("*.part"))


def test_skips_existing_valid_pdf(tmp_path):
    pdf_path(tmp_path, "acme_x1").write_bytes(PDF_BYTES)
    calls: list[str] = []
    client = _client({}, calls)
    assert download_one(_entry(), tmp_path, client) is False
    assert calls == []


def test_redownloads_corrupt_file(tmp_path):
    pdf_path(tmp_path, "acme_x1").write_bytes(b"<html>oops</html>")
    calls: list[str] = []
    client = _client({"https://example.test/x1.pdf": (200, PDF_BYTES, "application/pdf")}, calls)
    assert download_one(_entry(), tmp_path, client) is True
    assert is_valid_pdf(pdf_path(tmp_path, "acme_x1"))


def test_rejects_non_pdf_response(tmp_path):
    calls: list[str] = []
    client = _client(
        {"https://example.test/x1.pdf": (200, b"<html>login</html>", "text/html")}, calls
    )
    with pytest.raises(NotAPdfError):
        download_one(_entry(), tmp_path, client)
    assert not pdf_path(tmp_path, "acme_x1").exists()


def test_download_all_records_date_and_reports_failures(tmp_path):
    manifest = tmp_path / "manifest.csv"
    write_manifest(
        manifest,
        [
            _entry("good_one", "https://example.test/good.pdf"),
            _entry("bad_one", "https://example.test/bad.pdf"),
        ],
    )
    calls: list[str] = []
    client = _client(
        {
            "https://example.test/good.pdf": (200, PDF_BYTES, "application/pdf"),
            "https://example.test/bad.pdf": (404, b"missing", "text/plain"),
        },
        calls,
    )
    status = download_all(manifest, tmp_path / "pdfs", client, today=dt.date(2026, 12, 21))
    assert status["good_one"] == "downloaded"
    assert status["bad_one"].startswith("failed")
    rows = {e.manual_id: e for e in read_manifest(manifest)}
    assert rows["good_one"].downloaded_on == "2026-12-21"
    assert rows["bad_one"].downloaded_on == ""

    # A second run fetches nothing and keeps the original date.
    calls.clear()
    status = download_all(manifest, tmp_path / "pdfs", client, today=dt.date(2027, 1, 1))
    assert status["good_one"] == "exists"
    assert calls == ["https://example.test/bad.pdf"]
    assert read_manifest(manifest)[0].downloaded_on == "2026-12-21"


def test_committed_manifest_is_valid():
    manifest = Path(__file__).resolve().parents[1] / "data" / "manifest.csv"
    entries = read_manifest(manifest)
    assert 20 <= len(entries) <= 30
    assert all(e.source_url.startswith("https://") for e in entries)
