from io import BytesIO

import av
import numpy as np
import pytest

from junction.media import decode
from junction.redacted import export
from junction.scene import demo
from junction.store import Store


def test_masked_video_round_trip(tmp_path):
    config, videos, _ = demo()
    config["cameras"][0]["frame_masks"] = {"16": [[300, 150, 50, 50]]}
    store = Store(tmp_path/"private")
    case = store.ingest(config, videos)
    path = tmp_path/"share.mkv"
    info = export(store, case, "west", path)
    assert info["frames"] == 31
    data = path.read_bytes()
    with av.open(BytesIO(data)) as container:
        assert len(container.streams) == len(container.streams.video) == 1
    frames = list(decode(data, [640, 384]))
    assert not frames[16][-1][150:200, 300:350].any()
    assert np.any(frames[15][-1][150:200, 300:350])
    assert len(set(np.round(np.diff([p[2] for p in frames]), 3))) == 4
    with pytest.raises(FileExistsError):
        export(store, case, "west", path)
    assert path.read_bytes() == data
