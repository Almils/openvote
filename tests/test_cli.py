import json
import os

from openvote.cli import main
from openvote.eventlog import EventLog
from openvote.merkle import merkle_root
from openvote.store import BlobStore


def seed(data):
    store = BlobStore(data / "blobs")
    events = EventLog(data / "events.jsonl")
    sha = store.put(b"sheet")
    events.append("sheet.first_seen", {"election_id": "e", "pu_code": "p", "sha256": sha})
    events.append("run.completed", {"counts": {"first_seen": 1}})
    return store, events, sha


def test_verify_passes_on_clean_data(tmp_path, capsys):
    seed(tmp_path)
    assert main(["verify", "--data", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_verify_fails_when_a_blob_is_tampered(tmp_path, capsys):
    store, _, sha = seed(tmp_path)
    path = store.path_for(sha)
    os.chmod(path, 0o644)
    path.write_bytes(b"changed")
    assert main(["verify", "--data", str(tmp_path)]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


def test_verify_fails_when_a_blob_is_deleted(tmp_path, capsys):
    store, _, sha = seed(tmp_path)
    store.path_for(sha).unlink()
    assert main(["verify", "--data", str(tmp_path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert any("missing blob" in p for p in out["problems"])


def test_root_matches_library_and_respects_upto(tmp_path, capsys):
    _, events, _ = seed(tmp_path)
    assert main(["root", "--data", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["merkle_root"] == merkle_root(events.lines()).hex()
    assert out["events"] == 2

    assert main(["root", "--data", str(tmp_path), "--upto", "0"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["merkle_root"] == merkle_root(events.lines()[:1]).hex()
