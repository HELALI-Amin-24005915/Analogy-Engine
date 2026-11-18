"""Check false analogies, direction, coverage and absence of structural evidence."""

import pytest

from core.schema import AnalogyMapping, LogicalPropertyGraph, LogicEdge, LogicNode, NodeMatch
from core.structure import assess_structure


def graph(prefix: str, relation: str = "causes", reverse: bool = False) -> LogicalPropertyGraph:
    a, b = (prefix + "1", prefix + "2")
    return LogicalPropertyGraph(
        nodes=[LogicNode(id=a, label="Driver"), LogicNode(id=b, label="Effect")],
        edges=[
            LogicEdge(source=b if reverse else a, target=a if reverse else b, relation=relation)
        ],
    )


def mapping() -> AnalogyMapping:
    return AnalogyMapping(
        graph_a_id="a",
        graph_b_id="b",
        node_matches=[
            NodeMatch(source_id="a1", target_id="b1", reasoning="driver"),
            NodeMatch(source_id="a2", target_id="b2", reasoning="effect"),
        ],
    )


@pytest.mark.parametrize(
    "relation,reverse,expected",
    [
        (" CAUSES ", False, 1.0),
        ("causes", True, 0.0),
        ("inhibits", False, 0.0),
    ],
)
def test_relation_direction_and_label(relation: str, reverse: bool, expected: float) -> None:
    result = assess_structure(mapping(), graph("a"), graph("b", relation, reverse))
    assert result.valid
    assert result.coverage == 1.0
    assert result.preservation == expected


def test_partial_node_mapping_does_not_imply_full_coverage() -> None:
    candidate = mapping()
    candidate.node_matches.pop()
    result = assess_structure(candidate, graph("a"), graph("b"))
    assert result.coverage == 0.0
    assert result.preservation is None


def test_no_edges_is_not_a_perfect_score() -> None:
    source = graph("a")
    source.edges = []
    result = assess_structure(mapping(), source, graph("b"))
    assert result.coverage is None
    assert result.preservation is None


def test_many_to_one_mapping_is_not_scored() -> None:
    candidate = mapping()
    candidate.node_matches[1].target_id = "b1"
    result = assess_structure(candidate, graph("a"), graph("b"))
    assert not result.valid
    assert result.preservation is None


def test_repeated_edges_do_not_inflate_counts() -> None:
    source = graph("a")
    source.edges.append(source.edges[0])
    result = assess_structure(mapping(), source, graph("b"))
    assert result.source_edges == result.preserved_edges == 1


def test_dangling_edge_is_not_scored() -> None:
    source = graph("a")
    source.edges[0].target = "invented"
    result = assess_structure(mapping(), source, graph("b"))
    assert not result.valid
    assert any("Dangling" in issue for issue in result.issues)
