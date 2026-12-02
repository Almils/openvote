from datetime import datetime, timezone

import httpx
import pytest

from openvote.archiver import Archiver
from openvote.eventlog import EventLog, verify
from openvote.sources import Fetcher, SourceItem, read_sources_csv
from openvote.store import BlobStore, sha256_hex


def clock():
    return datetime(2027, 1, 16, 18, 0, tzinfo=timezone.utc)


class FakeServer:
    """Serves whatever is in self.files; anything else is 404."""

    def __init__(self):
        self.files = {}
        self.requests = []

    def handler(self, request):
        self.requests.append(request)
        url = str(request.url)
        if url in self.files:
            status, ctype, body = self.files[url]
            return httpx.Response(status, headers={"content-type": ctype}, content=body)
        return httpx.Response(404)


def setup(tmp_path, server):
    client = httpx.Client(transport=httpx.MockTransport(server.handler))
    fetcher = Fetcher(client, min_interval=0, max_retries=1, sleep=lambda s: None)
    store = BlobStore(tmp_path / "blobs")
    events = EventLog(tmp_path / "events.jsonl", clock=clock)
    return Archiver(store, events, fetcher, clock=clock), store, events


URL = "https://example.test/pu/001.jpg"
ITEM = SourceItem("pres-2027", "01-01-01-001", URL)


def event_types(events):
    return [r["type"] for r in events.records()]


def test_first_seen_then_unchanged_then_changed(tmp_path):
    server = FakeServer()
    archiver, store, events = setup(tmp_path, server)

    server.files[URL] = (200, "image/jpeg", b"v1")
    assert archiver.run([ITEM]) == {"first_seen": 1}
    assert archiver.run([ITEM]) == {"unchanged": 1}

    server.files[URL] = (200, "image/jpeg", b"v2")
    assert archiver.run([ITEM]) == {"changed": 1}

    types = event_types(events)
    assert types == ["sheet.first_seen", "run.completed", "run.completed", "sheet.changed", "run.completed"]
    changed = [r for r in events.records() if r["type"] == "sheet.changed"][0]["data"]
    assert changed["previous_sha256"] == sha256_hex(b"v1")
    assert changed["sha256"] == sha256_hex(b"v2")
    # Both versions are kept.
    assert store.get(sha256_hex(b"v1")) == b"v1"
    assert store.get(sha256_hex(b"v2")) == b"v2"
    assert verify(events.path).ok


def test_missing_and_reappeared(tmp_path):
    server = FakeServer()
    archiver, _, events = setup(tmp_path, server)
    server.files[URL] = (200, "image/jpeg", b"v1")
    archiver.run([ITEM])

    del server.files[URL]
    assert archiver.run([ITEM]) == {"missing": 1}
    assert archiver.run([ITEM]) == {"failed": 1}  # missing is recorded once

    server.files[URL] = (200, "image/jpeg", b"v1")
    assert archiver.run([ITEM]) == {"reappeared": 1}
    assert [t for t in event_types(events) if t.startswith("sheet.")] == [
        "sheet.first_seen",
        "sheet.missing",
        "sheet.reappeared",
    ]


def test_state_survives_restart(tmp_path):
    server = FakeServer()
    archiver, _, _ = setup(tmp_path, server)
    server.files[URL] = (200, "image/jpeg", b"v1")
    archiver.run([ITEM])

    archiver2, _, _ = setup(tmp_path, server)
    assert archiver2.run([ITEM]) == {"unchanged": 1}


@pytest.mark.parametrize(
    "response",
    [(200, "text/html", b"<html>error</html>"), (200, "image/jpeg", b""), (403, "image/jpeg", b"x")],
)
def test_unusable_responses_are_never_stored(tmp_path, response):
    server = FakeServer()
    archiver, store, events = setup(tmp_path, server)
    server.files[URL] = response
    assert archiver.run([ITEM]) == {"failed": 1}
    assert store.verify_all() == []
    assert not any(p.is_file() for p in store.root.rglob("*"))
    assert event_types(events) == ["run.completed"]


def test_retries_on_server_error_then_succeeds(tmp_path):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, headers={"content-type": "image/png"}, content=b"ok")

    sleeps = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = Fetcher(client, min_interval=1.0, max_retries=2, sleep=sleeps.append)
    result = fetcher.fetch(URL)
    assert result.usable and calls["n"] == 2
    assert 1.0 in sleeps


def test_fetcher_sends_identifying_user_agent():
    seen = {}

    def handler(request):
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, headers={"content-type": "image/png"}, content=b"x")

    client = Fetcher.make_client(transport=httpx.MockTransport(handler))
    Fetcher(client, min_interval=0).fetch(URL)
    assert seen["ua"].startswith("OpenVote/")


def test_sources_csv_validation(tmp_path):
    good = tmp_path / "good.csv"
    good.write_text("election_id,pu_code,url\npres-2027,01-01-01-001,https://example.test/a.jpg\n")
    assert read_sources_csv(good) == [SourceItem("pres-2027", "01-01-01-001", "https://example.test/a.jpg")]

    dup = tmp_path / "dup.csv"
    dup.write_text(
        "election_id,pu_code,url\npres-2027,001,https://example.test/a.jpg\npres-2027,001,https://example.test/b.jpg\n"
    )
    with pytest.raises(ValueError, match="duplicate"):
        read_sources_csv(dup)

    insecure = tmp_path / "http.csv"
    insecure.write_text("election_id,pu_code,url\npres-2027,001,http://example.test/a.jpg\n")
    with pytest.raises(ValueError, match="https"):
        read_sources_csv(insecure)
