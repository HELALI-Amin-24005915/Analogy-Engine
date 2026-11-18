"""Prevent benchmark score inflation through omitted cases, duplicates or type coercion."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from core.benchmark import BenchmarkAnswer, load_cases, score_answers

CORPUS = Path(__file__).resolve().parents[1] / "benchmarks/transport-v1.json"


def test_reference_answers_pass_and_missing_cases_fail() -> None:
    cases, digest = load_cases(CORPUS)
    answers = [
        BenchmarkAnswer(
            case_id=c.id,
            ratio=c.expected_ratio,
            transfer_supported=c.expected_transfer,
            explanation="oracle fixture",
        )
        for c in cases
    ]
    assert len(digest) == 64
    assert all(r.status == "correct" for r in score_answers(cases, answers))
    assert all(r.status == "missing" for r in score_answers(cases, []))


def test_copying_hydraulic_radius_exponent_fails() -> None:
    cases, _ = load_cases(CORPUS)
    answer = BenchmarkAnswer(
        case_id="radius-exponent-trap",
        ratio=16.0,
        transfer_supported=True,
        explanation="Incorrect transfer",
    )
    result = next(r for r in score_answers(cases, [answer]) if r.case_id == answer.case_id)
    assert result.status == "incorrect"
    assert not result.numeric_correct
    assert not result.transfer_correct


def test_duplicate_answers_are_rejected() -> None:
    cases, _ = load_cases(CORPUS)
    answer = BenchmarkAnswer(
        case_id=cases[0].id, ratio=2.0, transfer_supported=True, explanation="test"
    )
    with pytest.raises(ValueError, match="Duplicate"):
        score_answers(cases, [answer, answer])


@pytest.mark.parametrize("ratio,transfer", [(float("nan"), True), (2.0, "false"), (True, True)])
def test_malformed_answers_are_not_coerced(ratio: object, transfer: object) -> None:
    with pytest.raises(ValidationError):
        BenchmarkAnswer.model_validate(
            {
                "case_id": "test",
                "ratio": ratio,
                "transfer_supported": transfer,
                "explanation": "test",
            }
        )
