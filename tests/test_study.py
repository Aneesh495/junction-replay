from junction.replay import analyze
from junction.study import Trial, SPLIT


def test_split():
    assert len(set(SPLIT)) == 240


def test_stop_examples():
    for kind, expected in [("halt", "halt"), ("miss", "missed_halt"), ("roll", "rolling_stop")]:
        config, videos, _ = Trial(kind, "axial", "clear", 0).render()
        result = analyze(config, videos)
        assert [e["status"] for e in result["events"] if e["kind"] == "stop_dwell"] == [expected]
