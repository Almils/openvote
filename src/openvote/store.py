"""Content-addressed blob store.

Every file is stored under its SHA-256 hash. A stored file is never
overwritten or modified, and its hash is checked on every read.
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path

from . import IntegrityError
from .logs import log

logger = logging.getLogger("openvote.store")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_sha256_hex(value: str) -> bool:
    return len(value) == 64 and all(c in "0123456789abcdef" for c in value)


class BlobStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, sha: str) -> Path:
        if not _is_sha256_hex(sha):
            raise ValueError(f"not a lowercase sha256 hex digest: {sha!r}")
        return self.root / sha[:2] / sha[2:4] / sha

    def has(self, sha: str) -> bool:
        return self.path_for(sha).exists()

    def put(self, data: bytes) -> str:
        sha = sha256_hex(data)
        path = self.path_for(sha)
        if path.exists():
            existing = sha256_hex(path.read_bytes())
            if existing != sha:
                log(logger, logging.ERROR, "blob.corrupt", sha256=sha, found=existing)
                raise IntegrityError(f"stored blob {sha} is corrupt (contents hash to {existing})")
            log(logger, logging.DEBUG, "blob.exists", sha256=sha)
            return sha

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{sha}.{os.getpid()}.tmp")
        with open(tmp, "xb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            # os.link fails if the target exists, so a stored blob is never replaced.
            os.link(tmp, path)
        except FileExistsError:
            pass
        finally:
            tmp.unlink(missing_ok=True)
        os.chmod(path, 0o444)
        log(logger, logging.INFO, "blob.stored", sha256=sha, size=len(data))
        return sha

    def get(self, sha: str) -> bytes:
        data = self.path_for(sha).read_bytes()
        found = sha256_hex(data)
        if found != sha:
            log(logger, logging.ERROR, "blob.corrupt", sha256=sha, found=found)
            raise IntegrityError(f"stored blob {sha} is corrupt (contents hash to {found})")
        return data

    def verify_all(self) -> list[str]:
        """Return a list of problems. An empty list means every blob is intact."""
        problems: list[str] = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            name = path.name
            if not _is_sha256_hex(name):
                problems.append(f"unexpected file in store: {path}")
                continue
            if path != self.path_for(name):
                problems.append(f"blob stored at wrong path: {path}")
            found = sha256_hex(path.read_bytes())
            if found != name:
                problems.append(f"blob {name} is corrupt (contents hash to {found})")
        return problems
