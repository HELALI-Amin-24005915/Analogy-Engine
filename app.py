"""
Analogy-Engine: AI Research Workbench — Streamlit UI.

Run with: streamlit run app.py
"""

import asyncio
import base64
import contextlib
import queue
import sqlite3
import sys
import threading
import time
from collections.abc import Coroutine
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, TypeVar

import streamlit as st
from fpdf import FPDF
from pymongo.errors import PyMongoError

from agents import Architect, Critic, Matcher, Scout, Visionary
from agents.base import AgentOutputError
from agents.storage import create_librarian
from core.config import build_llm_config, build_llm_config_from_input, get_config
from core.connection import ConnectionCheckError, check_connection
from core.evidence import EvidenceNote
from core.experiments import experiment_sections
from core.ontology import check_ontology_alignment as _check_ontology_alignment
from core.references import ReferenceLookupError, lookup_doi
from core.reproducibility import build_research_record, capture_provenance
from core.retrieval import rank_saved_graphs
from core.schema import (
    ResearchReport,
    ValidatedHypothesis,
)
from core.structure import assess_structure
from data_manager import get_existing_data
from scripts.visualize_analogy import render_analogy_png

_T = TypeVar("_T")

try:
    from streamlit.runtime.scriptrunner_utils.script_run_context import (
        add_script_run_ctx,
        get_script_run_ctx,
    )
except ImportError:
    try:
        from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
    except ImportError:
        get_script_run_ctx = None  # type: ignore[assignment]
        add_script_run_ctx = None  # type: ignore[assignment]


class QueueLogWriter:
    """Writes to a queue (for later display) and echoes to terminal. No Streamlit calls."""

    def __init__(self, log_queue: "queue.Queue[str]") -> None:
        self._queue = log_queue
        # Garder la référence à la vraie sortie (évite récursion quand stdout nous redirige ici)
        self._real_stdout = sys.__stdout__

    def write(self, s: str) -> int:
        if s:
            self._queue.put(s)
        if self._real_stdout is not None:
            self._real_stdout.write(s)
        return len(s)

    def flush(self) -> None:
        if self._real_stdout is not None:
            self._real_stdout.flush()


# Log display
MAX_MILESTONES = 25

# Placeholder hints for empty domain fields
PLACEHOLDER_SOURCE = (
    "Ex: In a pipe, high pressure creates a flow of water, but a narrow section restricts it."
)
PLACEHOLDER_TARGET = (
    "Ex: In a circuit, high voltage drives an electric current, while a resistor limits it."
)

# Session state keys
KEY_ACTIVE_REPORT = "active_report"  # dict (model_dump) or None
KEY_ACTIVE_REPORT_ID = "active_report_id"  # MongoDB ObjectId for delete


def _get_live_llm_config() -> dict[str, Any]:
    """Build LLM config from sidebar inputs if set, otherwise from .env (local)."""
    api_key = (st.session_state.get("user_api_key") or "").strip()
    endpoint = (st.session_state.get("user_endpoint") or "").strip()
    if endpoint or (api_key and st.session_state.get("user_provider") in {"anthropic", "gemini"}):
        deployment = st.session_state.get("user_deployment", "gpt-4o")
        return build_llm_config_from_input(
            api_key,
            endpoint,
            deployment,
            provider=st.session_state.get("user_provider", "azure"),
        )
    return build_llm_config()


def init_session_state() -> None:
    if KEY_ACTIVE_REPORT not in st.session_state:
        st.session_state[KEY_ACTIVE_REPORT] = None
    if KEY_ACTIVE_REPORT_ID not in st.session_state:
        st.session_state[KEY_ACTIVE_REPORT_ID] = None


def _run_async(coro: Coroutine[Any, Any, _T]) -> _T:
    """Exécute une coroutine de façon compatible Streamlit (évite conflit event loop)."""
    try:
        return asyncio.run(coro)
    except RuntimeError as e:
        if "cannot be called from a running event loop" in str(e):
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(coro)
            finally:
                loop.close()
        raise


def collect_sources(
    query: str,
    filter_academic: bool,
    filter_rd: bool,
    filter_noise: bool,
) -> list[str]:
    """Collect source URLs via DuckDuckGo search with enhanced query operators."""
    enhanced_query = query.strip()
    if filter_academic:
        enhanced_query += (
            ' (filetype:pdf "thesis" OR site:arxiv.org OR site:ieeexplore.ieee.org OR site:*.edu)'
        )
    if filter_rd:
        enhanced_query += ' ("white paper" OR site:*.gov OR "technical report")'
    if filter_noise:
        enhanced_query += (
            " -site:reddit.com -site:quora.com -site:youtube.com"
            " -site:facebook.com -site:twitter.com -inurl:news"
        )
    # DuckDuckGo returns 0 results for queries > ~500 chars (log: query_len 674 -> 0 results)
    if len(enhanced_query) > 400:
        enhanced_query = enhanced_query[:397] + "..."
    try:
        from ddgs import DDGS

        ddgs = DDGS()
        results = list(ddgs.text(enhanced_query, max_results=15))
        return list(dict.fromkeys(r.get("href", "") for r in results if r.get("href")))
    except Exception:
        return []


def _drain_and_show(log_queue: "queue.Queue[str]", log_placeholder: Any, buffer: list[str]) -> None:
    """Drain log_queue into buffer and update the Streamlit placeholder (main thread only).
    All logs are displayed; the scrollable container handles overflow."""
    try:
        while True:
            buffer.append(log_queue.get_nowait())
    except queue.Empty:
        pass
    if buffer and log_placeholder is not None:
        log_placeholder.code("".join(buffer), language="text")


def _export_filename(extension: str) -> str:
    """Generate a timestamp-based filename for export."""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    return f"analogy_report_{ts}.{extension}"


def generate_markdown(report: ResearchReport, include_sources: bool = False) -> str:
    """Format ResearchReport as a well-structured Markdown string."""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Analogy Engine - Research Report",
        "",
        "## Summary",
        report.summary.strip() if report.summary else "N/A",
        "",
    ]
    image_data = render_analogy_png(report)
    if image_data is not None:
        encoded_image = base64.b64encode(image_data).decode("ascii")
        lines.extend(
            [
                "### Visual mapping",
                "",
                f"![Analogy mapping](data:image/png;base64,{encoded_image})",
                "",
            ]
        )
    lines.extend(["## Findings", ""])
    if report.findings:
        for f in report.findings:
            lines.append(f"- {f}")
    else:
        lines.append("N/A")
    rec = report.recommendation.strip() if report.recommendation else "N/A"
    lines.extend(["", "## Recommendation", rec, ""])

    ap = report.action_plan
    lines.extend(["## Engineering Action Plan", ""])
    lines.extend(["### Transferable Mechanisms", ""])
    if ap.transferable_mechanisms:
        for m in ap.transferable_mechanisms:
            lines.append(f"- {m}")
    else:
        lines.append("N/A")
    lines.extend(["", "### Technical Roadmap", ""])
    if ap.technical_roadmap:
        for i, step in enumerate(ap.technical_roadmap, 1):
            lines.append(f"{i}. {step}")
    else:
        lines.append("N/A")
    lines.extend(["", "### Key Metrics to Track", ""])
    if ap.key_metrics_to_track:
        for m in ap.key_metrics_to_track:
            lines.append(f"- {m}")
    else:
        lines.append("N/A")
    lines.extend(["", "### Potential Pitfalls", ""])
    if ap.potential_pitfalls:
        for p in ap.potential_pitfalls:
            lines.append(f"- {p}")
    else:
        lines.append("N/A")

    if report.experiment_proposal is not None:
        lines.extend(["", "## Proposed experiment", ""])
        for label, content in experiment_sections(report.experiment_proposal):
            lines.extend([f"### {label}", "", content, ""])
    else:
        lines.extend(
            ["", "## Proposed experiment", "No structured proposal available; review required."]
        )

    if report.evidence_notes:
        lines.extend(["", "## User-supplied evidence reviews (not independently verified)", ""])
        for note in report.evidence_notes:
            lines.extend(
                [
                    f"Finding: {note.claim}",
                    f"DOI: {note.doi}; Location: {note.locator}",
                    f"User assessment: {note.assessment}",
                    "Excerpt:",
                    note.excerpt,
                    "Supplied context:",
                    note.source_passage,
                    "",
                ]
            )

    if report.references:
        lines.extend(["", "## Publication metadata (claim support not assessed)", ""])
        for reference in report.references:
            lines.append(
                f"- {reference.title} — DOI: {reference.doi}; "
                f"Crossref lookup: {reference.retrieved_at.isoformat()}"
            )

    if include_sources and report.sources:
        lines.extend(["", "## Sources", ""])
        for url in report.sources:
            lines.append(f"- [{url}]({url})")

    lines.extend(["", f"*Generated on {ts}*"])
    return "\n".join(lines)


def _sanitize_for_ascii(text: str) -> str:
    """Replace non-ASCII chars with '?' for PDF when no Unicode font available."""
    return "".join(c if ord(c) < 128 else "?" for c in text)


def generate_pdf(report: ResearchReport, include_sources: bool = False) -> bytes:
    """Create a PDF document from the ResearchReport. Returns bytes."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_margins(25, 25, 25)

    # Try Unicode font; fall back to Helvetica + sanitization
    unicode_ok = False
    for font_path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        str(Path.home() / ".local/share/fonts/DejaVuSans.ttf"),
    ]:
        if Path(font_path).exists():
            try:
                pdf.add_font("DejaVu", "", font_path)
                unicode_ok = True
                break
            except Exception:
                pass

    # Usable width: A4 210mm - left 25 - right 25 = 160mm
    w = 160
    line_height = 7

    def _write(s: str) -> None:
        text = s if unicode_ok else _sanitize_for_ascii(s)
        pdf.multi_cell(w, line_height, text, new_x="LMARGIN", new_y="NEXT")

    bullet = "\u2022" if unicode_ok else "-"

    def _section_title(title: str) -> None:
        if unicode_ok:
            pdf.set_font("DejaVu", "", 14)
        else:
            pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(40, 40, 40)
        _write(title)
        if unicode_ok:
            pdf.set_font("DejaVu", "", 11)
        else:
            pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)

    def _hline() -> None:
        pdf.set_draw_color(200, 200, 200)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + w, pdf.get_y())
        pdf.ln(4)

    if unicode_ok:
        pdf.set_font("DejaVu", "", 18)
    else:
        pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(30, 30, 30)
    _write("Analogy Engine - Research Report")
    pdf.set_font_size(11)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(10)

    _section_title("Summary")
    _write(report.summary.strip() if report.summary else "N/A")
    pdf.ln(8)

    image_data = render_analogy_png(report)
    if image_data is not None:
        pdf.image(BytesIO(image_data), x=pdf.l_margin, w=160)
        pdf.ln(6)

    _hline()

    _section_title("Findings")
    if report.findings:
        for f in report.findings:
            _write(f"  {bullet}  {f}")
    else:
        _write("N/A")
    pdf.ln(8)
    _hline()

    if report.experiment_proposal is not None:
        _section_title("Proposed experiment")
        for label, content in experiment_sections(report.experiment_proposal):
            _write(f"{label}: {content}")
            pdf.ln(3)
        _hline()

    _section_title("Recommendation")
    _write(report.recommendation.strip() if report.recommendation else "N/A")
    pdf.ln(10)
    _hline()

    if unicode_ok:
        pdf.set_font("DejaVu", "", 14)
    else:
        pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(40, 40, 40)
    _write("Engineering Action Plan")
    pdf.set_font_size(11)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(6)

    ap = report.action_plan

    _section_title("Transferable Mechanisms")
    if ap.transferable_mechanisms:
        for m in ap.transferable_mechanisms:
            _write(f"  {bullet}  {m}")
    else:
        _write("N/A")
    pdf.ln(6)

    _section_title("Technical Roadmap")
    if ap.technical_roadmap:
        for i, step in enumerate(ap.technical_roadmap, 1):
            _write(f"  {i}. {step}")
    else:
        _write("N/A")
    pdf.ln(6)

    _section_title("Key Metrics to Track")
    if ap.key_metrics_to_track:
        for m in ap.key_metrics_to_track:
            _write(f"  {bullet}  {m}")
    else:
        _write("N/A")
    pdf.ln(6)

    _section_title("Potential Pitfalls")
    if ap.potential_pitfalls:
        for p in ap.potential_pitfalls:
            _write(f"  {bullet}  {p}")
    else:
        _write("N/A")

    if include_sources and report.sources:
        pdf.ln(8)
        _hline()
        _section_title("Sources")
        for url in report.sources:
            _write(url)

    if report.references:
        pdf.ln(8)
        _section_title("Publication metadata - claim support not assessed")
        for reference in report.references:
            _write(reference.title)
            _write(f"DOI: {reference.doi}; Year: {reference.publication_year or 'unknown'}")
            _write(f"Crossref lookup: {reference.retrieved_at.isoformat()}")
            pdf.ln(4)

    if report.evidence_notes:
        _section_title("User evidence reviews - not independently verified")
        for note in report.evidence_notes:
            _write(f"Finding: {note.claim}")
            _write(f"DOI: {note.doi}; Location: {note.locator}")
            _write(f"User assessment: {note.assessment}")
            _write(f"Excerpt: {note.excerpt}")
            pdf.ln(4)

    return bytes(pdf.output())


def _drain_milestones(
    milestone_queue: "queue.Queue[str]",
    milestone_placeholder: Any,
    buffer: list[str],
) -> None:
    """Drain milestone queue into buffer and update placeholder with a clean, compact display."""
    try:
        while True:
            buffer.append(milestone_queue.get_nowait())
    except queue.Empty:
        pass
    if buffer and milestone_placeholder is not None:
        # Garder uniquement les N derniers milestones
        recent = buffer[-MAX_MILESTONES:]
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        # Format pro : puces compactes, timestamp en en-tête
        lines = [f"• {m}" for m in recent]
        body = "\n".join(lines)
        milestone_placeholder.markdown(
            f"*Dernière mise à jour : {ts}*\n\n{body}",
            unsafe_allow_html=False,
        )


def run_pipeline(
    llm_config: dict[str, Any],
    text_source: str,
    text_target: str,
    *,
    filter_academic: bool = False,
    filter_rd: bool = False,
    filter_noise: bool = True,
    log_placeholder: Any | None = None,
    log_queue: "queue.Queue[str] | None" = None,
    milestone_placeholder: Any | None = None,
    milestone_queue: "queue.Queue[str] | None" = None,
    external_log_drain: bool = False,
) -> None:
    """Run Scout -> Matcher -> Critic (optional refine) -> Architect, then save and store.
    llm_config must be built from build_llm_config_from_input() in Live mode.
    When log_placeholder and log_queue are set, stdout is captured to the queue and the
    placeholder is updated from the main thread after each step (no ScriptRunContext).
    When external_log_drain=True, log draining is done by the caller (main thread loop).
    When milestone_placeholder and milestone_queue are set, agent milestones are shown.
    """
    scout = Scout(llm_config=llm_config)
    matcher = Matcher(llm_config=llm_config)
    critic = Critic(llm_config=llm_config)
    architect = Architect(llm_config=llm_config)
    librarian = create_librarian()

    use_queue = log_placeholder is not None and log_queue is not None
    use_milestones = milestone_placeholder is not None and milestone_queue is not None
    if use_queue and log_queue is not None:
        writer = QueueLogWriter(log_queue)
        stdout_ctx: contextlib.AbstractContextManager[Any] = contextlib.redirect_stdout(writer)
        stderr_ctx: contextlib.AbstractContextManager[Any] = contextlib.redirect_stderr(writer)
    else:
        stdout_ctx = contextlib.nullcontext()
        stderr_ctx = contextlib.nullcontext()

    log_buffer: list[str] = []
    milestone_buffer: list[str] = []

    def _milestone(msg: str) -> None:
        if use_milestones and milestone_queue is not None:
            milestone_queue.put(msg)
            if milestone_placeholder is not None and not external_log_drain:
                _drain_milestones(milestone_queue, milestone_placeholder, milestone_buffer)

    with stdout_ctx, stderr_ctx:
        with st.status("Running analysis...", expanded=True) as status:
            status.update(label="Scouting...", state="running")
            _milestone("Scout: Extracting logical graph from source domain...")
            print("[Scout] Processing source domain...")
            graph_a = _run_async(scout.process(text_source))
            if use_queue and log_queue is not None and not external_log_drain:
                _drain_and_show(log_queue, log_placeholder, log_buffer)
            n_a = len(graph_a.nodes)
            e_a = len(graph_a.edges)
            _milestone(f"Scout: Graph extraction complete — source ({n_a} nodes, {e_a} edges)")
            print(f"[Scout] Source graph: {n_a} nodes, {e_a} edges")
            for node in graph_a.nodes:
                print(f"  • {node.label} ({node.node_type})")
            for edge in graph_a.edges[:5]:
                src = next((n.label for n in graph_a.nodes if n.id == edge.source), edge.source)
                tgt = next((n.label for n in graph_a.nodes if n.id == edge.target), edge.target)
                print(f"  → {src} --[{edge.relation}]--> {tgt}")
            if len(graph_a.edges) > 5:
                print(f"  ... and {len(graph_a.edges) - 5} more edges")
            _milestone("Scout: Extracting logical graph from target domain...")
            print("[Scout] Processing target domain...")
            graph_b = _run_async(scout.process(text_target))
            if use_queue and log_queue is not None and not external_log_drain:
                _drain_and_show(log_queue, log_placeholder, log_buffer)
            n_b = len(graph_b.nodes)
            e_b = len(graph_b.edges)
            _milestone(f"Scout: Graph extraction complete — target ({n_b} nodes, {e_b} edges)")
            print(f"[Scout] Target graph: {n_b} nodes, {e_b} edges")
            for node in graph_b.nodes:
                print(f"  • {node.label} ({node.node_type})")
            for edge in graph_b.edges[:5]:
                src = next((n.label for n in graph_b.nodes if n.id == edge.source), edge.source)
                tgt = next((n.label for n in graph_b.nodes if n.id == edge.target), edge.target)
                print(f"  → {src} --[{edge.relation}]--> {tgt}")
            if len(graph_b.edges) > 5:
                print(f"  ... and {len(graph_b.edges) - 5} more edges")

            status.update(label="Matching...", state="running")
            _milestone("Matcher: Aligning nodes between domains...")
            print("[Matcher] Aligning nodes between domains...")
            mapping = _run_async(matcher.process({"graph_a": graph_a, "graph_b": graph_b}))
            if use_queue and log_queue is not None and not external_log_drain:
                _drain_and_show(log_queue, log_placeholder, log_buffer)
            n_m = len(mapping.node_matches)
            _milestone(f"Matcher: Aligned {n_m} node pairs between domains")
            expl = (mapping.explanation or "")[:200]
            print(
                f"[Matcher] Score: {mapping.score:.2f} | {expl}{'...' if len(mapping.explanation or '') > 200 else ''}"
            )
            for m in mapping.node_matches:
                src_label = next(
                    (n.label for n in graph_a.nodes if n.id == m.source_id), m.source_id
                )
                tgt_label = next(
                    (n.label for n in graph_b.nodes if n.id == m.target_id), m.target_id
                )
                print(f"  • {src_label} ↔ {tgt_label} ({m.source_ontology or '?'})")
                r = (m.reasoning or "")[:120]
                print(f"    Reasoning: {r}{'...' if len(m.reasoning or '') > 120 else ''}")

            status.update(label="Critiquing...", state="running")
            _milestone("Critic: Validating mapping consistency and confidence...")
            print("[Critic] Validating mapping...")
            ontology_ok, ontology_issues = _check_ontology_alignment(mapping, graph_a, graph_b)
            if not ontology_ok:
                hypothesis = ValidatedHypothesis(
                    mapping=mapping,
                    is_consistent=False,
                    issues=ontology_issues,
                    confidence=0.0,
                )
                print(f"[Critic] Ontology check FAILED: {ontology_issues}")
            else:
                hypothesis = _run_async(critic.process(mapping))
                print(
                    f"[Critic] Confidence: {hypothesis.confidence:.2f} | "
                    f"Consistent: {hypothesis.is_consistent}"
                )
                if hypothesis.issues:
                    for issue in hypothesis.issues:
                        print(f"  ⚠ {issue}")
            if use_queue and log_queue is not None and not external_log_drain:
                _drain_and_show(log_queue, log_placeholder, log_buffer)
            _milestone(
                f"Critic: Confidence {hypothesis.confidence:.2f}, "
                f"consistency {'PASS' if hypothesis.is_consistent else 'REFINE'}"
            )

            if (not hypothesis.is_consistent) or (hypothesis.confidence < 0.8):
                _milestone("Critic: Triggering refinement loop (Matcher + Critic)...")
                print("[Critic] Refinement loop: applying critic feedback to Matcher...")
                refined_mapping = _run_async(
                    matcher.process(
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
                )
                ref_ontology_ok, ref_ontology_issues = _check_ontology_alignment(
                    refined_mapping, graph_a, graph_b
                )
                if not ref_ontology_ok:
                    final_hypothesis = ValidatedHypothesis(
                        mapping=refined_mapping,
                        is_consistent=False,
                        issues=ref_ontology_issues,
                        confidence=0.0,
                    )
                else:
                    final_hypothesis = _run_async(critic.process(refined_mapping))
                print(
                    f"[Critic] After refinement: confidence {final_hypothesis.confidence:.2f}, "
                    f"consistent {final_hypothesis.is_consistent}"
                )
                if use_queue and log_queue is not None and not external_log_drain:
                    _drain_and_show(log_queue, log_placeholder, log_buffer)
                _milestone(
                    f"Critic: After refinement — confidence {final_hypothesis.confidence:.2f}, "
                    f"consistency {'PASS' if final_hypothesis.is_consistent else 'FAIL'}"
                )
            else:
                final_hypothesis = hypothesis

            status.update(label="Synthesizing...", state="running")
            _milestone("Architect: Generating research report and action plan...")
            print("[Architect] Generating report...")
            report = _run_async(architect.process(final_hypothesis))
            if use_queue and log_queue is not None and not external_log_drain:
                _drain_and_show(log_queue, log_placeholder, log_buffer)
            n_mech = len(report.action_plan.transferable_mechanisms)
            _milestone(f"Architect: Report ready — {n_mech} transferable mechanisms")
            if report.summary:
                s = report.summary[:150]
                print(f"[Architect] Summary: {s}{'...' if len(report.summary) > 150 else ''}")
            print("[Architect] Transferable mechanisms:")
            for mech in report.action_plan.transferable_mechanisms[:5]:
                mm = mech[:100]
                print(f"  • {mm}{'...' if len(mech) > 100 else ''}")
            if len(report.action_plan.transferable_mechanisms) > 5:
                print(f"  ... and {len(report.action_plan.transferable_mechanisms) - 5} more")

    from agents.architect import ARCHITECT_SYSTEM_PROMPT
    from agents.critic import CRITIC_SYSTEM_PROMPT
    from agents.matcher import MATCHER_SYSTEM_PROMPT
    from agents.scout import SCOUT_SYSTEM_PROMPT

    report.properties["provenance"] = capture_provenance(
        llm_config,
        {
            "scout": SCOUT_SYSTEM_PROMPT,
            "matcher": MATCHER_SYSTEM_PROMPT,
            "critic": CRITIC_SYSTEM_PROMPT,
            "architect": ARCHITECT_SYSTEM_PROMPT,
        },
    )
    report.properties["graph_a"] = graph_a.model_dump()
    report.properties["graph_b"] = graph_b.model_dump()
    report.input_query = f"{text_source} | {text_target}"
    report.properties["stored_at"] = datetime.now(timezone.utc).isoformat()
    query = f"{text_source} {text_target}"
    print("[Pipeline] Collecting sources...")
    report.sources = collect_sources(query, filter_academic, filter_rd, filter_noise)
    print(f"[Pipeline] Found {len(report.sources)} sources | Report stored.")
    st.session_state[KEY_ACTIVE_REPORT_ID] = librarian.store_report(report)
    st.session_state[KEY_ACTIVE_REPORT] = report.model_dump(mode="json")


def main() -> None:
    st.set_page_config(
        page_title="Analogy-Engine",
        page_icon="🔬",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    # Lock sidebar width: prevent closing completely or opening too wide
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"][aria-expanded="true"] {
            min-width: 300px;
            max-width: 380px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    init_session_state()

    try:
        settings = get_config()
        librarian = create_librarian()
        all_reports = librarian.get_all_reports()
    except (ValueError, RuntimeError, PyMongoError, sqlite3.Error, OSError):
        st.error(
            "Cannot open report storage. Check MongoDB availability if configured, "
            "or the local database path and write permissions. Connection details are hidden."
        )
        st.stop()

    with st.sidebar:
        st.markdown("### 🔬 Analogy-Engine")
        st.caption("AI Research Workbench")
        st.caption("Storage: MongoDB" if settings.MONGODB_URI.strip() else "Storage: local SQLite")
        st.divider()
        st.subheader("Model connection")
        st.selectbox(
            "Protocol", ["azure", "openai", "local", "anthropic", "gemini"], key="user_provider"
        )
        st.text_input(
            "API Key",
            type="password",
            key="user_api_key",
            help="Optional for local servers. Kept in this session.",
        )
        st.text_input("Endpoint URL", key="user_endpoint", placeholder="http://localhost:11434/v1")
        st.text_input("Model / Azure deployment", value="gpt-4o", key="user_deployment")
        st.caption(
            "OpenAI-compatible: OpenAI, compatible gateways, Ollama or LM Studio. "
            "Use the exact model name available to your account or server. "
            "Anthropic/Gemini: leave endpoint blank for the official API. "
            "Localhost refers to the machine running Streamlit."
        )
        if st.button("Test connection", key="test_model_connection"):
            st.caption("Sends a small chat request to your configured model.")
            try:
                with st.spinner("Checking model response..."):
                    connection_message = check_connection(_get_live_llm_config())
                st.success(connection_message)
            except (ConnectionCheckError, ValueError) as error:
                st.error(str(error))
        st.divider()
        if st.button("➕ New research", use_container_width=True, key="btn_new_search"):
            for k in [
                KEY_ACTIVE_REPORT,
                KEY_ACTIVE_REPORT_ID,
                "dual_source",
                "dual_target",
                "researcher_problem",
            ]:
                if k in st.session_state:
                    del st.session_state[k]
            st.rerun()
        st.divider()
        st.title("Knowledge Base")
        st.metric("Total Reports", len(all_reports))
        st.divider()
        if all_reports:
            st.caption("Click a report to view. Use the delete button to remove it.")
            for i, (report, meta, doc_id) in enumerate(all_reports):
                stored = meta.stored_at
                ts = (
                    stored.strftime("%Y-%m-%d %H:%M")
                    if hasattr(stored, "strftime")
                    else str(stored)[:19]
                )
                raw_query = report.input_query or report.summary or "(no query)"
                query_display = raw_query[:45] + ("..." if len(raw_query) > 45 else "")
                col_btn, col_del = st.columns([4, 1])
                with col_btn:
                    if st.button(
                        f"{ts} — {query_display}",
                        key=f"kb_load_{i}",
                        use_container_width=True,
                    ):
                        report_dict = report.model_dump(mode="json")
                        props = report_dict.get("properties") or {}
                        if "stored_at" not in props and meta.stored_at:
                            stored_val = meta.stored_at
                            props["stored_at"] = (
                                stored_val.isoformat()
                                if hasattr(stored_val, "isoformat")
                                else str(stored_val)
                            )
                        report_dict["properties"] = props
                        st.session_state[KEY_ACTIVE_REPORT] = report_dict
                        st.session_state[KEY_ACTIVE_REPORT_ID] = doc_id
                        st.rerun()
                with col_del:
                    if st.button("🗑", key=f"kb_del_{i}", help="Delete this report"):
                        if librarian.delete_report(doc_id):
                            if st.session_state.get(KEY_ACTIVE_REPORT_ID) == doc_id:
                                del st.session_state[KEY_ACTIVE_REPORT]
                                del st.session_state[KEY_ACTIVE_REPORT_ID]
                            st.rerun()
                        else:
                            st.error("Could not delete report.")
        else:
            st.caption("No past analogies yet. Run an analysis to build the knowledge base.")

        st.divider()
        st.subheader("Source Filtering")
        st.checkbox(
            "Academic Papers (arXiv, IEEE, Theses)",
            value=False,
            key="filter_academic",
        )
        st.checkbox(
            "Technical R&D Reports & Official Docs",
            value=False,
            key="filter_rd",
        )
        st.checkbox(
            "Filter Noise (Exclude News/Forums)",
            value=True,
            key="filter_noise",
        )

    has_api_key = bool((st.session_state.get("user_api_key") or "").strip())
    has_endpoint = bool((st.session_state.get("user_endpoint") or "").strip())
    try:
        config = get_config()
        has_keys_from_env = bool(
            (config.AZURE_OPENAI_API_KEY and config.AZURE_OPENAI_ENDPOINT)
            if config.LLM_PROVIDER == "azure"
            else (
                (config.LLM_BASE_URL or config.LLM_PROVIDER in {"anthropic", "gemini"})
                and (config.LLM_API_KEY or config.LLM_PROVIDER == "local")
            )
        )
    except Exception:
        has_keys_from_env = False
    is_live_mode = (
        (has_endpoint or st.session_state.get("user_provider") in {"anthropic", "gemini"})
        and (has_api_key or st.session_state.get("user_provider") == "local")
    ) or has_keys_from_env

    active_raw = st.session_state.get(KEY_ACTIVE_REPORT)
    if active_raw is not None:
        try:
            active_report = ResearchReport.model_validate(active_raw)
        except Exception:
            active_report = None
    else:
        active_report = None

    if active_report is not None:
        # Report Viewer
        query_display = active_report.input_query or "(no query)"
        if len(query_display) > 100:
            query_display = query_display[:97] + "..."
        st.header(f"Report: {query_display}")
        stored_at_raw = active_report.properties.get("stored_at", "")
        if stored_at_raw:
            stored_at_str = (
                stored_at_raw[:19].replace("T", " ")
                if isinstance(stored_at_raw, str)
                else str(stored_at_raw)[:19]
            )
            st.caption(f"Generated on {stored_at_str}")
        else:
            st.caption("(date unknown)")
        active_report_id = st.session_state.get(KEY_ACTIVE_REPORT_ID)
        if active_report_id is not None:
            if st.button("Delete this report", type="secondary", key="btn_delete_report"):
                if librarian.delete_report(active_report_id):
                    del st.session_state[KEY_ACTIVE_REPORT]
                    del st.session_state[KEY_ACTIVE_REPORT_ID]
                    st.rerun()
                else:
                    st.error("Could not delete report.")
        st.divider()
        try:
            report_image = render_analogy_png(active_report)
        except ValueError:
            report_image = None
            st.warning("The graph trace for this report is invalid.")
        if report_image is not None:
            st.image(report_image, width="stretch")
            st.download_button(
                "Download this graph (.png)",
                data=report_image,
                file_name=_export_filename("png"),
                mime="image/png",
                key="dl_graph_png",
            )
        else:
            st.caption("No valid graph trace is available for this report.")
        if active_report.properties.get("graph_a") and active_report.properties.get("graph_b"):
            from core.schema import LogicalPropertyGraph

            with st.expander("Find similar mechanisms in saved reports"):
                st.caption(
                    "Compares typed relations, degree patterns and two-step paths. "
                    "The overlap score is a retrieval heuristic, not evidence that a transfer works. "
                    "Relation synonyms are not inferred."
                )
                query_trace = st.selectbox(
                    "Compare this trace", ["graph_a", "graph_b"], key="retrieval_trace"
                )
                try:
                    mechanism_hits = rank_saved_graphs(
                        LogicalPropertyGraph.model_validate(active_report.properties[query_trace]),
                        all_reports,
                        exclude_id=active_report_id,
                    )
                except ValueError:
                    mechanism_hits = []
                if not mechanism_hits:
                    st.caption("No comparable saved graph trace found.")
                for hit in mechanism_hits:
                    st.write(hit.report.summary or hit.report.input_query)
                    st.caption(
                        f"Feature overlap: {hit.similarity:.1%} | shared features: {hit.shared_feature_count} | trace: {hit.trace} | "
                        f"Previous Critic verdict: {'consistent' if hit.report.hypothesis.is_consistent else 'rejected'}"
                    )
                    if st.button(
                        "Open this saved candidate", key=f"open_mechanism_{hit.report_id}"
                    ):
                        st.session_state[KEY_ACTIVE_REPORT] = hit.report.model_dump(mode="json")
                        st.session_state[KEY_ACTIVE_REPORT_ID] = hit.report_id
                        st.rerun()
        st.metric(
            "Critic's Confidence Score",
            f"{active_report.hypothesis.confidence:.2f}",
        )
        if active_report.properties.get("graph_a") and active_report.properties.get("graph_b"):
            from core.schema import LogicalPropertyGraph

            try:
                assessment = assess_structure(
                    active_report.hypothesis.mapping,
                    LogicalPropertyGraph.model_validate(active_report.properties["graph_a"]),
                    LogicalPropertyGraph.model_validate(active_report.properties["graph_b"]),
                )
                st.subheader("Relation checks")
                if not assessment.valid:
                    st.warning("The mapping has structural issues: " + "; ".join(assessment.issues))
                else:
                    st.write(
                        f"Source relations covered: {assessment.covered_edges}/{assessment.source_edges}"
                    )
                    st.write(
                        f"Exact directed relations preserved: {assessment.preserved_edges}/{assessment.covered_edges}"
                    )
                    if assessment.preservation is None:
                        st.caption("No mapped relation is available to evaluate.")
                    if assessment.unmatched_relations:
                        with st.expander("Relations to verify"):
                            for relation in assessment.unmatched_relations:
                                st.text(relation)
                st.caption(
                    "Literal label comparison; synonyms can differ. This is not experimental validation. "
                    "The Critic score is a model self-assessment, not a probability of scientific truth."
                )
            except ValueError:
                st.warning("Stored graph data cannot be validated for relation checks.")
        st.divider()
        include_sources = st.checkbox(
            "Include sources in export (PDF/Markdown)",
            value=False,
            key="include_sources",
        )
        col_md, col_pdf = st.columns(2)
        with col_md:
            md_content = generate_markdown(active_report, include_sources=include_sources)
            st.download_button(
                label="📄 Download .md",
                data=md_content,
                file_name=_export_filename("md"),
                mime="text/markdown",
                key="dl_md",
            )
        with col_pdf:
            pdf_bytes = generate_pdf(active_report, include_sources=include_sources)
            st.download_button(
                label="📑 Download .pdf",
                data=pdf_bytes,
                file_name=_export_filename("pdf"),
                mime="application/pdf",
                key="dl_pdf",
            )
        if active_report.properties.get("graph_a") and active_report.properties.get("graph_b"):
            try:
                record_json = build_research_record(active_report)
                st.download_button(
                    "Download verifiable research record (.json)",
                    data=record_json,
                    file_name=_export_filename("json"),
                    mime="application/json",
                    key="dl_record",
                )
                st.caption(
                    "Includes research text, graphs and available model/prompt provenance. "
                    "Review confidential content before sharing. API credentials are not included."
                )
            except ValueError:
                st.warning(
                    "This report has invalid graph data and cannot be exported as a research record."
                )
        st.divider()
        with st.expander("Publication metadata by DOI"):
            st.caption(
                "Crossref verifies bibliographic metadata only. Support for report claims is not assessed. "
                "References are saved with stored reports and included in downloads. "
                "For unsaved examples, additions remain in this session."
            )
            with st.form("reference_lookup"):
                doi_input = st.text_input("DOI or doi.org URL", placeholder="10.1038/nature14539")
                lookup_requested = st.form_submit_button("Look up DOI and add to this report")
            if lookup_requested:
                try:
                    with st.spinner("Looking up Crossref metadata..."):
                        reference = lookup_doi(doi_input)
                    updated_references = [
                        r for r in active_report.references if r.doi != reference.doi
                    ] + [reference]
                    if active_report_id is not None:
                        saved = librarian.save_references(
                            active_report_id,
                            active_report.references,
                            updated_references,
                        )
                        if not saved:
                            st.error(
                                "This report was changed or deleted. Reopen it from the knowledge base before adding a reference."
                            )
                            st.stop()
                    active_report.references = updated_references
                    st.session_state[KEY_ACTIVE_REPORT] = active_report.model_dump(mode="json")
                    st.rerun()
                except (ReferenceLookupError, ValueError) as error:
                    st.error(str(error))
                except (PyMongoError, sqlite3.Error):
                    st.error(
                        "The reference could not be saved. Check database availability and try again."
                    )
            for reference in active_report.references:
                st.write(reference.title)
                st.text(f"DOI: {reference.doi} | Year: {reference.publication_year or 'unknown'}")
                st.caption("Metadata found in Crossref; claim support not assessed.")
        with st.expander("Review evidence for findings"):
            reviewed_claims = {note.claim for note in active_report.evidence_notes}
            st.caption(
                f"{len(reviewed_claims)}/{len(active_report.findings)} findings have user-supplied reviews. "
                "These reviews and their source passages are not independently verified."
            )
            if active_report.references and active_report.findings:
                with st.form("finding_evidence_review"):
                    selected_claim = st.selectbox("Finding to review", active_report.findings)
                    selected_doi = st.selectbox(
                        "Attached publication DOI", [r.doi for r in active_report.references]
                    )
                    passage = st.text_area("Source passage you have read", max_chars=20000)
                    excerpt = st.text_area("Exact excerpt from that passage", max_chars=3000)
                    locator = st.text_input("Page, section or paragraph", max_chars=1000)
                    note_assessment = st.selectbox(
                        "Your assessment", ["uncertain", "supports", "contradicts"]
                    )
                    add_note = st.form_submit_button("Save this evidence review")
                if add_note:
                    try:
                        note = EvidenceNote.model_validate(
                            {
                                "claim": selected_claim,
                                "doi": selected_doi,
                                "source_passage": passage,
                                "excerpt": excerpt,
                                "locator": locator,
                                "assessment": note_assessment,
                                "reviewed_at": datetime.now(timezone.utc),
                            }
                        )
                        updated_notes = active_report.evidence_notes + [note]
                        if active_report_id is not None and not librarian.save_evidence_notes(
                            active_report_id,
                            active_report.evidence_notes,
                            updated_notes,
                        ):
                            st.error(
                                "The report or its reviews changed. Reopen the report before saving."
                            )
                            st.stop()
                        active_report.evidence_notes = updated_notes
                        st.session_state[KEY_ACTIVE_REPORT] = active_report.model_dump(mode="json")
                        st.rerun()
                    except ValueError:
                        st.error(
                            "Complete all fields and copy the excerpt exactly from the supplied passage."
                        )
                    except (PyMongoError, sqlite3.Error):
                        st.error(
                            "The review could not be saved. Check storage availability and retry."
                        )
            else:
                st.caption("Attach a publication by DOI before reviewing a finding.")
            for note in active_report.evidence_notes:
                st.write(f"**User assessment: {note.assessment}**")
                st.text(f"Finding: {note.claim}\nDOI: {note.doi}\nLocation: {note.locator}")
                st.text(note.excerpt)
                st.caption(
                    "User-supplied passage; publication authenticity and scientific support require review."
                )
        st.subheader("Research Report")
        st.write("**Summary**")
        st.write(active_report.summary or "(none)")
        st.write("**Findings**")
        for finding in active_report.findings:
            st.write(f"- {finding}")
        if not active_report.findings:
            st.write("(none)")
        st.write("**Recommendation**")
        st.write(active_report.recommendation or "(none)")

        with st.expander("Proposed experiment", expanded=True):
            if active_report.experiment_proposal is not None:
                for label, content in experiment_sections(active_report.experiment_proposal):
                    st.write(f"**{label}**")
                    st.text(content)
            else:
                st.info(
                    active_report.properties.get("experiment_proposal_issue")
                    or "No structured experiment proposal is available for this report."
                )
            st.caption(
                "An experiment proposal requires specialist review before use. "
                "No experimental results have been established by this report."
            )

        with st.expander("Engineering Action Plan", expanded=True):
            ap = active_report.action_plan
            st.write("**Transferable Mechanisms**")
            for m in ap.transferable_mechanisms:
                st.write(f"- {m}")
            if not ap.transferable_mechanisms:
                st.write("(none)")
            st.write("**Technical Roadmap**")
            for i, step in enumerate(ap.technical_roadmap, 1):
                st.write(f"{i}. {step}")
            if not ap.technical_roadmap:
                st.write("(none)")
            col1, col2 = st.columns(2)
            with col1:
                st.write("**Key Metrics**")
                for m in ap.key_metrics_to_track:
                    st.write(f"- {m}")
                if not ap.key_metrics_to_track:
                    st.write("(none)")
            with col2:
                st.write("**Potential Pitfalls**")
                for p in ap.potential_pitfalls:
                    st.write(f"- {p}")
                if not ap.potential_pitfalls:
                    st.write("(none)")

        with st.expander("Sources", expanded=False):
            if active_report.sources:
                for url in active_report.sources:
                    st.markdown(f"- [{url}]({url})")
            else:
                st.caption("(no sources collected)")

    elif not is_live_mode:
        # Demo/Archive Mode: pre-generated examples only
        st.warning(
            "Demo/Archive Mode: You are viewing pre-generated examples. "
            "Configure your model connection in the sidebar to activate Live mode."
        )
        st.title("Analogy-Engine: AI Research Workbench")
        st.subheader("Analogy Examples")
        st.caption(
            "High-quality scientific analogies. Provide your API credentials in the sidebar to generate new ones."
        )
        st.divider()
        examples = get_existing_data()
        for ex in examples:
            with st.container():
                st.subheader(ex.input_query or "Analogy")
                st.write(f"**Confidence:** {ex.hypothesis.confidence:.2f}")
                st.write(f"**Summary:** {ex.summary or 'N/A'}")
                with st.expander("View details"):
                    st.write("**Findings**")
                    for finding in ex.findings:
                        st.write(f"- {finding}")
                    st.write("**Recommendation**")
                    st.write(ex.recommendation or "N/A")
                    st.write("**Transferable Mechanisms**")
                    for m in ex.action_plan.transferable_mechanisms:
                        st.write(f"- {m}")
                    st.write("**Technical Roadmap**")
                    for i, step in enumerate(ex.action_plan.technical_roadmap, 1):
                        st.write(f"{i}. {step}")
                    if ex.sources:
                        st.write("**Sources**")
                        for url in ex.sources:
                            st.markdown(f"- [{url}]({url})")
                st.divider()

    else:
        # Live Mode: Generation + Demo examples (keys from .env or sidebar)
        st.success("Live Mode activated: Analogy generation available")
        if has_keys_from_env and not (has_api_key and has_endpoint):
            st.caption("Using API keys from .env (local). You can also view demo examples below.")
        st.divider()
        st.subheader("Multi-Agent Reasoning Console")
        st.caption(
            "Watch the AI agents collaborate in real-time (Scout → Matcher → Critic → Architect)"
        )
        with st.expander("Agent Activity Log", expanded=True):
            st.caption("Agent progress in real time")
            agent_log_placeholder = st.empty()
        agent_milestone_queue: queue.Queue[str] = queue.Queue()

        tab_generate, tab_examples = st.tabs(["Generate", "Examples"])

        with tab_examples:
            st.subheader("Analogy Examples")
            st.caption(
                "Pre-generated scientific analogies. Use the Generate tab to create new reports."
            )
            st.divider()
            examples = get_existing_data()
            for ex in examples:
                with st.container():
                    st.subheader(ex.input_query or "Analogy")
                    st.write(f"**Confidence:** {ex.hypothesis.confidence:.2f}")
                    st.write(f"**Summary:** {ex.summary or 'N/A'}")
                    with st.expander("View details"):
                        st.write("**Findings**")
                        for finding in ex.findings:
                            st.write(f"- {finding}")
                        st.write("**Recommendation**")
                        st.write(ex.recommendation or "N/A")
                        st.write("**Transferable Mechanisms**")
                        for m in ex.action_plan.transferable_mechanisms:
                            st.write(f"- {m}")
                        st.write("**Technical Roadmap**")
                        for i, step in enumerate(ex.action_plan.technical_roadmap, 1):
                            st.write(f"{i}. {step}")
                        if ex.sources:
                            st.write("**Sources**")
                            for url in ex.sources:
                                st.markdown(f"- [{url}]({url})")
                    st.divider()

        with tab_generate:
            st.title("Analogy-Engine: AI Research Workbench")
            st.markdown(
                "Compare two domains (e.g. hydraulics vs. electronics), or use Researcher Mode "
                "to discover analogies for your problem. Click **New research** in the sidebar to start."
            )
            st.divider()

            tab_dual, tab_researcher = st.tabs(["Dual Domain", "Researcher Mode"])

            with tab_dual:
                st.subheader("Dual Domain")
                st.caption("Enter a source and a target domain to find the analogy between them.")
                text_source = st.text_area(
                    "Source Domain",
                    value="",
                    placeholder=PLACEHOLDER_SOURCE,
                    height=100,
                    help="Text describing the source domain.",
                    key="dual_source",
                )
                text_target = st.text_area(
                    "Target Domain",
                    value="",
                    placeholder=PLACEHOLDER_TARGET,
                    height=100,
                    help="Text describing the target domain.",
                    key="dual_target",
                )

                if st.button("Launch Analysis", key="btn_dual"):
                    src = text_source.strip()
                    tgt = text_target.strip()
                    if not src or not tgt:
                        st.error(
                            "Please fill in both fields (Source Domain and Target Domain) before launching the analysis."
                        )
                        st.stop()
                    try:
                        llm_config = _get_live_llm_config()
                    except ValueError as e:
                        st.error(f"Configuration: {e}")
                        st.stop()
                    st.info("Analysis running… (2–5 minutes depending on API calls)")
                    with st.expander("Reasoning Process", expanded=True):
                        st.caption("Live output (scrollable)")
                        with st.container(height=320):
                            log_area = st.empty()
                    log_queue_dual: queue.Queue[str] = queue.Queue()
                    ctx = get_script_run_ctx() if get_script_run_ctx is not None else None
                    original_start = threading.Thread.start
                    if ctx is not None and add_script_run_ctx is not None:

                        def _patched_start(self: threading.Thread) -> None:
                            add_script_run_ctx(self, ctx)
                            original_start(self)

                        threading.Thread.start = _patched_start  # type: ignore[method-assign]
                    try:
                        pipeline_done: list[bool] = [False]
                        pipeline_error: list[BaseException | None] = [None]

                        def _run_pipeline_thread() -> None:
                            try:
                                run_pipeline(
                                    llm_config,
                                    src,
                                    tgt,
                                    filter_academic=st.session_state.get("filter_academic", False),
                                    filter_rd=st.session_state.get("filter_rd", False),
                                    filter_noise=st.session_state.get("filter_noise", True),
                                    log_placeholder=log_area,
                                    log_queue=log_queue_dual,
                                    milestone_placeholder=agent_log_placeholder,
                                    milestone_queue=agent_milestone_queue,
                                    external_log_drain=True,
                                )
                            except BaseException as e:
                                pipeline_error[0] = e
                            finally:
                                pipeline_done[0] = True

                        pipeline_thread = threading.Thread(target=_run_pipeline_thread)
                        pipeline_thread.start()
                        log_buffer_dual: list[str] = []
                        milestone_buffer_dual: list[str] = []
                        while not pipeline_done[0]:
                            _drain_and_show(log_queue_dual, log_area, log_buffer_dual)
                            _drain_milestones(
                                agent_milestone_queue,
                                agent_log_placeholder,
                                milestone_buffer_dual,
                            )
                            time.sleep(0.2)
                        pipeline_thread.join()
                        _drain_and_show(log_queue_dual, log_area, log_buffer_dual)
                        _drain_milestones(
                            agent_milestone_queue,
                            agent_log_placeholder,
                            milestone_buffer_dual,
                        )
                        if pipeline_error[0]:
                            raise pipeline_error[0]
                        st.rerun()
                    except AgentOutputError as error:
                        st.error(str(error))
                    except Exception:
                        st.error(
                            "The analysis could not be completed. Test the model connection and try again; "
                            "the provider may be unavailable or the response may be invalid."
                        )
                    finally:
                        threading.Thread.start = original_start  # type: ignore[method-assign]

            with tab_researcher:
                st.subheader("Researcher Mode")
                st.caption(
                    "Describe your problem; the Visionary will suggest a far-removed source domain, "
                    "then the full pipeline runs to build the analogy."
                )
                problem_text = st.text_area(
                    "Describe your current problem or research topic",
                    value="",
                    height=120,
                    placeholder=(
                        "How to transfer information instantly between two distant points "
                        "without a physical medium?"
                    ),
                    help="Use concepts (subject, goal, phenomenon) for better results.",
                    key="researcher_problem",
                )

                if st.button("Discover Analogies", key="btn_researcher"):
                    problem = problem_text.strip()
                    if not problem:
                        st.warning("Please describe your problem or research topic.")
                    else:
                        try:
                            llm_config = _get_live_llm_config()
                        except ValueError as e:
                            st.error(f"Configuration: {e}")
                            st.stop()
                        st.info("Analysis running… (2–5 minutes depending on API calls)")
                        with st.expander("Reasoning Process", expanded=True):
                            st.caption("Live output (scrollable)")
                            with st.container(height=320):
                                log_area_res = st.empty()
                        log_queue_res: queue.Queue[str] = queue.Queue()
                        ctx = get_script_run_ctx() if get_script_run_ctx is not None else None
                        original_start = threading.Thread.start
                        if ctx is not None and add_script_run_ctx is not None:

                            def _patched_start_res(self: threading.Thread) -> None:
                                add_script_run_ctx(self, ctx)
                                original_start(self)

                            threading.Thread.start = _patched_start_res  # type: ignore[method-assign]
                        try:
                            visionary = Visionary(llm_config=llm_config)
                            writer_res = QueueLogWriter(log_queue_res)
                            result_holder: list[str | None] = [None]

                            def _run_visionary() -> None:
                                with (
                                    contextlib.redirect_stdout(writer_res),
                                    contextlib.redirect_stderr(writer_res),
                                ):
                                    print("[Visionary] Suggesting source domain...")
                                    result_holder[0] = _run_async(visionary.process(problem))
                                    if result_holder[0]:
                                        s = result_holder[0][:150]
                                        print(
                                            f"[Visionary] Suggestion: {s}"
                                            f"{'...' if len(result_holder[0]) > 150 else ''}"
                                        )

                            visionary_thread = threading.Thread(target=_run_visionary)
                            visionary_thread.start()
                            log_buffer_res: list[str] = []
                            with st.status("Visionary suggesting source domain...", expanded=True):
                                while visionary_thread.is_alive():
                                    _drain_and_show(log_queue_res, log_area_res, log_buffer_res)
                                    time.sleep(0.3)
                                visionary_thread.join()
                                _drain_and_show(log_queue_res, log_area_res, log_buffer_res)
                            suggested_source = result_holder[0]
                            if suggested_source:
                                st.info(f"**Visionary suggests looking at:** {suggested_source}")
                                pipeline_done_res: list[bool] = [False]
                                pipeline_error_res: list[BaseException | None] = [None]

                                def _run_pipeline_res_thread() -> None:
                                    try:
                                        run_pipeline(
                                            llm_config,
                                            suggested_source,
                                            problem,
                                            filter_academic=st.session_state.get(
                                                "filter_academic", False
                                            ),
                                            filter_rd=st.session_state.get("filter_rd", False),
                                            filter_noise=st.session_state.get("filter_noise", True),
                                            log_placeholder=log_area_res,
                                            log_queue=log_queue_res,
                                            milestone_placeholder=agent_log_placeholder,
                                            milestone_queue=agent_milestone_queue,
                                            external_log_drain=True,
                                        )
                                    except BaseException as e:
                                        pipeline_error_res[0] = e
                                    finally:
                                        pipeline_done_res[0] = True

                                pipeline_thread_res = threading.Thread(
                                    target=_run_pipeline_res_thread
                                )
                                pipeline_thread_res.start()
                                milestone_buffer_res: list[str] = []
                                while not pipeline_done_res[0]:
                                    _drain_and_show(
                                        log_queue_res,
                                        log_area_res,
                                        log_buffer_res,
                                    )
                                    _drain_milestones(
                                        agent_milestone_queue,
                                        agent_log_placeholder,
                                        milestone_buffer_res,
                                    )
                                    time.sleep(0.2)
                                pipeline_thread_res.join()
                                _drain_and_show(log_queue_res, log_area_res, log_buffer_res)
                                _drain_milestones(
                                    agent_milestone_queue,
                                    agent_log_placeholder,
                                    milestone_buffer_res,
                                )
                                if pipeline_error_res[0]:
                                    raise pipeline_error_res[0]
                                st.rerun()
                            else:
                                st.error("Visionary did not return a source suggestion.")
                        except AgentOutputError as error:
                            st.error(str(error))
                        except Exception:
                            st.error(
                                "The analysis could not be completed. Test the model connection and try again; "
                                "the provider may be unavailable or the response may be invalid."
                            )
                        finally:
                            threading.Thread.start = original_start  # type: ignore[method-assign]


if __name__ == "__main__":
    main()
