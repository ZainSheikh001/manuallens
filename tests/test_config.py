from pathlib import Path

import pytest
from pydantic import ValidationError

from manuallens.config import Settings


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch, tmp_path):
    # Run each test from an empty folder so a developer's real .env is never read.
    monkeypatch.chdir(tmp_path)
    for name in (
        "GEMINI_API_KEY",
        "GEMINI_ANSWER_MODEL",
        "GEMINI_JUDGE_MODEL",
        "QDRANT_URL",
        "QDRANT_API_KEY",
        "DATA_DIR",
        "RENDER_DPI",
        "REFUSAL_THRESHOLD",
        "ALLOWED_ORIGINS",
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults():
    s = Settings()
    assert s.qdrant_url == "http://localhost:6333"
    assert s.render_dpi == 150
    assert s.gemini_api_key is None
    assert s.data_dir == Path("./data")
    assert s.pages_dir == Path("./data/pages")
    assert s.origins == ["http://localhost:3000"]


def test_reads_env(monkeypatch):
    monkeypatch.setenv("RENDER_DPI", "200")
    monkeypatch.setenv("GEMINI_API_KEY", "secret-value")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.example, https://b.example ,")
    s = Settings()
    assert s.render_dpi == 200
    assert s.gemini_api_key is not None
    assert s.gemini_api_key.get_secret_value() == "secret-value"
    assert "secret-value" not in repr(s)
    assert s.origins == ["https://a.example", "https://b.example"]


def test_empty_strings_become_none(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_ANSWER_MODEL", "")
    s = Settings()
    assert s.gemini_api_key is None
    assert s.gemini_answer_model is None


def test_reads_dotenv_file(tmp_path):
    (tmp_path / ".env").write_text("RENDER_DPI=72\nQDRANT_URL=http://q:6333\n", encoding="utf-8")
    s = Settings()
    assert s.render_dpi == 72
    assert s.qdrant_url == "http://q:6333"


def test_rejects_bad_dpi(monkeypatch):
    monkeypatch.setenv("RENDER_DPI", "5")
    with pytest.raises(ValidationError):
        Settings()


def test_env_example_parses(monkeypatch):
    # The committed .env.example must load cleanly as a real .env.
    example = Path(__file__).resolve().parents[1] / ".env.example"
    monkeypatch.chdir(example.parent)
    s = Settings(_env_file=example)
    assert s.render_dpi == 150
    assert s.gemini_api_key is None
    assert s.origins == ["http://localhost:3000"]
