"""Verify exported research records without network, models, or database access.

Usage: python -m scripts.verify_research_record path/to/record.json
"""

import argparse
import json
from pathlib import Path

from core.reproducibility import verify_research_record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        result = verify_research_record(args.record.read_text(encoding="utf-8"))
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.exit(1, f"Verification failed: {error}\n")
    print(json.dumps(result, indent=2))
    print("Digest and structural recomputation verified. Scientific truth is not established.")


if __name__ == "__main__":
    main()
