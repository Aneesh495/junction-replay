"""Signed portable dossiers. The verification key comes from outside the archive."""
from io import BytesIO
from zipfile import ZIP_STORED, BadZipFile, ZipFile

import cv2
import numpy as np
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .codec import bind, canonical, digest
from .config import fields, parse, validate
from .detect import inspect
from .errors import require, JunctionError
from .geometry import Ground
from .replay import analyze, evaluate
from .review import apply
from .rules import RULE
from .oracle import check
from .privacy import audit, policy, verify_pixels, WEIGHTS

LIMIT = 160_000_000


def seal(config, videos, log, actions, key):
    images = {}
    total = 0

    def keep(frame, masked):
        nonlocal total
        ok, png = cv2.imencode(".png", masked, [cv2.IMWRITE_PNG_COMPRESSION, 3])
        require(ok, "image", "PNG encoding failed")
        data = png.tobytes()
        total += len(data)
        require(total <= LIMIT, "budget", "Redacted image budget exceeded")
        images[frame["id"]] = data

    report = analyze(config, videos, log, keep, actions)
    inputs = dict(video={name: digest(data) for name, data in videos.items()},
                  calibration=digest(canonical(config)), log=digest(canonical(log)))
    payload = bind(report, inputs, images, actions)
    return pack(payload, images, key), payload


def pack(payload, images, key):
    body = canonical(payload)
    require(len(body) <= 16_000_000, "budget", "Report too large")
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as z:
        z.writestr("dossier.json", body)
        z.writestr("signature", key.sign(body))
        for name, data in images.items():
            z.writestr("frames/" + name + ".png", data)
    return output.getvalue()


def unpack(data, public):
    require(len(data) <= LIMIT+18_000_000, "budget", "Dossier too large")
    try:
        with ZipFile(BytesIO(data)) as z:
            entries = z.infolist()
            require(len(entries) <= 4802 and all(e.compress_type == ZIP_STORED for e in entries),
                    "archive", "Invalid archive layout")
            require(sum(e.file_size for e in entries) <= len(data), "archive", "Overlapping members")
            body = z.read("dossier.json")
            require(len(body) <= 16_000_000, "budget", "Oversized report")
            Ed25519PublicKey.from_public_bytes(public).verify(z.read("signature"), body)
            payload = parse(body)
            fields(payload, ["schema", "report", "inputs", "review", "images"])
            require(payload["schema"] == "junction.dossier.v1" and body == canonical(payload),
                    "schema", "Unexpected dossier format")
            names = {key: "frames/" + key + ".png" for key in payload["images"]}
            expected = set(names.values()) | {"dossier.json", "signature"}
            require(len(entries) == len(expected) and set(z.namelist()) == expected,
                    "archive", "Missing or duplicate files")
            images = {key: z.read(path) for key, path in names.items()}
            for key, image in images.items():
                require(digest(image) == payload["images"][key], "hash", "Changed frame " + key)
            return payload, images
    except InvalidSignature as exc:
        raise JunctionError("signature", "Untrusted signature") from exc
    except (BadZipFile, KeyError, TypeError, ValueError, RuntimeError) as exc:
        if isinstance(exc, JunctionError):
            raise
        raise JunctionError("archive", "Invalid dossier") from exc


def verify(data, public, videos=None):
    payload, images = unpack(data, public)
    try:
        report = payload["report"]
        config, log = report["config"], report["log"]
        names = validate(config, log)
        inputs = payload["inputs"]
        fields(inputs, ["video", "calibration", "log"])
        require(inputs["calibration"] == digest(canonical(config)) and
                inputs["log"] == digest(canonical(log)) and names == inputs["video"].keys(),
                "inputs", "Changed calibration or log")
        require(report["rule"] == RULE, "rule", "Unrecognized rule edition")
        check(report, images)
        views = {}
        for camera in config["cameras"]:
            name = camera["name"]
            ground = Ground(camera)
            frames = []
            origin = None
            sequence = report["views"][name]["frames"]
            audit(camera, sequence)
            for i, item in enumerate(sequence):
                key = f"{name}:{i}"
                data = images[key]
                size = camera["size"]
                require(data.startswith(b"\x89PNG\r\n\x1a\n") and
                        data[16:24] == b"".join(n.to_bytes(4, "big") for n in size),
                        "image", "Wrong PNG size")
                image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                require(image is not None and list(image.shape[1::-1]) == size, "image", "Unreadable image")
                verify_pixels(camera, item, image)
                if origin is None:
                    origin = item["pts"]
                from fractions import Fraction
                time = float((item["pts"]-origin)*Fraction(item["base"]))
                frame, _ = inspect(camera, ground, i, item["pts"], item["base"], time, image,
                                   privacy=item.get("privacy"))
                frames.append(frame)
            views[name] = dict(rms_px=ground.rms, frames=frames)
            if policy(camera) != "manual":
                views[name]["models"] = WEIGHTS
        apply(config, views, payload["review"])
        rebuilt = evaluate(config, views, log)
        require(canonical(rebuilt) == canonical(report), "replay", "Reconstruction differs")
        if videos is not None:
            require({k: digest(v) for k, v in videos.items()} == inputs["video"],
                    "raw", "Private video digest mismatch")
            def compare(frame, image):
                signed = cv2.imdecode(np.frombuffer(images[frame["id"]], np.uint8), cv2.IMREAD_COLOR)
                require(np.array_equal(signed, image), "raw", "Frame differs from private recording")
            original = analyze(config, videos, log, compare, payload["review"])
            require(canonical(original) == canonical(report), "raw", "Private replay differs")
        return payload
    except (KeyError, IndexError, TypeError, ArithmeticError, cv2.error, ValueError) as exc:
        if isinstance(exc, JunctionError):
            raise
        raise JunctionError("schema", "Malformed evidence") from exc
