"""Append-only review actions on redacted frames."""
import re

import cv2
import numpy as np

from .config import fields, vector, rect
from .detect import observe
from .errors import require
from .geometry import Ground


def add_masks(config, batch):
    """Add corrections to the input mask plan before detection or dewarping."""
    cameras = {c["name"]: c for c in config["cameras"]}
    for action in batch:
        if not isinstance(action, dict) or action.get("kind") != "mask":
            continue
        fields(action, ["frame", "kind", "reason", "rect"])
        ref = action["frame"]
        require(isinstance(ref, str) and ":" in ref, "review", "Expected camera:index")
        name, index = ref.split(":", 1)
        require(name in cameras, "review", "Unknown camera")
        camera = cameras[name]
        rect(action["rect"], camera["size"])
        masks = camera.setdefault("frame_masks", {}).setdefault(index, [])
        if action["rect"] not in masks:
            masks.append(action["rect"])


def apply(config, views, actions):
    require(isinstance(actions, list) and len(actions) <= 256, "review", "Too many corrections")
    cameras = {c["name"]: c for c in config["cameras"]}
    frames = {f["id"]: f for v in views.values() for f in v["frames"]}
    for action in actions:
        fields(action, ["frame", "reason", "kind"], ["polygon", "object", "label", "color", "rect"])
        ref, kind = action["frame"], action["kind"]
        require(isinstance(ref, str) and ref in frames, "review", "Unknown frame")
        reason = action["reason"]
        require(isinstance(reason, str) and 1 <= len(reason.strip()) <= 500,
                "review", "A short reason is required")
        frame = frames[ref]
        if kind == "mask":
            fields(action, ["frame", "reason", "kind", "rect"])
            name, index = ref.split(":")
            masks = cameras[name].get("frame_masks", {}).get(index, [])
            require(action["rect"] in masks, "privacy", "Unapplied correction")
            continue
        if kind == "challenge":
            fields(action, ["frame", "reason", "kind"])
            continue
        if kind == "signal":
            fields(action, ["frame", "reason", "kind", "color"])
            require(action["color"] in ("unknown", "red", "green", "amber"), "review", "Bad color")
            frame["color"] = action["color"]
            continue
        require(kind in ("add", "replace", "remove"), "review", "Unknown action")
        keys = ["frame", "reason", "kind"]
        if kind != "add":
            keys.append("object")
            index = action.get("object")
            require(type(index) is int and 0 <= index < len(frame["objects"]),
                    "review", "Unknown object")
            frame["objects"].pop(index)
        if kind == "remove":
            fields(action, keys)
            continue
        fields(action, keys + ["label", "polygon"])
        camera = cameras[ref.split(":")[0]]
        label, points = action["label"], action["polygon"]
        require(isinstance(label, str) and re.fullmatch("[A-Za-z0-9_]{1,20}", label),
                "review", "Invalid label")
        require(isinstance(points, list) and 4 <= len(points) <= 16, "review", "Expected polygon")
        for point in points:
            vector(point, 2, 0, 1920)
            require(all(v < limit for v, limit in zip(point, camera["size"])),
                    "review", "Point outside frame")
        polygon = np.array(points, dtype=np.float32)
        require(cv2.isContourConvex(polygon) and cv2.contourArea(polygon) >= 16,
                "review", "Draw a convex footprint")
        obj = observe(Ground(camera), label, polygon)
        obj.update(reviewer=True, reliable=obj["inside"], confidence=None)
        frame["objects"].append(obj)
        require(len(frame["objects"]) <= 24, "review", "Object count exceeded")
