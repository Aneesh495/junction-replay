import cv2
import numpy as np
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from junction.codec import digest
from junction.evidence import pack, seal, unpack, verify
from junction.errors import JunctionError
from junction.media import encode
from junction.scene import View


def fixture(monkeypatch, privacy="auto", mode="manual"):
    camera = View(scale=1).camera
    camera.update(privacy=privacy, mode=mode, masks=[[0, 0, 8, 8]])
    images = [(ms, np.full((192, 320, 3), 150, np.uint8)) for ms in (0, 110, 420)]
    video = {"west": encode(images)}
    candidates = iter([[dict(kind="face", score=.92, rect=[30, 30, 20, 30]),
                        dict(kind="plate", score=.8, rect=[140, 120, 36, 12])], [], []])
    if mode == "traffic":
        candidates = iter([[dict(kind="truck", score=.85, rect=[80, 60, 48, 42]),
                            dict(kind="bus", score=.78, rect=[90, 60, 48, 42])]]*3)
    monkeypatch.setattr("junction.privacy.scan", lambda image: next(candidates))
    key = Ed25519PrivateKey.generate()
    data, _ = seal(dict(version=1, cameras=[camera]), video, None, [], key)
    public = key.public_key().public_bytes_raw()
    return key, public, data


def test_default_import_preserves_explicit_profile():
    from junction.config import for_import
    cam = View(scale=1).camera
    config = dict(version=1, cameras=[cam])
    output = for_import(config)["cameras"][0]
    assert output["privacy"] == "auto" and output["mode"] == "traffic"
    assert "privacy" not in cam
    cam.update(mode="paint", privacy="manual")
    assert for_import(config) == config
    with pytest.raises(JunctionError, match="requires automatic"):
        for_import(config, detector="traffic")


def test_proposals_do_not_assert_motions(monkeypatch):
    _, public, data = fixture(monkeypatch, mode="traffic")
    report = verify(data, public)["report"]
    objects = report["views"]["west"]["frames"][0]["objects"]
    assert [o["vehicle_class"] for o in objects] == ["truck", "bus"]
    assert not any(o["reliable"] for o in objects)
    assert not any(e["kind"] in ("speed", "lane", "possible_contact") for e in report["events"])


def test_neighbor_mask_and_gap(monkeypatch):
    _, public, data = fixture(monkeypatch)
    payload = verify(data, public)
    frames = payload["report"]["views"]["west"]["frames"]
    assert [len(f["privacy"]["masks"]) for f in frames] == [2, 2, 0]
    assert "privacy_review_required" in payload["report"]["status"]["flags"]


def test_opaque(monkeypatch):
    _, public, data = fixture(monkeypatch, "opaque")
    verify(data, public)
    _, images = unpack(data, public)
    for buf in images.values():
        assert not cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR).any()


@pytest.mark.parametrize("edit", ["inventory", "pixel", "weights"])
def test_resigned_automatic_edits(monkeypatch, edit):
    key, public, data = fixture(monkeypatch)
    payload, images = unpack(data, public)
    view = payload["report"]["views"]["west"]
    if edit == "inventory":
        view["frames"][0]["privacy"]["masks"].pop()
    elif edit == "pixel":
        image = cv2.imdecode(np.frombuffer(images["west:0"], np.uint8), cv2.IMREAD_COLOR)
        image[42, 38] = 255
        images["west:0"] = cv2.imencode(".png", image)[1].tobytes()
        payload["images"]["west:0"] = digest(images["west:0"])
    else:
        view["models"]["face"] = "wrong"
    with pytest.raises(JunctionError):
        verify(pack(payload, images, key), public)
