"""Command line entry point: `python -m myenergi_importer <command>`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .client import MyenergiClient
from .config import ConfigError, load_myenergi
from .discovery import run_discovery


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="myenergi_importer")
    sub = parser.add_subparsers(dest="command", required=True)

    disc = sub.add_parser("discovery", help="read-only exploration of the myenergi cloud")
    disc.add_argument("--raw-dir", type=Path, default=Path("/data/raw"),
                      help="raw samples; must be outside the repository")  # fmt: skip
    disc.add_argument("--samples-dir", type=Path, default=Path("/samples"),
                      help="anonymised excerpts (docs/discovery/samples)")  # fmt: skip
    disc.add_argument("--refresh-samples", type=int, default=4)
    disc.add_argument("--refresh-interval", type=float, default=10.0)
    disc.add_argument("--rate-probe", type=int, default=0,
                      help="send N requests at 1 per second to look for rate limiting")  # fmt: skip

    args = parser.parse_args(argv)
    try:
        serial, api_key = load_myenergi()
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.command == "discovery":
        with (
            MyenergiClient(serial, api_key, min_interval=1.0) as client,
            MyenergiClient(serial, "invalid-key-probe", min_interval=1.0) as wrong,
        ):
            summary = run_discovery(
                client,
                hub_serial=serial,
                api_key=api_key,
                raw_dir=args.raw_dir,
                samples_dir=args.samples_dir,
                refresh_samples=args.refresh_samples,
                refresh_interval=args.refresh_interval,
                rate_probe=args.rate_probe,
                wrong_key_client=wrong,
            )
        print(f"discovery finished: {len(summary['devices'])} device(s), "
              f"{summary['requests_made']} requests")  # fmt: skip
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
