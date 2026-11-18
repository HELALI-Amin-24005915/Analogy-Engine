"""Retrieval must follow mechanism structure rather than domain vocabulary."""

from datetime import datetime, timezone

from bson import ObjectId

from core.retrieval import graph_features, rank_saved_graphs
from core.schema import LogicalPropertyGraph, LogicEdge, LogicNode, MemoryMetadata, ResearchReport
from data_manager import get_existing_data


def graph(prefix: str, *, fork: bool = False, relation: str = "causes") -> LogicalPropertyGraph:
    return LogicalPropertyGraph(
        nodes=[LogicNode(id=prefix + str(i), label=prefix + str(i)) for i in range(3)],
        edges=[
            LogicEdge(source=prefix + "0", target=prefix + "1", relation=relation),
            LogicEdge(
                source=prefix + ("0" if fork else "1"), target=prefix + "2", relation=relation
            ),
        ],
    )


def saved(candidate: LogicalPropertyGraph) -> tuple[ResearchReport, MemoryMetadata, ObjectId]:
    report = get_existing_data()[0]
    report.properties["graph_a"] = candidate.model_dump()
    return report, MemoryMetadata(stored_at=datetime.now(timezone.utc)), ObjectId()


def test_renamed_domain_beats_same_vocabulary_wrong_mechanism() -> None:
    query = graph("hydraulic")
    cross_domain = saved(graph("electrical"))
    same_words = saved(graph("hydraulic", relation="inhibits"))
    hits = rank_saved_graphs(query, [same_words, cross_domain])
    assert len(hits) == 1
    assert hits[0].report_id == cross_domain[2]
    assert hits[0].similarity == 1.0


def test_shape_features_distinguish_fork_from_chain() -> None:
    query = graph("a")
    chain, fork = saved(graph("b")), saved(graph("c", fork=True))
    hits = rank_saved_graphs(query, [fork, chain])
    assert hits[0].report_id == chain[2]
    assert 0 < hits[1].similarity < hits[0].similarity


def test_best_trace_returned_once_and_current_report_excluded() -> None:
    item = saved(graph("unrelated", relation="inhibits"))
    item[0].properties["graph_b"] = graph("target").model_dump()
    hits = rank_saved_graphs(graph("query"), [item])
    assert len(hits) == 1
    assert hits[0].trace == "graph_b"
    assert rank_saved_graphs(graph("query"), [item], exclude_id=item[2]) == []


def test_invalid_or_empty_graph_does_not_get_a_perfect_score() -> None:
    empty = LogicalPropertyGraph()
    assert not graph_features(empty)
    assert rank_saved_graphs(empty, [saved(graph("valid"))]) == []
    invalid = graph("a")
    invalid.edges[0].target = "invented"
    assert not graph_features(invalid)


def test_rejected_candidates_remain_visible_as_rejected() -> None:
    item = saved(graph("b"))
    item[0].hypothesis.is_consistent = False
    hits = rank_saved_graphs(graph("a"), [item])
    assert len(hits) == 1
    assert not hits[0].report.hypothesis.is_consistent
