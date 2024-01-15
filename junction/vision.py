"""Bounded local inference. Only classes and rectangles leave this module."""
from functools import lru_cache
from math import ceil, floor

import cv2
import numpy as np

from .errors import JunctionError, require
from .weights import model

CLASSES = {0: "person", 1: "bicycle", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
VEHICLES = frozenset(CLASSES.values()) - {"person"}
SIDE = 640
MAX_BOXES = 128


@lru_cache(maxsize=2)
def session(name):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    return ort.InferenceSession(str(model(name)), sess_options=options, providers=["CPUExecutionProvider"])


def rectangle(box, size):
    """Round outwards before clipping. Ignore padding-only predictions."""
    x0, y0, x1, y1 = box
    w, h = size
    x0, y0 = max(0, floor(x0)), max(0, floor(y0))
    x1, y1 = min(w, ceil(x1)), min(h, ceil(y1))
    if x1 > x0 and y1 > y0:
        return [x0, y0, x1-x0, y1-y0]
    return None


def detection(kind, score, box, size):
    rect = rectangle(box, size)
    if rect:
        return dict(kind=kind, score=round(float(score), 4), rect=rect)
    return None


@lru_cache(maxsize=1)
def anchors():
    cells = []
    for stride in (8, 16, 32):
        y, x = np.indices((SIDE//stride, SIDE//stride))
        cells.append(np.column_stack([x.ravel(), y.ravel(), np.full(x.size, stride)]))
    return np.vstack(cells)


def traffic(image):
    """Decode YOLOX predictions back into coordinates of the original image."""
    h, w = image.shape[:2]
    scale = SIDE / max(w, h)
    scaled = cv2.resize(image, (max(1, int(w*scale)), max(1, int(h*scale))))
    padded = np.full((SIDE, SIDE, 3), 114, dtype=np.uint8)
    padded[:scaled.shape[0], :scaled.shape[1]] = scaled
    blob = cv2.dnn.blobFromImage(padded, swapRB=True)
    pred = session("traffic").run(["output"], {"images": blob})[0][0]
    require(pred.shape == (8400, 85) and np.isfinite(pred).all(), "model", "Invalid traffic output")
    labels = np.argmax(pred[:, 5:], axis=1)
    scores = pred[:, 4] * pred[np.arange(len(pred)), 5+labels]
    keep = np.flatnonzero((scores >= .22) & np.isin(labels, tuple(CLASSES)))
    if not keep.size:
        return []
    cells = anchors()[keep]
    centers = (pred[keep, :2]+cells[:, :2])*cells[:, 2:3]
    sizes = np.exp(pred[keep, 2:4].astype(float))*cells[:, 2:3]
    corners = np.column_stack((centers-sizes/2, centers+sizes/2))/scale
    boxes = []
    for i, coords in zip(keep, corners):
        item = detection(CLASSES[labels[i]], scores[i], coords, (w, h))
        if item:
            boxes.append(item)
    indices = cv2.dnn.NMSBoxes([b["rect"] for b in boxes], [b["score"] for b in boxes],
                              score_threshold=.20, nms_threshold=.48)
    return [boxes[i] for i in indices]


def faces(image):
    """Use only the bounding box. Discard landmarks immediately."""
    h, w = image.shape[:2]
    detector = cv2.FaceDetectorYN.create(str(model("face")), "", (w, h), .55, .3, 1000)
    _, rows = detector.detect(image)
    if rows is None:
        return []
    result = []
    for x, y, width, height, *rest in rows:
        item = detection("face", rest[-1], (x, y, x+width, y+height), (w, h))
        if item:
            result.append(item)
    return result


def plates(image):
    h, w = image.shape[:2]
    blob = cv2.dnn.blobFromImage(image, 1/255, (SIDE, SIDE), swapRB=True)
    scores, boxes = session("plate").run(["scores", "boxes"], {"pixel_values": blob})
    require(np.isfinite(scores).all() and np.isfinite(boxes).all(), "model", "Invalid plate output")
    result = []
    for i in np.flatnonzero(scores[0, :, 0] >= .20):
        x, y, width, height = boxes[0, i]
        item = detection("plate", scores[0, i, 0], ((x-width/2)*w, (y-height/2)*h,
                                                    (x+width/2)*w, (y+height/2)*h), (w, h))
        if item:
            result.append(item)
    return result


def scan(image):
    try:
        result = traffic(image) + faces(image) + plates(image)
        require(len(result) <= MAX_BOXES, "privacy", "Crowded frame exceeds automatic mask budget")
        return result
    except JunctionError:
        raise
    except (RuntimeError, ValueError, cv2.error, ImportError) as exc:
        raise JunctionError("model", "Offline detector failed") from exc
