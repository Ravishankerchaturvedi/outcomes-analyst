"""Command line entry point for outcomes-analyst."""

from __future__ import annotations

import argparse
import json
import sys

from .core import (
    DEFAULT_MIN_SAMPLE,
    DEFAULT_OVER,
    DEFAULT_TOP,
    DEFAULT_UNDER,
    InputError,
    analyze_csv,
    format_text,
)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise InputError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="outcomes-analyst",
        description=(
            "Find over- and under-performing posts in an exported metrics CSV "
            "and explain the gap with measurable caption, format and timing features."
        ),
    )
    parser.add_argument("csv", help="path to a UTF-8 CSV export")
    parser.add_argument(
        "--over",
        type=float,
        default=DEFAULT_OVER,
        help="multiple of the account median that counts as over-performing (default 3.0)",
    )
    parser.add_argument(
        "--under",
        type=float,
        default=DEFAULT_UNDER,
        help="multiple of the account median that counts as under-performing (default 0.6)",
    )
    parser.add_argument(
        "--min-sample",
        type=int,
        default=DEFAULT_MIN_SAMPLE,
        help="minimum posts before an account median is trusted (default 3)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=DEFAULT_TOP,
        help="maximum posts returned per list (default 10)",
    )
    parser.add_argument("--json", action="store_true", help="print JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        report = analyze_csv(
            args.csv,
            over=args.over,
            under=args.under,
            min_sample=args.min_sample,
            top=args.top,
        )
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 64
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_text(report))
    return 0
