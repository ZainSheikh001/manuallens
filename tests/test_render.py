from pathlib import Path

import pymupdf
import pytest

from manuallens.ingest.manifest import ManualEntry, write_manifest
from manuallens.ingest.render import (
    PageRecord,
    png_size,
    read_pages_jsonl,
    render_all,
    render_manual,
    write_pages_jsonl,
)

# US Letter in points: 612 x 792. At 150 DPI that is 1275 x 1650 pixels.
LETTER = (612, 792)


def _make_pdf(path: Path, texts: list[str]) -> Path:
    """Tiny PDF: one Letter page per entry; an empty string makes a page with no text."""
    doc = pymupdf.open()
    for t in texts:
        page = doc.new_page(width=LETTER[0], height=LETTER[1])
        if t:
            page.insert_text((72, 72), t, fontsize=12)
        else:
            page.draw_rect(pymupdf.Rect(100, 100, 300, 300), fill=(0, 0, 0))  # a "drawing"
    doc.save(path)
    doc.close()
    return path


def _entry(pages: str = "") -> ManualEntry:
    return ManualEntry(
        manual_id="acme_x1",
        title="Acme X1",
        brand="Acme",
        model="X1",
        category="washing_machine",
        source_url="https://example.test/x1.pdf",
        pages=pages,
    )


TEXTS = [
    "Error code E24: drain pump blocked. Check the filter.",
    "",
    "Torque for the drum bolts is 12 N.m (106 lbf.in).",
]


def test_numbering_filenames_and_dpi(tmp_path):
    pdf = _make_pdf(tmp_path / "x1.pdf", TEXTS)
    recs = list(render_manual(pdf, _entry(), tmp_path, dpi=150))
    assert [r.page_number for r in recs] == [1, 2, 3]
    assert [r.image_path for r in recs] == [
        "pages/acme_x1/0001.png",
        "pages/acme_x1/0002.png",
        "pages/acme_x1/0003.png",
    ]
    for r in recs:
        assert (r.width, r.height) == (1275, 1650)
        assert png_size(tmp_path / r.image_path) == (1275, 1650)
        assert r.model == "X1"


@pytest.mark.parametrize("dpi", [72, 100])
def test_pixel_size_follows_dpi(tmp_path, dpi):
    pdf = _make_pdf(tmp_path / "x1.pdf", TEXTS[:1])
    (rec,) = render_manual(pdf, _entry(), tmp_path, dpi=dpi)
    assert (rec.width, rec.height) == (round(612 * dpi / 72), round(792 * dpi / 72))


def test_text_extraction_and_text_layer(tmp_path):
    pdf = _make_pdf(tmp_path / "x1.pdf", TEXTS)
    recs = list(render_manual(pdf, _entry(), tmp_path, dpi=72))
    assert "E24" in recs[0].text and recs[0].text == recs[0].text.strip()
    assert recs[0].has_text_layer is True
    assert recs[1].text == "" and recs[1].has_text_layer is False
    assert "12 N.m" in recs[2].text


def test_short_text_is_not_a_text_layer(tmp_path):
    pdf = _make_pdf(tmp_path / "x1.pdf", ["Fig. 3"])  # under 20 characters
    (rec,) = render_manual(pdf, _entry(), tmp_path, dpi=72)
    assert rec.has_text_layer is False


def test_page_range_keeps_original_numbers(tmp_path):
    pdf = _make_pdf(tmp_path / "x1.pdf", TEXTS)
    recs = list(render_manual(pdf, _entry(pages="2-3"), tmp_path, dpi=72))
    assert [r.page_number for r in recs] == [2, 3]
    assert not (tmp_path / "pages/acme_x1/0001.png").exists()


def test_resume_skips_existing_images(tmp_path):
    pdf = _make_pdf(tmp_path / "x1.pdf", TEXTS)
    first = list(render_manual(pdf, _entry(), tmp_path, dpi=72))
    img = tmp_path / first[0].image_path
    mtime = img.stat().st_mtime_ns
    second = list(render_manual(pdf, _entry(), tmp_path, dpi=72))
    assert img.stat().st_mtime_ns == mtime
    assert second == first


def test_jsonl_round_trip(tmp_path):
    pdf = _make_pdf(tmp_path / "x1.pdf", TEXTS)
    recs = list(render_manual(pdf, _entry(), tmp_path, dpi=72))
    out = tmp_path / "pages.jsonl"
    assert write_pages_jsonl(out, recs) == 3
    back = read_pages_jsonl(out)
    assert back == recs
    assert all(isinstance(r, PageRecord) for r in back)


def test_render_all_requires_downloads(tmp_path):
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [_entry()])
    with pytest.raises(FileNotFoundError, match="acme_x1"):
        render_all(manifest, tmp_path / "pdfs", tmp_path, dpi=72)
    (tmp_path / "pdfs").mkdir()
    _make_pdf(tmp_path / "pdfs" / "acme_x1.pdf", TEXTS)
    recs = render_all(manifest, tmp_path / "pdfs", tmp_path, dpi=72)
    assert len(recs) == 3
