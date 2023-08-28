"""Keep counterfactuals separate from measurements."""
from .interval import Span
from .rules import event


def opportunities(events, log):
    if log and log["synchronized"]:
        for crossing in events:
            if crossing["kind"] != "entry" or crossing["color"] != "red":
                continue
            for ref in crossing["refs"]:
                if not ref.startswith("log:"):
                    continue
                row = log["phases"][int(ref.split(":")[1])]
                start = Span.around(row["start"], log["error_s"])
                entry = Span(*crossing["time"])
                yield event("reaction_window", start.hull(entry), crossing["refs"],
                            track=crossing["track"], seconds=(entry-start).pair(),
                            basis="Phase onset to entry. Visibility to the driver is unknown.")


def hypotheses(events):
    collisions = [e for e in events if e["kind"] == "possible_contact"]
    stories = []
    if collisions:
        a, b = collisions[0]["tracks"]
        for first, second in ((a, b), (b, a)):
            stories.append(dict(assumption=f"{first} arrived first",
                                alternative=f"{second} may have entered later",
                                refs=collisions[0]["refs"]))
    for e in events:
        if e["kind"] == "entry" and e["color"] == "unknown":
            for color in ("green", "red"):
                stories.append(dict(assumption=f"{color} during the blind interval",
                                    alternative=f"{e['track']} crossing under {color}",
                                    refs=e["refs"]))
    return dict(hypotheses=stories, unobserved=["Driver sightlines", "Emergency directions",
                "Glare outside the camera", "Blocked geometry", "Driver actions outside view"])
