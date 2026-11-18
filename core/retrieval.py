"""Explainable structural retrieval, independent of domain labels and LLM scores."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Literal

from bson import ObjectId

from core.schema import LogicalPropertyGraph, MemoryMetadata, ResearchReport


@dataclass(frozen=True)
class StructuralHit:
    report: ResearchReport
    report_id: ObjectId
    trace: Literal["graph_a", "graph_b"]
    similarity: float
    shared_feature_count: int


def graph_features(graph: LogicalPropertyGraph) -> Counter[tuple[str, ...]]:
    """Typed directed relations, degree patterns and directed paths of length two.

    IDs and concept labels never enter the features. Equal relation labels are
    literal after case/whitespace normalization; semantic synonyms are not guessed.
    Duplicate identical edges count once. Invalid or edgeless graphs have no features.
    """
    nodes = {node.id: node.node_type for node in graph.nodes}
    if len(nodes) != len(graph.nodes) or any(not node_id.strip() for node_id in nodes):
        return Counter()
    edges = {(e.source, " ".join(e.relation.casefold().split()), e.target) for e in graph.edges}
    if not edges or any(a not in nodes or b not in nodes or not r for a, r, b in edges):
        return Counter()
    features: Counter[tuple[str, ...]] = Counter()
    incoming: Counter[str] = Counter()
    outgoing: Counter[str] = Counter()
    by_source: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for source, relation, target in edges:
        incoming[target] += 1
        outgoing[source] += 1
        by_source[source].append((relation, target))
        features[("relation", nodes[source], relation, nodes[target])] += 1
    for node_id, ontology in nodes.items():
        features[("degree", ontology, str(incoming[node_id]), str(outgoing[node_id]))] += 1
    for source, relation, middle in edges:
        for next_relation, target in by_source[middle]:
            features[
                ("path2", nodes[source], relation, nodes[middle], next_relation, nodes[target])
            ] += 1
    return features


def rank_saved_graphs(
    query: LogicalPropertyGraph,
    reports: list[tuple[ResearchReport, MemoryMetadata, ObjectId]],
    *,
    exclude_id: ObjectId | None = None,
    limit: int = 5,
) -> list[StructuralHit]:
    """Rank each report's best trace by multiset Jaccard feature overlap.

    Not an isomorphism test or a probability of transfer validity. Retrieval
    intentionally includes rejected candidates, whose verdict must stay visible.
    """
    query_features = graph_features(query)
    if not query_features or limit <= 0:
        return []
    hits = []
    for report, _, doc_id in reports:
        if doc_id == exclude_id:
            continue
        best: StructuralHit | None = None
        for trace in ("graph_a", "graph_b"):
            trace_name: Literal["graph_a", "graph_b"] = (
                "graph_a" if trace == "graph_a" else "graph_b"
            )
            try:
                candidate = LogicalPropertyGraph.model_validate(report.properties.get(trace))
            except ValueError:
                continue
            features = graph_features(candidate)
            if not features:
                continue
            # Require an actual typed relation in common, not just common node degrees.
            common = query_features & features
            if not any(key[0] == "relation" for key in common):
                continue
            shared = sum(common.values())
            union = sum((query_features | features).values())
            hit = StructuralHit(report, doc_id, trace_name, shared / union, shared)
            if best is None or hit.similarity > best.similarity:
                best = hit
        if best is not None:
            hits.append(best)
    return sorted(hits, key=lambda hit: (-hit.similarity, str(hit.report_id)))[:limit]
