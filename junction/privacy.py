"""Build a signed mask inventory before any frame leaves the private decoder."""
from fractions import Fraction

from .config import fields, number, rect
from .errors import require
from .vision import CLASSES, MAX_BOXES, rectangle, scan
from .weights import MODELS

KINDS = frozenset(CLASSES.values()) | {"face", "plate"}
WEIGHTS = {name: value["sha256"] for name, value in MODELS.items()}
CARRY_S = .24


def policy(camera):
    return camera.get("privacy", "auto" if camera.get("mode") == "traffic" else "manual")


def blackout(image, regions):
    for x, y, w, h in regions:
        image[y:y+h, x:x+w] = 0


def expanded(item, size, carry=False):
    x, y, w, h = item["rect"]
    # Whole road users cover windshields, riders and very small plates. Grow
    # the guard area for adjacent frames where a detector may have dropped out.
    margin = .35 if item["kind"] in ("face", "plate") else .10
    if carry:
        margin += .25
    dx = max(5, w*margin)
    dy = max(5, h*margin)
    return rectangle((x-dx, y-dy, x+w+dx, y+h+dy), size)


def regions(camera, inventory, index):
    size = camera["size"]
    if policy(camera) == "opaque":
        return [[0, 0, *size]]
    current = inventory[index]
    boxes = []
    for j in range(max(0, index-1), min(len(inventory), index+2)):
        neighbor = inventory[j]
        if abs(current["time"]-neighbor["time"]) > CARRY_S:
            continue
        boxes.extend(expanded(item, size, j != index) for item in neighbor["detections"])
    return boxes


def prepare(camera, packets):
    """A one-frame look-ahead covers short misses with at most two live frames."""
    inventory = []
    pending = None
    mode = policy(camera)
    for i, packet in enumerate(packets):
        image = packet[-1]
        fixed = camera["masks"] + camera.get("frame_masks", {}).get(str(i), [])
        blackout(image, fixed)
        if mode == "manual":
            yield packet, None
            continue
        inventory.append(dict(time=packet[2], detections=scan(image)))
        if pending is not None:
            yield redact(camera, pending, inventory, i-1)
        pending = packet
    if pending is not None:
        yield redact(camera, pending, inventory, len(inventory)-1)


def redact(camera, packet, inventory, index):
    masks = regions(camera, inventory, index)
    blackout(packet[-1], masks)
    return packet, dict(detections=inventory[index]["detections"], masks=masks)


def audit(camera, frames):
    """Check mask geometry from signed detections before reading any exported PNG."""
    mode = policy(camera)
    if mode == "manual":
        require(all("privacy" not in frame for frame in frames), "privacy", "Unexpected automatic data")
        return
    inventory = []
    for frame in frames:
        data = frame["privacy"]
        fields(data, ["detections", "masks"])
        found = data["detections"]
        require(isinstance(found, list) and len(found) <= MAX_BOXES, "privacy", "Bad detection list")
        for item in found:
            fields(item, ["kind", "score", "rect"])
            require(item["kind"] in KINDS, "privacy", "Unknown detection class")
            number(item["score"], 0, 1)
            rect(item["rect"], camera["size"])
        delta = (frame["pts"] - frames[0]["pts"]) * Fraction(frame["base"])
        inventory.append(dict(time=float(delta), detections=found))
    for i, frame in enumerate(frames):
        require(frame["privacy"]["masks"] == regions(camera, inventory, i),
                "privacy", "Missing or altered automatic mask")


def verify_pixels(camera, frame, image):
    fixed = camera["masks"] + camera.get("frame_masks", {}).get(str(frame["index"]), [])
    for x, y, w, h in fixed + frame.get("privacy", {}).get("masks", []):
        require(not image[y:y+h, x:x+w].any(), "privacy", "Exposed masked pixels")
