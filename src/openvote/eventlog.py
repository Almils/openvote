"""Append-only, hash-chained event log.

Each line is one canonical JSON record. Each record holds the SHA-256 of
the previous line, so editing, removing or reordering any past line
breaks the chain and is detected by verify().
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from . import IntegrityError
from .logs import log

logger = logging.getLogger("openvote.eventlog")

GENESIS = "0" * 64


def canonical(obj: dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def line_hash(line: bytes) -> str:
    return hashlib.sha256(line).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class VerifyResult:
    ok: bool
    count: int
    head: str
    problems: list[str] = field(default_factory=list)


def _raw_lines(path: Path) -> list[bytes]:
    if not path.exists():
        return []
    data = path.read_bytes()
    if not data:
        return []
    if not data.endswith(b"\n"):
        # A partial last line means a write was interrupted. Keep it so verify() reports it.
        return data.split(b"\n")
    return data[:-1].split(b"\n")


def verify(path: Path) -> VerifyResult:
    problems: list[str] = []
    prev = GENESIS
    count = 0
    for index, line in enumerate(_raw_lines(Path(path))):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            problems.append(f"line {index + 1}: not valid JSON")
            break
        if canonical(record) != line:
            problems.append(f"line {index + 1}: not in canonical form (edited by hand?)")
        if record.get("seq") != index:
            problems.append(f"line {index + 1}: seq is {record.get('seq')!r}, expected {index}")
        if record.get("prev") != prev:
            problems.append(f"line {index + 1}: chain broken (prev does not match the line before)")
        prev = line_hash(line)
        count += 1
    return VerifyResult(ok=not problems, count=count, head=prev, problems=problems)


class EventLog:
    def __init__(self, path: Path, clock: Callable[[], datetime] = utc_now) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        result = verify(self.path)
        if not result.ok:
            log(logger, logging.ERROR, "eventlog.invalid", path=str(self.path), problems=result.problems)
            raise IntegrityError("event log failed verification: " + "; ".join(result.problems))
        self._seq = result.count
        self._head = result.head

    @property
    def head(self) -> str:
        return self._head

    @property
    def count(self) -> int:
        return self._seq

    def append(self, type_: str, data: dict[str, Any]) -> dict[str, Any]:
        record = {
            "seq": self._seq,
            "prev": self._head,
            "ts": self._clock().isoformat(timespec="milliseconds"),
            "type": type_,
            "data": data,
        }
        line = canonical(record)
        with open(self.path, "ab") as fh:
            fh.write(line + b"\n")
            fh.flush()
            os.fsync(fh.fileno())
        self._seq += 1
        self._head = line_hash(line)
        log(logger, logging.INFO, "eventlog.appended", seq=record["seq"], type=type_, head=self._head)
        return record

    def lines(self) -> list[bytes]:
        return _raw_lines(self.path)

    def records(self) -> Iterator[dict[str, Any]]:
        for line in self.lines():
            yield json.loads(line)
