"""Types shared by every retriever, so the baseline and the visual system are interchangeable."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict


class RetrievedPage(BaseModel):
    """One ranked page. `page_number` is the 1-based PDF page index."""

    model_config = ConfigDict(frozen=True)

    manual_id: str
    page_number: int
    score: float

    @property
    def key(self) -> tuple[str, int]:
        return (self.manual_id, self.page_number)


class PageRetriever(Protocol):
    """What the evaluation harness and the API call: top-k pages for a text query."""

    def search(
        self, query: str, top_k: int = 5, manual_id: str | None = None
    ) -> list[RetrievedPage]: ...
