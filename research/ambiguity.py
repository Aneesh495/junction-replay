"""Two inert trajectories produce identical samples when a screen hides the approach."""
from .metrics import predictions
from junction.codec import digest
from junction.media import encode
from junction.replay import analyze
from junction.scene import View, ticks


def story(order, offset, include_second):
    videos, cameras = {}, []
    for view in [View(scale=1), View("east", scale=1, angle=.21, offset=offset)][:1+include_second]:
        cameras.append(view.camera)
        def frames():
            for ms in ticks(2000):
                t = ms/1000+view.camera["offset_s"]
                # The fixed opaque screen hides both cars between 0.67 and 1.33.
                hidden = .67 <= t <= 1.33
                shift = order * max(0, .33-abs(t-1))*2
                # Both cars reach the same lane during the hidden interval.
                lateral = min(1.3, 5*abs(t-1))
                cars = [("cyan", 4*(t-1)+shift, -lateral), ("orange", 4*(t-1)-shift, lateral)]
                if hidden:
                    cars = []
                image = view.draw(cars, "red", blind=hidden)
                if hidden:
                    view.box(image, -8, -4, 13, 8, (105, 107, 110))
                yield ms, image
        videos[view.camera["name"]] = encode(frames())
    config = dict(version=1,cameras=cameras)
    report = analyze(config, videos)
    entries = [e for e in report["events"] if e["kind"]=="entry"]
    return dict(order="cyan first" if order>0 else "orange first",
                views=len(cameras), offset_s=offset, video={k:digest(v) for k,v in videos.items()},
                verdicts=[e["red_entry"] for e in entries], events=predictions(report["events"]),
                pairs=len(report["pairs"]))


def check_ambiguity():
    results = []
    for second in (False, True):
        for delta in (-.09, .09):
            a,b = [story(order,delta,second) for order in (-1,1)]
            if a["video"] != b["video"] or a["verdicts"] != b["verdicts"]:
                raise ValueError("Swapped order changed visible evidence")
            if not a["verdicts"] or set(a["verdicts"]) != {"unresolved"}:
                raise ValueError("Hidden contact must remain unresolved")
            results.extend([a,b])
    return results
