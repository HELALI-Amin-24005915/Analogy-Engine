"""Images must be tied to the current report, including concurrent renders."""

import base64
from concurrent.futures import ThreadPoolExecutor

from app import generate_markdown, generate_pdf
from core.schema import ResearchReport
from data_manager import get_existing_data
from scripts.visualize_analogy import render_analogy_png


def traced_report(label: str) -> ResearchReport:
    report = get_existing_data()[0]
    report.properties["graph_a"] = {
        "nodes": [{"id": "a", "label": label, "node_type": "STRUCTURE"}],
        "edges": [],
    }
    report.properties["graph_b"] = {
        "nodes": [{"id": "b", "label": "Target", "node_type": "STRUCTURE"}],
        "edges": [],
    }
    return report


def test_missing_trace_never_uses_old_shared_file() -> None:
    # The repository already contains a historic image. Exports must ignore it.
    report = get_existing_data()[0]
    report.properties = {}
    assert render_analogy_png(report) is None
    markdown = generate_markdown(report)
    assert "last_analogy_graph" not in markdown
    assert "data:image/png" not in markdown
    assert b"/Subtype /Image" not in generate_pdf(report)


def test_inline_markdown_image_matches_current_trace() -> None:
    report = traced_report("Pressure")
    png = render_analogy_png(report)
    assert png is not None
    markdown = generate_markdown(report)
    encoded = markdown.split("data:image/png;base64,", 1)[1].split(")", 1)[0]
    assert base64.b64decode(encoded) == png
    assert b"/Subtype /Image" in generate_pdf(report)


def test_concurrent_reports_do_not_share_figure_state() -> None:
    first, second = traced_report("Pressure"), traced_report("Voltage")
    with ThreadPoolExecutor(max_workers=2) as pool:
        actual = list(pool.map(render_analogy_png, [first, second]))
    assert actual[0] != actual[1]
    assert actual[0] == render_analogy_png(first)
    assert actual[1] == render_analogy_png(second)


def test_invalid_trace_does_not_render_invented_nodes() -> None:
    report = traced_report("Pressure")
    report.properties["graph_a"]["edges"] = [
        {"source": "a", "target": "invented", "relation": "drives"}
    ]
    assert render_analogy_png(report) is None
    assert "data:image/png" not in generate_markdown(report)
