from .config import validate
from .detect import inspect
from .errors import require
from .geometry import Ground
from .media import decode
from .rules import RULE, entries


def analyze(config, videos, log=None, keep=None):
    require(validate(config, log) == videos.keys(), "camera", "Video names must match calibration")
    views = {}
    for camera in config["cameras"]:
        name = camera["name"]
        ground = Ground(camera)
        frames = []
        for i, packet in enumerate(decode(videos[name], camera["size"])):
            frame, image = inspect(camera, ground, i, *packet)
            if keep:
                keep(frame, image)
            frames.append(frame)
        views[name] = dict(rms_px=ground.rms, frames=frames)
    return evaluate(config, views, log)


def evaluate(config, views, log):
    cameras = [view["frames"] for view in views.values()]
    events = []
    for name, view in views.items():
        tracks = {}
        for frame in view["frames"]:
            for obj in frame["objects"]:
                track = name + "/" + obj["paint"]
                obj["track"] = track
                sample = dict(obj, id=frame["id"], index=frame["index"], time=frame["time"])
                tracks.setdefault(track, []).append(sample)
        for samples in tracks.values():
            events.extend(entries(samples, cameras, log, RULE))
    return dict(version=1, rule=RULE, config=config, log=log, views=views,
                events=sorted(events, key=lambda item: item["time"][0]))
