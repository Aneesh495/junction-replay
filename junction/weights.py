"""Pinned, offline inference weights. Never fetch a model during case handling."""
from functools import lru_cache
from pathlib import Path
import json

from .codec import digest, read
from .errors import JunctionError, require

DIRECTORY = Path(__file__).with_name("models")
MODELS = json.loads(Path(__file__).with_name("models.json").read_text())


def validate_model(name, path):
    spec = MODELS[name]
    try:
        data = read(path, spec["size"])
    except OSError as exc:
        raise JunctionError("model", f"Missing {name} model. Run make models.") from exc
    require(len(data) == spec["size"] and digest(data) == spec["sha256"],
            "model", f"Invalid {name} model")
    return path


@lru_cache(maxsize=3)
def model(name):
    return validate_model(name, DIRECTORY / (name + ".onnx"))
