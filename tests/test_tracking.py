from junction.tracking import associate, motion


def frame(i, *positions):
    return dict(index=i, time=[i*.1, i*.1+.002], id=f"cam:{i}",
                objects=[dict(paint="cyan", front=[x-.01, x+.01], left=[0, .01])
                         for x in positions])


def test_ambiguous_candidates_split():
    tracks, events = associate("cam", [frame(0, -1, 1), frame(1, 0)])
    assert len(tracks) == 3 and events[0]["kind"] == "identity_swap"
    assert not tracks["cam/cyan.3"][0]["reliable"]


def test_gap_and_motion():
    tracks, events = associate("cam", [frame(0, 0), frame(1, .5), frame(2), frame(3, 1.5)])
    a, b, c = tracks["cam/cyan.1"]
    assert events[0]["kind"] == "occlusion"
    assert motion(a, b, .24)[0].lo < 5 < motion(a, b, .24)[0].hi
    assert motion(b, c, .24) is None
