"""An operator-private store. Cases are immutable, including review revisions."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .codec import canonical, digest, read
from .config import validate
from .errors import require
from .evidence import seal, verify, LIMIT
from .media import MAX_BYTES
from .review import add_masks


def write_private(path, data):
    with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def sync(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not self.root.is_symlink() and self.root.stat().st_uid == os.getuid()
                and self.root.stat().st_mode & 0o077 == 0, "privacy", "Use a private 0700 directory")
        self.keypath = self.root / "signing.key"
        with self.lock():
            if not self.keypath.exists():
                with TemporaryDirectory(dir=self.root) as temp:
                    key = Ed25519PrivateKey.generate().private_bytes_raw()
                    write_private(Path(temp)/"key", key)
                    os.replace(Path(temp)/"key", self.keypath)
                    sync(self.root)
            self.key = Ed25519PrivateKey.from_private_bytes(read(self.keypath, 32))
        self.public = self.key.public_key().public_bytes_raw()

    @contextmanager
    def lock(self):
        with (self.root/".lock").open("ab") as mutex:
            fcntl.flock(mutex, fcntl.LOCK_EX)
            yield

    def path(self, case):
        require(isinstance(case, str) and re.fullmatch("[0-9a-f]{64}", case),
                "case", "Invalid case identifier")
        path = self.root/case
        require(path.is_dir() and not path.is_symlink(), "case", "Unknown case")
        return path

    def load(self, case):
        path = self.path(case)
        data = read(path/"review.jr", LIMIT+18_000_000)
        payload = verify(data, self.public)
        require(digest(canonical(payload)) == case, "case", "Case digest differs")
        return data, payload

    def videos(self, case, payload):
        return {name: read(self.path(case)/(name+".video"), MAX_BYTES)
                for name in payload["inputs"]["video"]}

    def ingest(self, config, videos, log=None, actions=None):
        validate(config, log)
        actions = [] if actions is None else actions
        require(isinstance(actions, list) and len(actions) <= 256, "review", "Expected up to 256 actions")
        data, payload = seal(config, videos, log, actions, self.key)
        verify(data, self.public)
        case = digest(canonical(payload))
        with self.lock():
            path = self.root/case
            if path.exists():
                existing, old = self.load(case)
                verify(existing, self.public, self.videos(case, old))
                return case
            total = sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
            size = len(data) + sum(map(len, videos.values()))
            require(total + size <= 1_000_000_000, "budget", "Private store would exceed 1 GB")
            with TemporaryDirectory(dir=self.root) as stage:
                tmp = Path(stage)
                for name, video in videos.items():
                    write_private(tmp/(name+".video"), video)
                write_private(tmp/"review.jr", data)
                sync(tmp)
                os.rename(tmp, path)
                sync(self.root)
        return case

    def revise(self, case, action):
        _, payload = self.load(case)
        report = payload["report"]
        videos = self.videos(case, payload)
        require({k: digest(v) for k, v in videos.items()} == payload["inputs"]["video"],
                "raw", "Source changed since ingestion")
        batch = action if isinstance(action, list) else [action]
        require(batch, "review", "Empty revision")
        add_masks(report["config"], batch)
        return self.ingest(report["config"], videos, report["log"], payload["review"]+batch)
