"""Command line: openvote archive | verify | root."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import IntegrityError
from .archiver import Archiver
from .eventlog import EventLog, verify
from .logs import setup_logging
from .merkle import merkle_root
from .sources import Fetcher, read_sources_csv
from .store import BlobStore

BLOB_DIR = "blobs"
EVENTS_FILE = "events.jsonl"


def cmd_archive(args: argparse.Namespace) -> int:
    data = Path(args.data)
    items = read_sources_csv(Path(args.sources))
    store = BlobStore(data / BLOB_DIR)
    events = EventLog(data / EVENTS_FILE)
    with Fetcher.make_client() as client:
        fetcher = Fetcher(client, min_interval=args.min_interval)
        counts = Archiver(store, events, fetcher).run(items)
    print(json.dumps({"counts": counts, "events": events.count, "head": events.head}, sort_keys=True))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    data = Path(args.data)
    problems: list[str] = []

    result = verify(data / EVENTS_FILE)
    problems.extend(result.problems)

    store = BlobStore(data / BLOB_DIR)
    problems.extend(store.verify_all())

    if result.ok:
        for record in EventLog(data / EVENTS_FILE).records():
            sha = record.get("data", {}).get("sha256")
            if sha and not store.has(sha):
                problems.append(f"event {record['seq']} refers to missing blob {sha}")

    report = {"ok": not problems, "events": result.count, "head": result.head, "problems": problems}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not problems else 1


def cmd_root(args: argparse.Namespace) -> int:
    data = Path(args.data)
    result = verify(data / EVENTS_FILE)
    if not result.ok:
        print(json.dumps({"ok": False, "problems": result.problems}, indent=2), file=sys.stderr)
        return 1
    lines = EventLog(data / EVENTS_FILE).lines()
    if args.upto is not None:
        lines = lines[: args.upto + 1]
    root = merkle_root(lines).hex()
    print(json.dumps({"merkle_root": root, "events": len(lines), "rfc": 6962}, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="openvote", description=__doc__)
    parser.add_argument("--log-level", default="INFO")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("archive", help="fetch and archive every URL in a sources CSV")
    p.add_argument("--sources", required=True, help="CSV with columns election_id, pu_code, url[, inec_uploaded_at]")
    p.add_argument("--data", required=True, help="data directory")
    p.add_argument("--min-interval", type=float, default=2.0, help="minimum seconds between requests")
    p.set_defaults(func=cmd_archive)

    p = sub.add_parser("verify", help="check the event log chain and every stored file")
    p.add_argument("--data", required=True)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("root", help="print the RFC 6962 Merkle root of the event log")
    p.add_argument("--data", required=True)
    p.add_argument("--upto", type=int, default=None, help="last seq to include (default: all)")
    p.set_defaults(func=cmd_root)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.log_level)
    try:
        return args.func(args)
    except IntegrityError as exc:
        print(json.dumps({"ok": False, "integrity_error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
