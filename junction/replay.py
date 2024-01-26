from .config import validate
from .detect import inspect
from .errors import require
from .geometry import Ground
from .media import decode
from .rules import RULE, entries, event
from .tracking import associate, measurements
from .occupancy import lane_events, contact_events
from .context import hypotheses, opportunities
from .stops import stop_check
from .interval import Span
from .alignment import align, transitions
from .review import apply
from .privacy import prepare, policy, WEIGHTS


def analyze(config, videos, log=None, keep=None, actions=()):
    require(validate(config, log) == videos.keys(), "camera", "Video names must match calibration")
    views = {}
    for camera in config["cameras"]:
        name = camera["name"]
        ground = Ground(camera)
        frames = []
        packets = decode(videos[name], camera["size"])
        for i, (packet, privacy) in enumerate(prepare(camera, packets)):
            frame, image = inspect(camera, ground, i, *packet, privacy=privacy)
            if keep:
                keep(frame, packet[-1])
            frames.append(frame)
        require(all(int(k) < len(frames) for k in camera.get("frame_masks", {})),
                "privacy", "Frame mask refers to missing frame")
        views[name] = dict(rms_px=ground.rms, frames=frames)
        if policy(camera) != "manual":
            views[name]["models"] = WEIGHTS
    apply(config, views, list(actions))
    return evaluate(config, views, log)


def quality(views, config, log):
    flags = []
    if any(policy(cam) == "auto" for cam in config["cameras"]):
        flags.append("privacy_review_required")
    if any(cam.get("mode") == "traffic" for cam in config["cameras"]):
        flags.append("image_boxes_need_ground_review")
    if log and not log["synchronized"]:
        flags.append("untrusted_log_clock")
    if any(cam["clock_error_s"] * 2 >= RULE["max_gap_s"] for cam in config["cameras"]):
        flags.append("camera_clock_uncertain")
    if any(frame["color"] == "unknown" for view in views.values() for frame in view["frames"]):
        flags.append("signal_gap")
    if any(not frame["objects"] for view in views.values() for frame in view["frames"]):
        flags.append("missing_objects")
    if any(not o["reliable"] for view in views.values() for frame in view["frames"]
           for o in frame["objects"]):
        flags.append("uncertain_footprint")
    return dict(mode="limited" if flags else "observed", flags=flags)


def evaluate(config, views, log):
    cameras = [view["frames"] for view in views.values()]
    events = []
    for camera in config["cameras"]:
        name = camera["name"]
        view = views[name]
        tracks, flags = associate(name, view["frames"])
        events.extend(flags)
        for frame in view["frames"]:
            events.append(event("signal", Span(*frame["time"]), [frame["id"]], color=frame["color"]))
        events.extend(transitions(view["frames"], RULE["max_gap_s"]))
        events.extend(contact_events(view["frames"]))
        for samples in tracks.values():
            events.extend(measurements(samples, RULE))
            events.extend(lane_events(samples, RULE))
            for crossing in entries(samples, cameras, log, RULE):
                if camera.get("control_type") == "stop":
                    crossing.update(color="unknown", source="stop", red_entry="inapplicable")
                    events.extend(stop_check(samples, crossing, RULE))
                events.append(crossing)
    events.extend(list(opportunities(events, log)))
    return dict(version=1, rule=RULE, config=config, log=log, views=views,
                status=quality(views, config, log),
                pairs=align(views, RULE["max_gap_s"]), context=hypotheses(events), events=sorted(events, key=lambda item: item["time"][0]))
