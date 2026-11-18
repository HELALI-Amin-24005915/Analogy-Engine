"""Deterministic scoring for explicit quantitative development cases, not discovery."""

import hashlib
import json
import math
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BenchmarkCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    question: str
    expected_ratio: float = Field(allow_inf_nan=False)
    expected_transfer: bool
    rationale: str
    sources: list[str]


class BenchmarkAnswer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    case_id: str
    ratio: float = Field(allow_inf_nan=False)
    transfer_supported: bool
    explanation: str


class CaseResult(BaseModel):
    case_id: str
    status: Literal["correct", "incorrect", "missing"]
    numeric_correct: bool
    transfer_correct: bool


def load_cases(path: Path) -> tuple[list[BenchmarkCase], str]:
    raw = path.read_bytes()
    cases = [BenchmarkCase.model_validate(item) for item in json.loads(raw)["cases"]]
    if not cases or len({case.id for case in cases}) != len(cases):
        raise ValueError("Corpus must have nonempty, unique case IDs.")
    return cases, hashlib.sha256(raw).hexdigest()


def score_answers(cases: list[BenchmarkCase], answers: list[BenchmarkAnswer]) -> list[CaseResult]:
    """Missing cases count as failures; reject duplicate or foreign answers.

    Numeric tolerance: relative 1e-6, absolute 1e-9. Explanation quality and
    scientific novelty are deliberately not scored by a model or keyword matching.
    """
    by_id = {answer.case_id: answer for answer in answers}
    if len(by_id) != len(answers):
        raise ValueError("Duplicate answer IDs.")
    if set(by_id) - {case.id for case in cases}:
        raise ValueError("Unknown answer IDs.")
    results = []
    for case in cases:
        answer = by_id.get(case.id)
        numeric = answer is not None and math.isclose(
            answer.ratio, case.expected_ratio, rel_tol=1e-6, abs_tol=1e-9
        )
        transfer = answer is not None and answer.transfer_supported == case.expected_transfer
        results.append(
            CaseResult(
                case_id=case.id,
                status="missing"
                if answer is None
                else "correct"
                if numeric and transfer
                else "incorrect",
                numeric_correct=numeric,
                transfer_correct=transfer,
            )
        )
    return results
