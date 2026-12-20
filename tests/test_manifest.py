import pytest
from pydantic import ValidationError

from manuallens.ingest.manifest import ManualEntry, parse_page_range, read_manifest, write_manifest


def test_page_range_empty_means_all():
    assert parse_page_range("", 4) == [1, 2, 3, 4]


def test_page_range_spans_and_singles():
    assert parse_page_range("1-3, 5, 7-8", 10) == [1, 2, 3, 5, 7, 8]


@pytest.mark.parametrize("spec", ["0-2", "3-2", "1-11", "12"])
def test_page_range_rejects_out_of_bounds(spec):
    with pytest.raises(ValueError):
        parse_page_range(spec, 10)


def test_manual_id_must_be_safe():
    with pytest.raises(ValidationError):
        ManualEntry(
            manual_id="Bad ID/..",
            title="t",
            brand="b",
            model="m",
            category="c",
            source_url="https://x",
        )


def test_round_trip_and_duplicate_check(tmp_path):
    e = ManualEntry(
        manual_id="a_1",
        title="T, with comma",
        brand="B",
        model="M",
        category="c",
        source_url="https://x/a.pdf",
        pages="1-2",
    )
    path = tmp_path / "m.csv"
    write_manifest(path, [e])
    assert read_manifest(path) == [e]
    write_manifest(path, [e, e])
    with pytest.raises(ValueError, match="duplicate"):
        read_manifest(path)
