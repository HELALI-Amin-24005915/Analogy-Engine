"""
Analogy-Engine: Pipe and Filter pipeline entry point.

Orchestrates the flow: Data -> Scout -> Matcher -> Critic -> Architect -> Result.
Configuration is injected; no hardcoded secrets.
"""

import asyncio

from agents import Architect, Critic, Matcher, Scout
from agents.storage import create_librarian
from core.config import build_llm_config, get_config
from core.schema import ResearchReport, ValidatedHypothesis
from core.structure import assess_structure


def run_pipeline(
    raw_text: str,
    *,
    target_text: str,
    scout: Scout | None = None,
    matcher: Matcher | None = None,
    critic: Critic | None = None,
    architect: Architect | None = None,
) -> ResearchReport:
    """
    Run the pipeline on two distinct domain texts, never a graph against itself.

    Dependencies (agents) are injected; if not provided, they are created
    using config from the environment.

    Args:
        raw_text: Input scientific or logical text to analyze.
        scout: Optional Scout instance (else created with injected config).
        matcher: Optional Matcher instance.
        critic: Optional Critic instance.
        architect: Optional Architect instance.

    Returns:
        ResearchReport from the Architect (final filter).
    """
    if not raw_text.strip() or not target_text.strip():
        raise ValueError("Provide source and target domain texts.")
    if raw_text.strip() == target_text.strip():
        raise ValueError("Source and target must be different domain texts.")
    llm_config = (
        build_llm_config()
        if any(agent is None for agent in (scout, matcher, critic, architect))
        else {}
    )

    if scout is None:
        scout = Scout(llm_config=llm_config)
    if matcher is None:
        matcher = Matcher(llm_config=llm_config)
    if critic is None:
        critic = Critic(llm_config=llm_config)
    if architect is None:
        architect = Architect(llm_config=llm_config)

    async def _run() -> ResearchReport:
        # Filter 1: Abstraction
        graph = await scout.process(raw_text)
        target_graph = await scout.process(target_text)
        mapping = await matcher.process({"graph_a": graph, "graph_b": target_graph})
        assessment = assess_structure(mapping, graph, target_graph)
        mapping.properties["structure_assessment"] = assessment.model_dump()
        ok, issues = assessment.valid, assessment.issues
        hypothesis = (
            await critic.process(mapping)
            if ok
            else ValidatedHypothesis(
                mapping=mapping, is_consistent=False, issues=issues, confidence=0.0
            )
        )
        # Filter 4: Synthesis
        report = await architect.process(hypothesis)
        # Preserve the actual verdict, not a potentially reconstructed synthesis copy.
        report.hypothesis = hypothesis
        report.input_query = f"{raw_text} | {target_text}"
        report.properties["graph_a"] = graph.model_dump()
        report.properties["graph_b"] = target_graph.model_dump()
        return report

    return asyncio.run(_run())


async def run_dual_domain_test() -> None:
    """
    Run a dual-domain test:
    1. Scout analyzes a hydraulics text (source domain).
    2. Scout analyzes an electronics text (target domain).
    3. Matcher finds an analogy between the two graphs.
    4. Critic evaluates the mapping and can trigger a refinement.
    """
    llm_config = build_llm_config()
    scout = Scout(llm_config=llm_config)
    matcher = Matcher(llm_config=llm_config)
    critic = Critic(llm_config=llm_config)
    architect = Architect(llm_config=llm_config)

    text_source = (
        "In a pipe, high pressure creates a flow of water, but a narrow section restricts it."
    )
    text_target = (
        "In a circuit, high voltage drives an electric current, while a resistor limits it."
    )

    librarian = create_librarian()
    similar = librarian.search_analogies(f"{text_source} {text_target}")
    if similar:
        print(f"\n📚 {len(similar)} analogie(s) passée(s) similaire(s) trouvée(s):")
        for report, _meta, _id in similar:
            summary = report.summary or "(no summary)"
        print(f"  - {summary[:80]}..." if len(summary) > 80 else f"  - {summary}")

    # Filter 1: Abstraction for each domain
    graph_a = await scout.process(text_source)
    graph_b = await scout.process(text_target)

    # Filter 2: Transformation (analogy between two domains)
    mapping = await matcher.process({"graph_a": graph_a, "graph_b": graph_b})

    # Filter 3: Verification by Critic (first pass)
    hypothesis = await critic.process(mapping)

    # Simple 1-turn debate loop
    if (not hypothesis.is_consistent) or (hypothesis.confidence < 0.8):
        print("⚠️ CRITIC ISSUES:")
        for issue in hypothesis.issues:
            print(f"- {issue}")

        # Ask Matcher to refine the analogy using critic feedback
        refined_mapping = await matcher.process(
            {
                "graph_a": graph_a,
                "graph_b": graph_b,
                "previous_mapping": mapping.model_dump(),
                "critic_feedback": {
                    "is_consistent": hypothesis.is_consistent,
                    "issues": hypothesis.issues,
                    "confidence": hypothesis.confidence,
                },
            }
        )
        refined_hypothesis = await critic.process(refined_mapping)
        final_hypothesis = refined_hypothesis
    else:
        final_hypothesis = hypothesis

    # Filter 4: Synthesis (Architect)
    report = await architect.process(final_hypothesis)

    # Formatted text report
    print("\n📄 FINAL RESEARCH REPORT")
    print("-" * 40)
    print("\nSummary:")
    print(report.summary or "(none)")
    print("\nFindings:")
    for f in report.findings:
        print(f"  - {f}")
    if not report.findings:
        print("  (none)")
    print("\nLimitations (Critic issues):")
    for issue in report.hypothesis.issues:
        print(f"  - {issue}")
    if not report.hypothesis.issues:
        print("  (none)")
    print("\nRecommendation:")
    print(report.recommendation or "(none)")

    # Visualization: attach graphs for draw_analogy, then draw
    report.properties["graph_a"] = graph_a.model_dump()
    report.properties["graph_b"] = graph_b.model_dump()
    from scripts.visualize_analogy import draw_analogy

    draw_analogy(report)
    print("\n🎨 Analogy map saved to assets/analogy_map.png")

    librarian.store_report(report)


def main() -> None:
    """Initialize config and run the dual-domain analogy test."""
    # Validate configuration (raises if AZURE_OPENAI_API_KEY or ENDPOINT missing)
    get_config()

    asyncio.run(run_dual_domain_test())


if __name__ == "__main__":
    main()
