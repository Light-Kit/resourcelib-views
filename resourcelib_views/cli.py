"""Command-line interface for resourcelib-views.

Two subcommands:

    resourcelib-views rank <yaml> --by {people|institutes|themes} [--top N]
    resourcelib-views generate <yaml> --out <dir> [--top-people N] [--top-institutes N] [--top-themes N]
"""

from __future__ import annotations

import argparse
import pathlib
import sys

from resourcelib import load, validate
from resourcelib.validator import ValidationError

from .generate import generate_dossiers
from .rank import rank_institutes, rank_people, rank_themes

_RANKERS = {
    "people": rank_people,
    "institutes": rank_institutes,
    "themes": rank_themes,
}


def _load(path: str):
    doc = load(path)
    try:
        validate(doc)
    except ValidationError as e:
        sys.stderr.write("\n".join(e.errors) + "\n")
        sys.exit(2)
    return doc


def cmd_rank(args: argparse.Namespace) -> int:
    doc = _load(args.yaml)
    ranker = _RANKERS[args.by]
    rankings = ranker(doc, top_n=args.top)
    width = max((len(r.display) for r in rankings), default=20)
    for i, r in enumerate(rankings, start=1):
        print(f"{i:>3}. {r.display:<{width}}  {r.score:>4}  {r.slug}")
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    doc = _load(args.yaml)
    out_dir = pathlib.Path(args.out)
    written = generate_dossiers(
        doc,
        out_dir,
        top_people=args.top_people,
        top_institutes=args.top_institutes,
        top_themes=args.top_themes,
    )
    print(f"Wrote {len(written)} files under {out_dir}/")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="resourcelib-views")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_rank = sub.add_parser("rank", help="Print ranked entities to stdout.")
    p_rank.add_argument("yaml")
    p_rank.add_argument(
        "--by",
        required=True,
        choices=sorted(_RANKERS.keys()),
        help="What to rank.",
    )
    p_rank.add_argument("--top", type=int, default=10)
    p_rank.set_defaults(func=cmd_rank)

    p_gen = sub.add_parser("generate", help="Write dossier .md pages.")
    p_gen.add_argument("yaml")
    p_gen.add_argument("--out", required=True, help="Output directory.")
    p_gen.add_argument("--top-people", type=int, default=10)
    p_gen.add_argument("--top-institutes", type=int, default=10)
    p_gen.add_argument("--top-themes", type=int, default=10)
    p_gen.set_defaults(func=cmd_generate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
