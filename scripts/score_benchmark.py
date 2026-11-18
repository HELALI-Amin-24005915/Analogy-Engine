"""Score predictions offline: python -m scripts.score_benchmark answers.json."""

import argparse
import json
from pathlib import Path

from core.benchmark import BenchmarkAnswer, load_cases, score_answers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path)
    parser.add_argument(
        "--corpus",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "benchmarks/transport-v1.json",
    )
    args = parser.parse_args()
    try:
        cases, digest = load_cases(args.corpus)
        answers = [
            BenchmarkAnswer.model_validate(item) for item in json.loads(args.answers.read_text())
        ]
        results = score_answers(cases, answers)
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.exit(1, f"Cannot score predictions: {error}\n")
    print(
        json.dumps(
            {
                "corpus_sha256": digest,
                "total_cases": len(cases),
                "correct": sum(result.status == "correct" for result in results),
                "results": [result.model_dump() for result in results],
                "limitations": (
                    "Development arithmetic and transfer checks only; "
                    "explanations require human review."
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
