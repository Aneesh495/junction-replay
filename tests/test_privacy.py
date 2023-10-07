import cv2
import numpy as np
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from junction.scene import demo
from junction.evidence import seal, unpack, verify
from junction.errors import JunctionError


def test_privacy_at_ingest_and_export():
    config,videos,log = demo()
    cam = config["cameras"][0]
    cam["masks"] = [[550,14,36,96]]
    cam["frame_masks"] = {"16":[[322,164,24,14]]}
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes_raw()
    data, payload = seal(config,videos,log,[],key)
    verify(data,public,videos)
    assert all(f["color"]=="unknown" for f in payload["report"]["views"]["west"]["frames"])
    _, images = unpack(data,public)
    for ref, png in images.items():
        if ref.startswith("west:"):
            image = cv2.imdecode(np.frombuffer(png,np.uint8), cv2.IMREAD_COLOR)
            assert not image[14:110,550:586].any()
            if ref=="west:16":
                assert not image[164:178,322:346].any()


def test_missing_frame_mask_rejected():
    config,videos,log = demo()
    config["cameras"][0]["frame_masks"] = {"400":[[0,0,12,12]]}
    with pytest.raises(JunctionError,match="mask"):
        seal(config,videos,log,[],Ed25519PrivateKey.generate())
