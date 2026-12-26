import hashlib
import json
from pathlib import Path

from .errors import require


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, limit):
    with Path(path).open("rb") as stream:
        data = stream.read(limit+1)
    require(len(data) <= limit, "budget", "File too large")
    return data


def bind(report, inputs, images, actions):
    return dict(schema="junction.dossier.v1", report=report, inputs=inputs, review=actions,
                images={key: digest(data) for key, data in images.items()})
