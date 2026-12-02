"""Archive result sheets: store each file by hash and record what changed.

Event types written to the log:
- sheet.first_seen   a sheet was seen for the first time
- sheet.changed      the file at a source changed (DOC-3 candidate)
- sheet.missing      a sheet seen before now returns 404 or 410
- sheet.reappeared   a missing sheet is available again
- run.completed      summary of one archive run

Unchanged sheets add nothing to the log, so the log grows only when
something happens. Fetch failures are recorded in the JSON operational log.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Iterable

from .eventlog import EventLog, utc_now
from .logs import log
from .sources import Fetcher, SourceItem
from .store import BlobStore

logger = logging.getLogger("openvote.archiver")

SHEET_EVENTS = {"sheet.first_seen", "sheet.changed", "sheet.missing", "sheet.reappeared"}


@dataclass
class SheetState:
    sha256: str
    missing: bool = False


def replay_state(events: EventLog) -> dict[tuple[str, str], SheetState]:
    """Rebuild current state from the log alone. There is no separate mutable database."""
    state: dict[tuple[str, str], SheetState] = {}
    for record in events.records():
        if record["type"] not in SHEET_EVENTS:
            continue
        data = record["data"]
        key = (data["election_id"], data["pu_code"])
        if record["type"] == "sheet.missing":
            state[key].missing = True
        else:
            state[key] = SheetState(sha256=data["sha256"], missing=False)
    return state


class Archiver:
    def __init__(
        self,
        store: BlobStore,
        events: EventLog,
        fetcher: Fetcher,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.store = store
        self.events = events
        self.fetcher = fetcher
        self._clock = clock

    def run(self, items: Iterable[SourceItem]) -> dict[str, int]:
        started_at = self._clock().isoformat(timespec="milliseconds")
        state = replay_state(self.events)
        counts: Counter[str] = Counter()

        for item in items:
            outcome = self._archive_one(item, state)
            counts[outcome] += 1

        summary: dict[str, Any] = {"started_at": started_at, "counts": dict(sorted(counts.items()))}
        self.events.append("run.completed", summary)
        log(logger, logging.INFO, "archive.run_completed", **summary)
        return dict(counts)

    def _archive_one(self, item: SourceItem, state: dict[tuple[str, str], SheetState]) -> str:
        key = (item.election_id, item.pu_code)
        previous = state.get(key)
        fetched_at = self._clock().isoformat(timespec="milliseconds")
        result = self.fetcher.fetch(item.url)
        base = {
            "election_id": item.election_id,
            "pu_code": item.pu_code,
            "source_url": item.url,
            "fetched_at": fetched_at,
        }

        if not result.usable:
            log(logger, logging.WARNING, "archive.not_usable", reason=result.reason, **base)
            if previous and not previous.missing and result.status in (404, 410):
                self.events.append("sheet.missing", {**base, "sha256": previous.sha256, "http_status": result.status})
                previous.missing = True
                return "missing"
            return "failed"

        sha = self.store.put(result.content)
        details = {
            **base,
            "sha256": sha,
            "size": len(result.content),
            "content_type": result.content_type,
            "inec_uploaded_at": item.inec_uploaded_at,
        }

        if previous is None:
            self.events.append("sheet.first_seen", details)
            state[key] = SheetState(sha256=sha)
            return "first_seen"
        if previous.sha256 != sha:
            self.events.append("sheet.changed", {**details, "previous_sha256": previous.sha256})
            state[key] = SheetState(sha256=sha)
            return "changed"
        if previous.missing:
            self.events.append("sheet.reappeared", details)
            previous.missing = False
            return "reappeared"
        log(logger, logging.DEBUG, "archive.unchanged", sha256=sha, **base)
        return "unchanged"
