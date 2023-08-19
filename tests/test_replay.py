import pytest

from junction.errors import JunctionError
from junction.replay import analyze
from junction.scene import demo


@pytest.fixture(scope="module")
def recording():
    return demo()


def test_paired_demo(recording):
    config, videos, log = recording
    a = analyze(config, videos)
    b = analyze(config, videos, log)
    assert a["views"] == b["views"]
    assert len(a["events"]) == 2
    for first, second in zip(a["events"], b["events"]):
        assert first["time"][0] <= 1.6 <= first["time"][1]
        assert first["red_entry"] == "unresolved"
        assert second["red_entry"] == "supported"


def test_unreadable(recording):
    config, videos, log = recording
    with pytest.raises(JunctionError, match="Unreadable"):
        analyze(config, dict(videos, west=b"broken"), log)
