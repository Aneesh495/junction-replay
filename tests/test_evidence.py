import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from junction.evidence import pack, seal, unpack, verify
from junction.errors import JunctionError
from junction.scene import demo
from junction.study import KINDS, Trial


@pytest.mark.parametrize("kind", KINDS)
def test_clear_approach_replay(kind):
    config, videos, _ = Trial(kind, "oblique", "clear", 10).render()
    key = Ed25519PrivateKey.generate()
    data, _ = seal(config, videos, None, [], key)
    report = verify(data, key.public_key().public_bytes_raw(), videos)["report"]
    entry = next(e for e in report["events"] if e["kind"] == "entry")
    if kind == "red":
        assert entry["red_entry"] == "supported"
        assert len(entry["bracket"]) < len(entry["refs"])


@pytest.fixture(scope="module")
def dossier():
    key = Ed25519PrivateKey.generate()
    config, videos, log = demo()
    data, payload = seal(config, videos, log, [], key)
    public = key.public_key().public_bytes_raw()
    return key, public, data, videos


def test_replay(dossier):
    _, public, data, videos = dossier
    assert verify(data, public, videos)["schema"] == "junction.dossier.v1"
    with pytest.raises(JunctionError, match="digest"):
        verify(data, public, dict(videos, west=b"changed"))


@pytest.mark.parametrize("change", ["timestamp", "hidden", "threshold", "merge", "verdict", "speed", "offset", "bracket"])
def test_semantic_changes(dossier, change):
    key, public, data, _ = dossier
    payload, images = unpack(data, public)
    report = payload["report"]
    frames = report["views"]["west"]["frames"]
    if change == "timestamp":
        frames[2]["time"][0] += .15
    elif change == "hidden":
        next(f for f in frames if f["color"] == "unknown")["color"] = "red"
    elif change == "threshold":
        report["rule"]["dwell_s"] = 0
    elif change == "merge":
        next(f for f in frames if f["objects"])["objects"][0]["track"] = "east/cyan.1"
    elif change == "speed":
        next(e for e in report["events"] if e["kind"] == "speed")["mps"][1] += .01
    elif change == "offset":
        report["pairs"][0]["offset_s"][0] -= .001
    elif change == "bracket":
        next(e for e in report["events"] if e["kind"] == "entry")["time"][0] += .01
    else:
        next(e for e in report["events"] if e["kind"] == "entry")["red_entry"] = "cleared"
    with pytest.raises(JunctionError):
        verify(pack(payload, images, key), public)


def test_external_trust(dossier):
    key, public, data, _ = dossier
    wrong = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    with pytest.raises(JunctionError, match="signature"):
        verify(data, wrong)
