from junction.rules import RULE, entries


def scenario(colors, log=None):
    frames = [dict(id=f"cam:{i}", time=[i/10-.001, i/10+.001], color=c)
              for i, c in enumerate(colors)]
    samples = [dict(f, track="car", index=i, front=[i-2.6, i-2.4], reliable=True)
               for i, f in enumerate(frames)]
    return next(entries(samples, [frames], log, RULE))


def test_hidden_change_and_log():
    colors = ["green", "green", "unknown", "unknown", "red", "red"]
    assert scenario(colors)["red_entry"] == "unresolved"
    log = dict(synchronized=True, error_s=.01, phases=[dict(start=.15, end=.9, color="red")])
    assert scenario(colors, log)["red_entry"] == "supported"
    log["error_s"] = .1
    assert scenario(colors, log)["red_entry"] == "unresolved"


def test_conflict_is_retained():
    log = dict(synchronized=True, error_s=.01, phases=[dict(start=0, end=.9, color="red")])
    entry = scenario(["green"]*6, log)
    assert entry["conflict"] and entry["color"] == "red" and "log:0" in entry["refs"]
