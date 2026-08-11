"""Initial command-line entry point.

The command surface is expanded in later milestones. Keeping the entry point
usable from the first commit makes package installation and smoke testing
straightforward.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from .version import __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the bootstrap parser without side effects."""

    parser = argparse.ArgumentParser(
        prog="gpu-guard",
        description="Local-first GPU and VRAM safety decisions.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"gpu-guard {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the bootstrap CLI."""

    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover - exercised by the console script
    raise SystemExit(main())
