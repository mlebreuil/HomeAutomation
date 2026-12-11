"""Command line entry point: `python -m myenergi_importer <command>`."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from .backfill import run_backfill
from .client import AuthError, MyenergiClient
from .config import ConfigError, load_myenergi, load_settings
from .discovery import run_discovery
from .influx import Writer
from .repair import run_repair


def _date_argument(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD format") from exc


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

    backfill = sub.add_parser("backfill", help="import Zappi history from the myenergi cloud")
    backfill.add_argument(
        "--start-date",
        type=_date_argument,
        default=date(2021, 2, 1),
        help="earliest history date (default: 2021-02-01, based on discovery)",
    )
    backfill.add_argument("--end-date", type=_date_argument, default=datetime.now(UTC).date())
    backfill.add_argument(
        "--progress-file", type=Path, default=Path("/data/backfill-progress.json")
    )

    repair = sub.add_parser(
        "repair", help="re-read recent history, fill gaps and mark them repaired"
    )
    repair.add_argument("--days", type=int, default=None, help="days to re-read (REPAIR_DAYS, 7)")

    args = parser.parse_args(argv)
    if args.command == "discovery":
        try:
            serial, api_key = load_myenergi()
        except ConfigError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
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

    if args.command == "backfill":
        try:
            settings = load_settings()
        except ConfigError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

        writer = Writer(settings)
        try:
            with MyenergiClient(settings.hub_serial, settings.api_key, min_interval=1.0) as client:
                result = run_backfill(
                    client,
                    writer,
                    start_date=args.start_date,
                    end_date=args.end_date,
                    progress_file=args.progress_file,
                )
        except AuthError:
            writer.record_access_refused()
            print("error: the cloud refused the API key (cause: access)", file=sys.stderr)
            return 4
        finally:
            writer.close()

        summary = (
            f"backfill {result.outcome}: {result.points_written} points; "
            f"next date {result.next_date.isoformat()}"
        )
        if result.retry_after is not None:
            summary += f"; retry after {result.retry_after}s"
        elif result.outcome == "partial":
            summary += "; re-run later to resume"
        if result.dropped_house_consumption:
            summary += (
                "; omitted house consumption for "
                f"{result.dropped_house_consumption} invalid history rows"
            )
        if result.suppressed_generation_days:
            summary += (
                "; generation and consumption skipped for "
                f"{result.suppressed_generation_days} days with implausible generation"
            )
        print(summary)
        return 0 if result.outcome == "complete" else 3

    if args.command == "repair":
        try:
            settings = load_settings()
        except ConfigError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        writer = Writer(settings)
        try:
            with MyenergiClient(settings.hub_serial, settings.api_key, min_interval=1.0) as client:
                outcome = run_repair(client, writer, days=args.days or settings.repair_days)
        except AuthError:
            writer.record_access_refused()
            print("error: the cloud refused the API key (cause: access)", file=sys.stderr)
            return 4
        finally:
            writer.close()
        print(
            f"repair {outcome.outcome}: {outcome.points_written} points; "
            f"{outcome.gaps_repaired} gaps repaired, {outcome.gaps_left} left"
        )
        return 0 if outcome.outcome == "complete" else 3

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
