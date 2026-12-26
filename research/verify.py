"""Verify a captured study without trusting aggregate counters or event labels."""
from pathlib import Path
import sys
import subprocess

from junction.codec import canonical, digest, read
from junction.config import parse
from junction.study import SPLIT, Trial
from junction.errors import require
from .metrics import stratify
from .campaign import run_episode


def check(data, source, rerun=True):
    require(data["version"]==1 and data["source"]==source, "source", "Wrong study revision")
    pinned = Path(__file__).with_name("split.sha256").read_text().strip()
    require(pinned==data["split_sha256"]==digest(canonical(SPLIT)), "split", "Changed split")
    rows = data["episodes"]
    require(len(rows)==data["generated_episodes"]==240 and data["actual_episodes"]==0,
            "counts", "Incorrect generated or actual count")
    for args, row in zip(SPLIT, rows, strict=True):
        trial = Trial(*args)
        require(row["key"]==trial.key, "split", "Reordered or missing episode")
        require(row["raw_verified"] is True, "raw", "Missing raw replay")
        require(all(lo<=hi for key in ("front","entry","speed") for lo,hi,_ in row[key]),
                "interval", "Inverted interval")
        if rerun:
            require(canonical(run_episode(trial))==canonical(row), "replay", trial.key)
    require(canonical(stratify(rows))==canonical(data["summary"]), "metrics", "Changed summary")
    return data["summary"]["all"]["micro"]


def main():
    source = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    print(check(parse(read(sys.argv[1],16_000_000)),source))


if __name__ == "__main__":
    main()
