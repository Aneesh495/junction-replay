import cv2
import numpy as np
import pytest

from junction.errors import JunctionError
from junction.vision import anchors, rectangle, scan
from junction.weights import validate_model


def test_model_pin(tmp_path):
    path = tmp_path / "model"
    path.write_bytes(b"wrong")
    with pytest.raises(JunctionError, match="Invalid face model"):
        validate_model("face", path)


def test_bounds_and_scale():
    assert anchors().shape == (8400, 3)
    assert rectangle([-1, 2.3, 5.1, 70], (64, 64)) == [0, 2, 6, 62]
    assert rectangle([70, 10, 80, 20], (64, 64)) is None
    assert scan(np.zeros((96, 128, 3), np.uint8)) == []
