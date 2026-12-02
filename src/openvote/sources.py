"""Where result sheets come from, and a polite HTTP fetcher.

The archiver reads a CSV of URLs instead of hard-coding how IReV works.
IReV-specific code must only be written after docs/IREV_NOTES.md records
what was actually observed.
"""

from __future__ import annotations

import csv
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import httpx

from . import __version__
from .logs import log

logger = logging.getLogger("openvote.sources")

USER_AGENT = f"OpenVote/{__version__} (+https://github.com/Almils/openvote)"
ACCEPTED_CONTENT_TYPES = ("image/", "application/pdf")
RETRY_STATUSES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class SourceItem:
    election_id: str
    pu_code: str
    url: str
    inec_uploaded_at: str | None = None


def read_sources_csv(path: Path) -> list[SourceItem]:
    items: list[SourceItem] = []
    seen: set[tuple[str, str]] = set()
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = {"election_id", "pu_code", "url"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"sources CSV is missing columns: {sorted(missing)}")
        for line_no, row in enumerate(reader, start=2):
            election_id = (row.get("election_id") or "").strip()
            pu_code = (row.get("pu_code") or "").strip()
            url = (row.get("url") or "").strip()
            uploaded = (row.get("inec_uploaded_at") or "").strip() or None
            if not election_id or not pu_code or not url:
                raise ValueError(f"line {line_no}: election_id, pu_code and url are required")
            if urlparse(url).scheme != "https":
                raise ValueError(f"line {line_no}: only https URLs are accepted")
            key = (election_id, pu_code)
            if key in seen:
                raise ValueError(f"line {line_no}: duplicate entry for {election_id} {pu_code}")
            seen.add(key)
            items.append(SourceItem(election_id, pu_code, url, uploaded))
    return items


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int | None
    content: bytes
    content_type: str
    error: str | None = None

    @property
    def usable(self) -> bool:
        return (
            self.error is None
            and self.status == 200
            and len(self.content) > 0
            and self.content_type.startswith(ACCEPTED_CONTENT_TYPES)
        )

    @property
    def reason(self) -> str:
        if self.error:
            return self.error
        if self.status != 200:
            return f"http_{self.status}"
        if not self.content:
            return "empty_response"
        if not self.content_type.startswith(ACCEPTED_CONTENT_TYPES):
            return f"unexpected_content_type:{self.content_type or 'none'}"
        return "ok"


class Fetcher:
    """Fetches one URL at a time, with a minimum gap between requests and bounded retries."""

    def __init__(
        self,
        client: httpx.Client,
        min_interval: float = 2.0,
        max_retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.client = client
        self.min_interval = min_interval
        self.max_retries = max_retries
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_request: float | None = None

    @staticmethod
    def make_client(timeout: float = 30.0, transport: httpx.BaseTransport | None = None) -> httpx.Client:
        return httpx.Client(
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            transport=transport,
        )

    def _wait_turn(self) -> None:
        if self._last_request is not None:
            gap = self._monotonic() - self._last_request
            if gap < self.min_interval:
                self._sleep(self.min_interval - gap)
        self._last_request = self._monotonic()

    def fetch(self, url: str) -> FetchResult:
        attempt = 0
        while True:
            self._wait_turn()
            started = self._monotonic()
            try:
                response = self.client.get(url)
            except httpx.HTTPError as exc:
                log(logger, logging.WARNING, "fetch.error", url=url, attempt=attempt, error=type(exc).__name__)
                result = FetchResult(url, None, b"", "", error=f"transport_error:{type(exc).__name__}")
                retry_after = None
            else:
                content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
                log(
                    logger,
                    logging.INFO,
                    "fetch.response",
                    url=url,
                    attempt=attempt,
                    status=response.status_code,
                    content_type=content_type,
                    size=len(response.content),
                    elapsed_ms=round((self._monotonic() - started) * 1000),
                )
                result = FetchResult(url, response.status_code, response.content, content_type)
                if response.status_code not in RETRY_STATUSES:
                    return result
                retry_after = response.headers.get("retry-after")

            if attempt >= self.max_retries:
                return result
            delay = self.min_interval * (2**attempt)
            if retry_after and retry_after.isdigit():
                delay = max(delay, float(retry_after))
            log(logger, logging.INFO, "fetch.retry", url=url, attempt=attempt, delay_s=delay)
            self._sleep(delay)
            attempt += 1
