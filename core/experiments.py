"""Consistent presentation of proposed experiments in the UI and exports."""

from core.schema import ExperimentProposal


def experiment_sections(proposal: ExperimentProposal) -> list[tuple[str, str]]:
    """Keep the proposal status and refutation criteria visible on every surface."""
    return [
        ("Status", "Proposed experiment — not performed or validated"),
        ("Hypothesis", proposal.hypothesis),
        ("Proposed mechanism", proposal.mechanism),
        ("Null hypothesis", proposal.null_hypothesis),
        ("Measurable prediction", proposal.prediction),
        ("Independent variable", proposal.independent_variable),
        ("Dependent variable", proposal.dependent_variable),
        ("Measurement unit", proposal.measurement_unit),
        ("Control condition", proposal.control_condition),
        ("Procedure", "\n".join(f"{i}. {step}" for i, step in enumerate(proposal.procedure, 1))),
        ("Falsification criterion", proposal.falsification_criterion),
        ("Assumptions", "\n".join(proposal.assumptions)),
        ("Confounders", "\n".join(proposal.confounders)),
        ("Analysis plan", proposal.analysis_plan),
    ]
