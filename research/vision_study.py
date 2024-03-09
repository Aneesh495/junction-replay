"""Measure selected targets on public photos, then replay a moving crop of each.

The photos stay in temporary private storage. Only box and coverage statistics
are written. The scripted pan tests redaction continuity, not road geometry.
"""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import time

import cv2
import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from junction.codec import canonical, digest, read
from junction.config import parse
from junction.detect import components
from junction.errors import require
from junction.evidence import seal, unpack, verify
from junction.redacted import render
from junction.media import encode
from junction.vision import VEHICLES
from junction.weights import MODELS

LABELS = Path(__file__).with_name("photo_labels.json")
LIMIT = 10_000_000


def source(name, sample, root):
    file = root / (name + Path(sample["source"]).suffix)
    if not file.exists():
        subprocess.run(["curl", "-fsSL", "--max-time", "45", "--retry", "2",
                        "--user-agent", "JunctionReplay/0.2 (github.com/Aneesh495/junction-replay)",
                        "--max-filesize", str(LIMIT), "-o", file, sample["source"]], check=True)
    raw = read(file, LIMIT)
    require(digest(raw) == sample["sha256"], "source", name + " source changed")
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    require(image is not None, "source", "Cannot read photo")
    scale = min(1, 920/max(image.shape[:2]))
    return cv2.resize(image, None, fx=scale, fy=scale)


def calibration(image):
    h, w = image.shape[:2]
    return dict(version=1, cameras=[dict(name="photo", size=[w, h], mode="traffic",
        intrinsics=[[w, 0, w/2], [0, w, h/2], [0, 0, 1]], distortion=[0]*5,
        control=[[0, 0, 0, 0], [w-1, 0, 10, 0], [w-1, h-1, 10, 8], [0, h-1, 0, 8]],
        signal=None, offset_s=0, clock_error_s=.005, pixel_error=1, survey_m=.01, masks=[])])


def overlap(a, b):
    x, y, w, h = a
    u, v, s, t = b
    common = max(0, min(x+w, u+s)-max(x, u)) * max(0, min(y+h, v+t)-max(y, v))
    return common / (w*h+s*t-common)


def match(targets, boxes):
    """Match each prediction at most once. Unlabeled objects are unscored."""
    matched = set()
    result = []
    for kind, *target in targets:
        candidates = [(overlap(target, box["rect"]), i) for i, box in enumerate(boxes)
                      if i not in matched and box["kind"] == kind]
        iou, index = max(candidates, default=(0, -1))
        if iou >= .5:
            matched.add(index)
        result.append(dict(kind=kind, iou=round(iou, 5), hit=iou >= .5))
    return result


def privacy(targets, image, detections, dx):
    rows = []
    for kind, x, y, w, h in targets:
        x += dx
        patch = image[y:y+h, x:x+w]
        require(patch.shape[:2] == (h, w), "label", "Privacy box outside frame")
        exposed = int(np.count_nonzero(np.any(patch != 0, axis=2)))
        direct = max((overlap([x,y,w,h], b["rect"]) for b in detections if b["kind"] == kind),
                     default=0)
        rows.append(dict(kind=kind, pixels=h*w, exposed=exposed, direct=direct >= .5))
    return rows


def measure(name, sample, root, example=None):
    image = source(name, sample, root)
    h, w = image.shape[:2]
    shifts = [0, 4, 9]
    pictures = [(ms, cv2.warpAffine(image, np.float32([[1,0,dx],[0,1,0]]), (w,h)))
                for ms, dx in zip([0, 90, 210], shifts)]
    videos = {"photo": encode(pictures)}
    key = Ed25519PrivateKey.generate()
    start = time.monotonic()
    data, _ = seal(calibration(image), videos, None, [], key)
    seconds = time.monotonic() - start
    public = key.public_key().public_bytes_raw()
    report = verify(data, public, videos)["report"]
    _, frames = unpack(data, public)
    clip, count = render(data, public, "photo")
    require(count == len(shifts), "frames", "Missing exported video frames")
    if example is not None and name == "bus":
        # Publish a privacy-safe sample even if a distant road user went undetected.
        config = calibration(image)
        config["cameras"][0]["privacy"] = "opaque"
        demonstration, _ = seal(config, videos, None, [], key)
        checked = verify(demonstration, public, videos)
        require(checked["report"]["views"]["photo"]["frames"][0]["objects"],
                "demo", "Expected traffic detections")
        (example/"privacy.jr").write_bytes(demonstration)
        (example/"privacy.key").write_bytes(public)
    observations = report["views"]["photo"]["frames"]
    require(len(observations)==len(shifts), "frames", "Incomplete replay")
    boxes = observations[0]["privacy"]["detections"]
    vehicles = [b for b in boxes if b["kind"] in VEHICLES]
    baseline = [cv2.boundingRect(p) for _, p in components(image)]
    target_hits = match(sample["traffic"], vehicles)
    for row, (_, *rect) in zip(target_hits, sample["traffic"]):
        row["paint_hit"] = any(overlap(rect, box) >= .5 for box in baseline)
    masks = []
    for frame, dx in zip(observations, shifts):
        png = cv2.imdecode(np.frombuffer(frames[frame["id"]], np.uint8), cv2.IMREAD_COLOR)
        masks.append(privacy(sample["privacy"], png, frame["privacy"]["detections"], dx))
    return dict(name=name, raw_sha256=sample["sha256"], media_sha256=digest(videos["photo"]),
                exported_sha256=digest(clip),
                frames=len(frames), vehicle_detections=len(vehicles), targets=target_hits,
                masks=masks, seal_s=round(seconds, 3), verified=True)


def summarize(rows):
    targets = [t for row in rows for t in row["targets"]]
    sensitive = [t for row in rows for frame in row["masks"] for t in frame]
    return dict(photos=len(rows), generated_frames=sum(r["frames"] for r in rows),
                vehicles=len(targets), matched=sum(t["hit"] for t in targets),
                paint_matched=sum(t["paint_hit"] for t in targets),
                matched_by_class=dict(Counter(t["kind"] for t in targets if t["hit"])),
                privacy_instances=len(sensitive), direct=sum(t["direct"] for t in sensitive),
                fully_masked=sum(t["exposed"] == 0 for t in sensitive),
                exposed_pixels=sum(t["exposed"] for t in sensitive),
                annotated_pixels=sum(t["pixels"] for t in sensitive))


def study(sha, root, example=None):
    labels = parse(LABELS.read_bytes())
    rows = [measure(name, sample, root, example) for name, sample in labels.items()]
    return dict(source=sha, labels_sha256=digest(LABELS.read_bytes()), models=MODELS,
                photos=rows, summary=summarize(rows))


def verify_study(saved, source, root):
    """Repeat every input, pixel check and export. Timing is machine dependent."""
    require(saved["source"] == source, "source", "Wrong revision")
    actual = study(source, root)
    def comparable(record):
        rows = [{k:v for k,v in row.items() if k != "seal_s"} for row in record["photos"]]
        return canonical(dict(record, photos=rows))

    require(comparable(saved) == comparable(actual), "replay", "Photo study differs")
    return actual["summary"]


def main():
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    with TemporaryDirectory() as tmp:
        root = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tmp)
        if sys.argv[1] == "verify":
            path = Path(sys.argv[2])
            root = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(tmp)
            print(verify_study(parse(read(path, LIMIT)), sha, root))
            return
        result = study(sha, root)
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(canonical(result))
    print(result["summary"])


if __name__ == "__main__":
    main()
