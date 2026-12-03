"""CLI: python -m loadgen.run --mix mixed --minutes 10 --rps 4"""

from __future__ import annotations

import argparse

from loadgen.mixes import MIXES


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--mix", choices=MIXES, required=True)
    p.add_argument("--minutes", type=float, default=10)
    p.add_argument("--rps", type=float, default=2.0)
    args = p.parse_args()
    raise NotImplementedError(f"M6: drive {args.mix} for {args.minutes} min at {args.rps} rps")


if __name__ == "__main__":
    main()
