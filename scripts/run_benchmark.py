"""Collect baseline model answers on public development cases (uses provider quota).

python -m scripts.run_benchmark --output /tmp/answers.json
Configuration uses the same .env settings as the application. Reference answers
and rationales are never sent to the model. This is a single-assistant baseline.
"""

import argparse
import json
import time
from pathlib import Path

import autogen
from pydantic import ValidationError

from core.benchmark import BenchmarkAnswer, load_cases
from core.config import build_llm_config

PROMPT = (
    "Solve this physical scaling question under exactly its stated assumptions. "
    'Return only JSON: {"case_id": "given ID", "ratio": number, '
    '"transfer_supported": boolean, "explanation": "brief reasoning"}. '
    "The ratio is the electrical current after/before. The boolean answers only "
    "the specific transfer claim in the question. Do not invent experiments or results."
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--corpus",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "benchmarks/transport-v1.json",
    )
    args = parser.parse_args()
    cases, digest = load_cases(args.corpus)
    if args.output.exists() or args.output.with_suffix(".metadata.json").exists():
        parser.error("Choose new output paths; existing research results are not overwritten.")
    config = build_llm_config()
    config.update(temperature=0, max_tokens=512, timeout=90, cache_seed=None)
    answers = []
    outcomes = []
    for case in cases:
        started = time.monotonic()
        agent = autogen.AssistantAgent(name="baseline", system_message=PROMPT, llm_config=config)
        content = ""
        try:
            reply = agent.generate_reply(
                messages=[
                    {
                        "role": "user",
                        "content": json.dumps({"case_id": case.id, "question": case.question}),
                    }
                ]
            )
            content = (
                reply
                if isinstance(reply, str)
                else reply.get("content", "")
                if isinstance(reply, dict)
                else ""
            )
            # A fenced response is accepted, arbitrary prose or missing fields are not.
            content = content.strip()
            if content.startswith("```json") and content.endswith("```"):
                content = content[7:-3].strip()
            answer = BenchmarkAnswer.model_validate_json(content)
            if answer.case_id != case.id:
                raise ValueError("Wrong case ID.")
            answers.append(answer.model_dump())
            state = "parsed"
        except (ValidationError, ValueError, TypeError):
            state = "invalid_answer"
        except Exception:
            # Do not archive raw exceptions which can include provider credentials or URLs.
            state = "request_failed"
        outcomes.append(
            {
                "case_id": case.id,
                "state": state,
                "response": content,
                "seconds": round(time.monotonic() - started, 3),
            }
        )
    args.output.write_text(json.dumps(answers, indent=2), encoding="utf-8")
    args.output.with_suffix(".metadata.json").write_text(
        json.dumps(
            {
                "mode": "single_assistant_baseline",
                "corpus_sha256": digest,
                "model": config["config_list"][0]["model"],
                "prompt": PROMPT,
                "temperature": 0,
                "max_tokens": 512,
                "outcomes": outcomes,
                "limitations": (
                    "Public development set; not held out. "
                    "No equal-budget engine comparison performed."
                ),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved {len(answers)}/{len(cases)} parsed answers. Score missing cases as failures.")


if __name__ == "__main__":
    main()
