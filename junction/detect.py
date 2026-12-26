"""Controlled-scene detector. The manual mode accepts measured ground footprints."""
import cv2
import numpy as np

from .geometry import Ground
from .interval import Span
from .signal import lamp
from .vision import VEHICLES


def components(image):
    b, g, r = cv2.split(image.astype(np.int16))
    masks = {"cyan": (b-r > 90) & (g-r > 65) & (b-g > 15),
             "orange": (r-b > 105) & (r-g > 65) & (g-b > 35)}
    for paint, mask in masks.items():
        contours, _ = cv2.findContours(mask.astype("uint8"), cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:12]:
            if cv2.contourArea(contour) >= 75:
                yield paint, cv2.convexHull(contour).reshape(-1, 2)


def observe(ground, paint, polygon):
    lo, hi, inside = ground.locate(polygon)
    lo, hi = np.asarray(lo), np.asarray(hi)
    front = Span(float(lo[:, 0].max()), float(hi[:, 0].max()))
    back = Span(float(lo[:, 0].min()), float(hi[:, 0].min()))
    left = Span(float(lo[:, 1].min()), float(hi[:, 1].min()))
    right = Span(float(lo[:, 1].max()), float(hi[:, 1].max()))
    width = (right.lo+right.hi-left.lo-left.hi)/2
    length = (front.lo+front.hi-back.lo-back.hi)/2
    plausible = 3.6 <= length <= 4.4 and 1.4 <= width <= 2.2
    return dict(paint=paint, polygon=polygon.tolist(), front=front.pair(), back=back.pair(),
                left=left.pair(), right=right.pair(), inside=inside,
                confidence=float(max(0., 1 - abs(length-4)/4 - abs(width-1.8)/1.8)), reliable=inside and plausible)


def road_users(ground, detections):
    """A projected image box supplies a proposal, never a measured ground footprint."""
    for item in detections:
        if item["kind"] not in VEHICLES:
            continue
        x, y, w, h = item["rect"]
        corners = [[x, y], [x+w-1, y], [x+w-1, y+h-1], [x, y+h-1]]
        polygon = np.round(ground.undistort(corners), 4)
        obj = observe(ground, item["kind"], polygon)
        obj.update(confidence=item["score"], reliable=False, vehicle_class=item["kind"],
                   source="image_box", image_rect=item["rect"])
        yield obj


def inspect(camera, ground, index, pts, base, time, image, privacy=None):
    # Callers provide pixels with both operator and automatic masks applied.
    color = lamp(image, camera["signal"]) if camera["signal"] else "unknown"
    dewarped = ground.dewarp(image)
    objects = []
    if camera.get("mode", "paint") == "paint":
        objects = [observe(ground, paint, path) for paint, path in components(dewarped)]
    if camera.get("mode") == "traffic":
        objects = list(road_users(ground, privacy["detections"]))
    name = camera["name"]
    frame = dict(id=f"{name}:{index}", index=index, pts=pts, base=base,
                 time=Span.around(time+camera["offset_s"], camera["clock_error_s"]).pair(),
                 color=color, objects=objects)
    if privacy is not None:
        frame["privacy"] = privacy
    return frame, dewarped
