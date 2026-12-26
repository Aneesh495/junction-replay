"""Signal evidence on a shared clock. Each state has a guaranteed time window."""
from dataclasses import dataclass

import numpy as np

from .errors import require
from .interval import Span

COLORS = ("red", "amber", "green")


@dataclass(frozen=True)
class Phase:
    color: str
    window: Span
    refs: tuple[str, ...]


def lamp(image, crop):
    """Read three vertically stacked lamps in the original image, BGR order."""
    x, y, width, height = crop
    patches = np.array_split(image[y:y+height, x:x+width], 3)
    strengths = []
    for patch, rgb in zip(patches, ((0, 0, 1), (0, 1, 1), (0, 1, 0))):
        b, g, r = np.moveaxis(patch.astype(int), 2, 0)
        brightness = np.minimum(g, r) if rgb[1] and rgb[2] else (r if rgb[2] else g)
        other = b if rgb[1] and rgb[2] else np.maximum(b, g if rgb[2] else r)
        strengths.append(float(np.mean((brightness > 145) & (brightness - other > 65))))
    if max(strengths) < .09 or sum(v > .04 for v in strengths) != 1:
        return "unknown"
    return COLORS[int(np.argmax(strengths))]


def visible_runs(frames, max_gap):
    """A hidden sample, color change or timing gap breaks the run."""
    run = []
    for frame in [*frames, None]:
        if run and (frame is None or frame["color"] != run[-1]["color"]
                    or frame["time"][1] - run[-1]["time"][0] > max_gap):
            first, last = run[0]["time"][1], run[-1]["time"][0]
            if first <= last:
                yield Phase(run[0]["color"], Span(first, last), tuple(f["id"] for f in run))
            run = []
        if frame is not None and frame["color"] != "unknown":
            run.append(frame)


def log_runs(log):
    if log is None or not log["synchronized"]:
        return []
    radius = log["error_s"]
    runs = []
    for i, row in enumerate(log["phases"]):
        start, end = row["start"] + radius, row["end"] - radius
        if start <= end:
            runs.append(Phase(row["color"], Span(start, end), (f"log:{i}",)))
    return runs


def resolve(entry, cameras, log, max_gap):
    """Use full containment. Partial log coverage forbids fallback to a camera."""
    observed = [run for frames in cameras for run in visible_runs(frames, max_gap)
                if run.window.overlaps(entry)]
    logs = [run for run in log_runs(log) if run.window.contains(entry)]
    refs = [ref for run in observed + logs for ref in run.refs]
    if logs:
        color = logs[0].color
        return color, "log", any(run.color != color for run in observed), refs
    if log and log["synchronized"]:
        return "unknown", "log gap", False, refs
    colors = {run.color for run in observed}
    if len(colors) == 1 and any(run.window.contains(entry) for run in observed):
        return colors.pop(), "camera", False, refs
    return "unknown", "visibility", len(colors) > 1, refs
