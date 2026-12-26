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
    entries = [[e for e in r["events"] if e["kind"] == "entry"] for r in (a, b)]
    assert len(entries[0]) == len(entries[1]) == 2
    for first, second in zip(*entries):
        assert first["time"][0] <= 1.6 <= first["time"][1]
        assert first["red_entry"] == "unresolved"
        assert second["red_entry"] == "supported"


def test_incompatible_controls(recording):
    config, videos, log = recording
    stop = dict(config["cameras"][0], control_type="stop", signal=None)
    with pytest.raises(JunctionError, match="same approach"):
        analyze(dict(version=1, cameras=[stop, config["cameras"][1]]), videos)
    with pytest.raises(JunctionError, match="phase log"):
        analyze(dict(version=1, cameras=[stop]), {"west": videos["west"]}, log)


def test_unreadable(recording):
    config, videos, log = recording
    with pytest.raises(JunctionError, match="Unreadable"):
        analyze(config, dict(videos, west=b"broken"), log)
