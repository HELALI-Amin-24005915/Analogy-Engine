"""Deterministic directed-relation checks, separate from LLM confidence."""

from pydantic import BaseModel

from core.ontology import check_ontology_alignment
from core.schema import AnalogyMapping, LogicalPropertyGraph


class StructureAssessment(BaseModel):
    """Counts use unique directed edges; no evidence means an undefined rate."""

    valid: bool
    issues: list[str]
    source_edges: int
    covered_edges: int
    preserved_edges: int
    coverage: float | None
    preservation: float | None
    unmatched_relations: list[str]
    method: str = "Directed edges with equal relation labels (case/whitespace normalized)."


def assess_structure(
    mapping: AnalogyMapping,
    graph_a: LogicalPropertyGraph,
    graph_b: LogicalPropertyGraph,
) -> StructureAssessment:
    """Measure literal relation preservation without claiming semantic equivalence.

    Coverage denominator is all distinct source edges. Preservation denominator
    is source edges whose two endpoints are mapped. Invalid mappings have no rates.
    Synonyms are deliberately not guessed; reverse direction is not equivalent.
    """
    _, issues = check_ontology_alignment(mapping, graph_a, graph_b)
    sources = [match.source_id for match in mapping.node_matches]
    targets = [match.target_id for match in mapping.node_matches]
    if len(sources) != len(set(sources)) or len(targets) != len(set(targets)):
        issues.append("Node correspondence must be one-to-one.")
    source_edges = {
        (e.source, e.target, " ".join(e.relation.casefold().split())) for e in graph_a.edges
    }
    target_edges = {
        (e.source, e.target, " ".join(e.relation.casefold().split())) for e in graph_b.edges
    }
    if any(not relation for _, _, relation in source_edges | target_edges):
        issues.append("Empty relation labels cannot be compared.")
    if issues:
        return StructureAssessment(
            valid=False,
            issues=issues,
            source_edges=len(source_edges),
            covered_edges=0,
            preserved_edges=0,
            coverage=None,
            preservation=None,
            unmatched_relations=[],
        )
    pairs = {match.source_id: match.target_id for match in mapping.node_matches}
    covered = [(a, b, r) for a, b, r in sorted(source_edges) if a in pairs and b in pairs]
    preserved = [(a, b, r) for a, b, r in covered if (pairs[a], pairs[b], r) in target_edges]
    unmatched = [
        f"{a} --[{r}]--> {b}" for a, b, r in covered if (pairs[a], pairs[b], r) not in target_edges
    ]
    return StructureAssessment(
        valid=True,
        issues=[],
        source_edges=len(source_edges),
        covered_edges=len(covered),
        preserved_edges=len(preserved),
        coverage=len(covered) / len(source_edges) if source_edges else None,
        preservation=len(preserved) / len(covered) if covered else None,
        unmatched_relations=unmatched,
    )
