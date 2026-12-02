import json
from datetime import datetime, timezone

import pytest

from openvote import IntegrityError
from openvote.eventlog import GENESIS, EventLog, line_hash, verify


def fixed_clock():
    return datetime(2027, 1, 16, 12, 0, tzinfo=timezone.utc)


def make_log(path, n=3):
    events = EventLog(path, clock=fixed_clock)
    for i in range(n):
        events.append("test.event", {"i": i})
    return events


def test_chain_links_each_line_to_the_previous(tmp_path):
    path = tmp_path / "events.jsonl"
    events = make_log(path)
    lines = events.lines()
    assert json.loads(lines[0])["prev"] == GENESIS
    assert json.loads(lines[1])["prev"] == line_hash(lines[0])
    assert json.loads(lines[2])["prev"] == line_hash(lines[1])
    assert events.head == line_hash(lines[2])

    result = verify(path)
    assert result.ok and result.count == 3 and result.head == events.head


def test_reopening_continues_the_chain(tmp_path):
    path = tmp_path / "events.jsonl"
    make_log(path, 2)
    events = EventLog(path, clock=fixed_clock)
    record = events.append("test.event", {"i": 2})
    assert record["seq"] == 2
    assert verify(path).ok


def test_edited_line_is_detected(tmp_path):
    path = tmp_path / "events.jsonl"
    make_log(path)
    lines = path.read_bytes().split(b"\n")
    lines[1] = lines[1].replace(b'"i":1', b'"i":9')
    path.write_bytes(b"\n".join(lines))

    result = verify(path)
    assert not result.ok
    assert any("chain broken" in p for p in result.problems)
    with pytest.raises(IntegrityError):
        EventLog(path)


def test_deleted_line_is_detected(tmp_path):
    path = tmp_path / "events.jsonl"
    make_log(path)
    lines = path.read_bytes().split(b"\n")
    del lines[1]
    path.write_bytes(b"\n".join(lines))
    assert not verify(path).ok


def test_non_canonical_rewrite_is_detected(tmp_path):
    path = tmp_path / "events.jsonl"
    make_log(path, 1)
    record = json.loads(path.read_bytes())
    path.write_bytes(json.dumps(record, indent=1).replace("\n", " ").encode() + b"\n")
    assert not verify(path).ok


def test_truncated_last_line_is_detected(tmp_path):
    path = tmp_path / "events.jsonl"
    make_log(path, 2)
    path.write_bytes(path.read_bytes()[:-10])
    assert not verify(path).ok
