"""Export the verified, masked image sequence with original presentation spacing."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import os

import cv2
import numpy as np

from .codec import digest
from .errors import require
from .evidence import unpack
from .media import decode, encode, MAX_BYTES


def pixels(images, ref):
    return cv2.imdecode(np.frombuffer(images[ref], np.uint8), cv2.IMREAD_COLOR)


def render(data, public, camera):
    payload, images = unpack(data, public)
    report = payload["report"]
    require(camera in report["views"], "camera", "Unknown camera")
    frames = report["views"][camera]["frames"]
    origin = frames[0]["pts"]
    times = [(frame["pts"]-origin)*Fraction(frame["base"])*1000 for frame in frames]
    millis = [round(t) for t in times]
    require(all(b>a for a,b in zip(millis, millis[1:])), "pts",
            "Frame rate exceeds millisecond export precision")
    data = encode((pts, pixels(images, f["id"])) for pts, f in zip(millis, frames))
    require(len(data) <= MAX_BYTES, "budget", "Redacted video exceeds export limit")
    size = list(pixels(images, frames[0]["id"]).shape[1::-1])
    for packet, frame, ms in zip(decode(data, size), frames, millis, strict=True):
        require(packet[0]*Fraction(packet[1]) == Fraction(ms, 1000), "pts", "Export changed time")
        require(np.array_equal(packet[-1], pixels(images, frame["id"])), "privacy",
                "Export changed masked pixels")
    return data, len(frames)


def export(store, case, camera, output):
    """The store verifies the dossier. Only its masked PNGs enter the encoder."""
    data, payload = store.load(case)
    video, count = render(data, store.public, camera)
    path = Path(output)
    with TemporaryDirectory(dir=path.parent) as tmp:
        stage = Path(tmp)/"redacted.mkv"
        with stage.open("xb") as stream:
            stream.write(video)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(stage, path)
    return dict(sha256=digest(video), frames=count, camera=camera,
                flags=payload["report"]["status"]["flags"])
