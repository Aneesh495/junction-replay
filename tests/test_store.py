import pytest

from junction.errors import JunctionError
from junction.scene import demo
from junction.store import Store


def test_restart_deduplicate_and_correct(tmp_path):
    config, videos, log = demo()
    store = Store(tmp_path/"case")
    first = store.ingest(config, videos)
    store = Store(tmp_path/"case")
    assert first == store.ingest(config, videos)
    action = dict(kind="signal", frame="west:16", color="amber", reason="Reflective glare")
    second = store.revise(first, action)
    assert second != first
    assert store.load(second)[1]["review"] == [action]
    assert store.load(first)[1]["review"] == []


def test_failed_ingestion_leaves_no_case(tmp_path):
    config, videos, log = demo()
    store = Store(tmp_path/"case")
    with pytest.raises(JunctionError):
        store.ingest(config, dict(videos, east=b"broken"), log)
    assert not list(store.root.glob("*/review.jr"))
