"""The gold test set: `data/gold/questions.jsonl`, one GoldQuestion per line."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, model_validator

QuestionType = Literal["text", "table", "diagram", "error_code", "unanswerable", "photo"]
Split = Literal["dev", "test"]


class GoldQuestion(BaseModel):
    """PRD section 9 fields, plus `verified` (owner has checked it) and `smoke` (in the
    fixed 20-question development subset). `gold_pages` are 1-based PDF page indices
    within `manual_id`; any one of them is a correct retrieval."""

    id: str
    question: str
    type: QuestionType
    manual_id: str | None
    gold_pages: list[int]
    reference_answer: str
    numeric_values: list[str] = []
    split: Split
    photo_path: str | None = None
    verified: bool = False
    smoke: bool = False

    @model_validator(mode="after")
    def _consistent(self) -> GoldQuestion:
        if self.type == "unanswerable":
            if self.gold_pages:
                raise ValueError(f"{self.id}: unanswerable questions have no gold pages")
        else:
            if not self.manual_id or not self.gold_pages:
                raise ValueError(f"{self.id}: answerable questions need manual_id and gold_pages")
            if any(p < 1 for p in self.gold_pages):
                raise ValueError(f"{self.id}: page numbers are 1-based")
        if (self.type == "photo") != (self.photo_path is not None):
            raise ValueError(
                f"{self.id}: photo_path is required for, and only for, photo questions"
            )
        if self.smoke and self.split != "dev":
            raise ValueError(f"{self.id}: smoke questions must come from the dev split")
        return self

    @property
    def gold_keys(self) -> set[tuple[str, int]]:
        return {(self.manual_id, p) for p in self.gold_pages} if self.manual_id else set()


def read_gold(path: Path) -> list[GoldQuestion]:
    with path.open(encoding="utf-8") as f:
        questions = [GoldQuestion.model_validate_json(line) for line in f if line.strip()]
    ids = [q.id for q in questions]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate question ids in gold set")
    return questions


def select_split(questions: list[GoldQuestion], split: str) -> list[GoldQuestion]:
    if split == "all":
        return questions
    if split == "smoke":
        return [q for q in questions if q.smoke]
    return [q for q in questions if q.split == split]
