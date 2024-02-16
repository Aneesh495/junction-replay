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


def test_batch_review_is_atomic(tmp_path):
    config, videos, _ = demo()
    config["cameras"][0]["mode"] = "manual"
    store = Store(tmp_path/"case")
    original = store.ingest(config, videos)
    actions = [dict(kind="add", frame=f"west:{i}", reason="Measured", label="a",
                    polygon=[[x,153],[x+96,153],[x+96,189],[x,189]])
               for i, x in [(15,231),(16,245),(17,260)]]
    with pytest.raises(JunctionError, match="Unknown frame"):
        store.revise(original, actions+[dict(kind="challenge", frame="west:500", reason="Outside clip")])
    assert len(list(store.root.glob("*/review.jr"))) == 1
    revised = store.revise(original, actions)
    payload = store.load(revised)[1]
    assert payload["review"] == actions
    assert any(e.get("track")=="west/a.1" and e["kind"]=="entry" for e in payload["report"]["events"])


def test_mask_revision_recomputes_signal_and_binds_review(tmp_path):
    config, videos, _ = demo()
    store = Store(tmp_path/"case")
    first = store.ingest(config, videos)
    correction = dict(kind="mask", frame="west:0", rect=[550,14,36,96], reason="Private region")
    revised = store.revise(first, correction)
    payload = store.load(revised)[1]
    assert payload["review"] == [correction]
    assert payload["report"]["views"]["west"]["frames"][0]["color"] == "unknown"
    assert store.load(first)[1]["report"]["views"]["west"]["frames"][0]["color"] == "green"


def test_failed_ingestion_leaves_no_case(tmp_path):
    config, videos, log = demo()
    store = Store(tmp_path/"case")
    with pytest.raises(JunctionError):
        store.ingest(config, dict(videos, east=b"broken"), log)
    assert not list(store.root.glob("*/review.jr"))
