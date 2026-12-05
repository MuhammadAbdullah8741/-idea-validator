from __future__ import annotations

import argparse
from pathlib import Path

from eval.cases import VERDICTS, mark_reviewed, read_cases, write_cases


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Attach one genuine human verdict to an evaluation case."
    )
    parser.add_argument("cases", type=Path)
    parser.add_argument("case_id")
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--verdict", required=True, choices=VERDICTS)
    parser.add_argument("--notes", required=True)
    args = parser.parse_args()
    cases = read_cases(args.cases)
    reviewed = mark_reviewed(
        cases,
        args.case_id,
        reviewer=args.reviewer,
        verdict=args.verdict,
        notes=args.notes,
    )
    write_cases(args.cases, reviewed)
    print(f"reviewed {args.case_id} as {args.verdict} by {args.reviewer}")


if __name__ == "__main__":
    main()
