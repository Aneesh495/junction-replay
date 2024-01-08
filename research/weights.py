"""Fetch only the pinned weights during bootstrap. Validate before installing."""
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path

from junction.weights import MODELS, DIRECTORY, validate_model


def main():
    DIRECTORY.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DIRECTORY) as tmp:
        for name, spec in MODELS.items():
            target = DIRECTORY / (name + ".onnx")
            if not target.exists():
                candidate = Path(tmp) / name
                subprocess.run(["curl", "-fsSL", "--max-time", "90", "--retry", "2",
                                "--max-filesize", str(spec["size"]), "--output", candidate,
                                spec["url"]], check=True)
                validate_model(name, candidate)
                candidate.replace(target)
            validate_model(name, target)
            print(name, spec["sha256"])


if __name__ == "__main__":
    main()
