"""The ``gallery`` command: check the studies and build the site."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gallery_tools.config import GalleryError, load


def _check(args: argparse.Namespace) -> int:
    """Check every study, and that it can be published."""
    from gallery_tools.study import discover, local_modules

    gallery = load(args.root)
    failed = 0
    studies = discover(gallery)
    local = local_modules(gallery)
    for study in studies:
        for problem in study.problems(gallery) + study.public_problems(gallery, local):
            print(f"{study.stem}: {problem}")
            failed += 1
    print(f"{len(studies)} studies, {failed} problems")
    return 1 if failed else 0


def _list(args: argparse.Namespace) -> int:
    """List the studies with their kind and codes."""
    from gallery_tools.study import discover

    for study in discover(load(args.root)):
        print(f"{study.stem:40s} {study.kind:12s} {', '.join(study.codes)}")
    return 0


def _catalogue(args: argparse.Namespace) -> int:
    """Check the metadata, and write or check the catalogue index and README tables."""
    from gallery_tools.catalogue import audit, write
    from gallery_tools.catalogue import load as load_catalogue

    catalogue = load_catalogue(args.root)
    entries, problems = audit(catalogue)
    if not problems:
        problems = write(catalogue, entries, check=args.check)
    for problem in problems:
        print(problem)
    print(f"{len(entries)} studies, {len(problems)} problems")
    return 1 if problems else 0


def _build(args: argparse.Namespace) -> int:
    """Build the Studies pages."""
    from gallery_tools.build import build

    build(
        load(args.root),
        args.stems,
        rerun=args.rerun or [],
        rerun_all=args.rerun == [],
        cached_only=args.cached_only,
        preset=args.preset,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the ``gallery`` command."""
    parser = argparse.ArgumentParser(prog="gallery", description=__doc__)
    parser.add_argument(
        "--root", type=Path, help="the gallery (default: found from the cwd)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check study.yml of every study")
    check.set_defaults(func=_check)

    listing = sub.add_parser("list", help="list the studies")
    listing.set_defaults(func=_list)

    catalogue = sub.add_parser(
        "catalogue",
        help="check study.yml and write the catalogue index and README tables",
    )
    catalogue.add_argument(
        "--check",
        action="store_true",
        help="report stale catalogue.json or README tables instead of writing them",
    )
    catalogue.set_defaults(func=_catalogue)

    build = sub.add_parser("build", help="build the Studies pages (cache first)")
    build.add_argument("stems", nargs="*", help="studies to build (default: all)")
    build.add_argument(
        "--rerun",
        nargs="*",
        metavar="STEM",
        default=None,
        help="rerun these studies' simulations (all without a name)",
    )
    build.add_argument(
        "--cached-only",
        action="store_true",
        help="never run a simulation: fail if a result is not cached (CI)",
    )
    build.add_argument("--preset", help="build this preset instead of the docs preset")
    build.set_defaults(func=_build)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except GalleryError as error:
        print(f"gallery: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
