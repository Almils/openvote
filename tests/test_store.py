import os

import pytest

from openvote import IntegrityError
from openvote.store import BlobStore, sha256_hex


def test_put_returns_hash_and_get_round_trips(tmp_path):
    store = BlobStore(tmp_path)
    sha = store.put(b"sheet bytes")
    assert sha == sha256_hex(b"sheet bytes")
    assert store.get(sha) == b"sheet bytes"
    assert store.verify_all() == []


def test_put_same_bytes_twice_is_idempotent(tmp_path):
    store = BlobStore(tmp_path)
    assert store.put(b"a") == store.put(b"a")
    assert len([p for p in tmp_path.rglob("*") if p.is_file()]) == 1


def test_stored_file_is_read_only(tmp_path):
    store = BlobStore(tmp_path)
    sha = store.put(b"a")
    assert not os.access(store.path_for(sha), os.W_OK) or os.geteuid() == 0


def test_tampered_blob_is_detected(tmp_path):
    store = BlobStore(tmp_path)
    sha = store.put(b"original")
    path = store.path_for(sha)
    os.chmod(path, 0o644)
    path.write_bytes(b"tampered")

    with pytest.raises(IntegrityError):
        store.get(sha)
    with pytest.raises(IntegrityError):
        store.put(b"original")
    assert any("corrupt" in p for p in store.verify_all())


def test_rejects_bad_hash_names(tmp_path):
    with pytest.raises(ValueError):
        BlobStore(tmp_path).path_for("../../etc/passwd")
