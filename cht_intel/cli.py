"""Command-line interface for CHT OSINT Intel."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cht_intel.config import BASE_DIR, DEFAULT_DB_PATH
from cht_intel.db import IntelDatabase
from cht_intel.exports import export_static_bundle
from cht_intel.pipeline import run_acled_import, run_live_ingestion, run_sample_seed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CHT OSINT Intel CLI")
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to SQLite database file",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("seed", help="Populate database with offline sample CHT events")

    ingest_cmd = sub.add_parser("ingest", help="Run live public RSS and GDELT ingestion")
    ingest_cmd.add_argument("--no-gdelt", action="store_true", help="Skip GDELT API query")

    acled_cmd = sub.add_parser("import-acled", help="Import an ACLED CSV dataset")
    acled_cmd.add_argument("csv_path", type=Path, help="Path to ACLED CSV export")

    sub.add_parser("summary", help="Print JSON summary metrics from the database")

    export_cmd = sub.add_parser(
        "export-static",
        help="Export static dashboard and JSON/GeoJSON/CSV/SITREP snapshot",
    )
    export_cmd.add_argument(
        "--out-dir",
        type=Path,
        default=BASE_DIR / "docs",
        help="Output directory for static bundle (default: docs/)",
    )

    args = parser.parse_args(argv)
    db = IntelDatabase(args.db)

    if args.command == "seed":
        stats = run_sample_seed(db)
        print(json.dumps(stats.__dict__, indent=2))
    elif args.command == "ingest":
        results = run_live_ingestion(db, include_gdelt=not args.no_gdelt)
        print(json.dumps([r.__dict__ for r in results], indent=2))
    elif args.command == "import-acled":
        stats = run_acled_import(db, args.csv_path)
        print(json.dumps(stats.__dict__, indent=2))
    elif args.command == "summary":
        print(json.dumps(db.get_summary_metrics(), indent=2))
    elif args.command == "export-static":
        result = export_static_bundle(db, args.out_dir)
        print(json.dumps(result, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
