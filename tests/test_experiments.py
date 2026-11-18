"""Generated experiments must remain proposals with explicit controls and refutation."""

import json

import pytest
from pydantic import ValidationError

from agents.architect import Architect
from core.experiments import experiment_sections
from core.schema import AnalogyMapping, ExperimentProposal, ValidatedHypothesis


def proposal() -> dict[str, object]:
    return {
        "hypothesis": "Feedback reduces tracking error",
        "mechanism": "Negative feedback",
        "null_hypothesis": "No reduction against the baseline",
        "prediction": "Lower mean absolute tracking error",
        "independent_variable": "Controller enabled",
        "dependent_variable": "Tracking error",
        "measurement_unit": "volts",
        "control_condition": "Identical input with controller disabled",
        "procedure": ["Run matched trials on a simulator"],
        "falsification_criterion": "No error reduction across the predeclared trials",
        "assumptions": ["Stable plant parameters"],
        "confounders": ["Different noise realizations"],
        "analysis_plan": "Repeat matched seeds and estimate uncertainty of the paired difference",
        "status": "proposed",
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "validated"),
        ("null_hypothesis", " "),
        ("procedure", []),
        ("confounders", [" "]),
        ("prediction", 12),
    ],
)
def test_invalid_protocol_is_rejected(field: str, value: object) -> None:
    payload = proposal()
    payload[field] = value
    with pytest.raises(ValidationError):
        ExperimentProposal.model_validate(payload)


def test_rejected_analogy_does_not_get_accepted_experiment() -> None:
    architect = object.__new__(Architect)
    hypothesis = ValidatedHypothesis(
        mapping=AnalogyMapping(graph_a_id="a", graph_b_id="b"),
        is_consistent=False,
    )
    report = architect._parse_response(json.dumps({"experiment_proposal": proposal()}), hypothesis)
    assert report.experiment_proposal is None
    assert "rejected" in report.properties["experiment_proposal_issue"]


def test_complete_proposal_survives_parsing_and_presentation() -> None:
    architect = object.__new__(Architect)
    hypothesis = ValidatedHypothesis(
        mapping=AnalogyMapping(graph_a_id="a", graph_b_id="b"),
        is_consistent=True,
    )
    report = architect._parse_response(json.dumps({"experiment_proposal": proposal()}), hypothesis)
    assert report.experiment_proposal is not None
    sections = dict(experiment_sections(report.experiment_proposal))
    assert "not performed" in sections["Status"]
    assert "baseline" in sections["Null hypothesis"]
    assert "No error reduction" in sections["Falsification criterion"]
