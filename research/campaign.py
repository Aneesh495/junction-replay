"""Run the frozen study on encoded media. Keep the entire per-episode evidence."""
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
import platform
import subprocess
import time
import resource
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from junction.codec import canonical, digest
from junction.evidence import seal, verify
from junction.errors import require
from junction.study import SPLIT, Trial
from junction.tracking import predict
from .metrics import predictions, stratify


def run_episode(trial):
    config, videos, truth = trial.render()
    # Keep the ephemeral signing key and video in memory for this episode only.
    key = Ed25519PrivateKey.generate()
    dossier, _ = seal(config, videos, None, [], key)
    result = verify(dossier, key.public_key().public_bytes_raw(), videos)["report"]
    view = result["views"]["west"]
    frames = view["frames"]
    events = result["events"]
    entries = [e for e in events if e["kind"]=="entry"]
    front, speed, forecast = [], [], []
    tracks = defaultdict(list)
    for f, annotation in zip(frames,truth,strict=True):
        require(f["pts"] == annotation["ms"] and f["base"] == "1/1000",
                "pts", trial.key + " differs from the scripted clock")
        for obj in f["objects"]:
            if not obj["reliable"]:
                continue
            front.append([*obj["front"],annotation["front"]])
            history = tracks[obj["track"]]
            if len(history)>=2 and history[-2]["index"]+2 == f["index"]:
                x, _ = predict(history, f["time"][0])
                actual = annotation["front"]
                hold = sum(history[-1]["front"])/2
                forecast.append([abs(x-actual),abs(hold-actual)])
            history.append(dict(obj, time=f["time"], index=f["index"]))
    for event in events:
        if event["kind"] == "speed":
            a,b = [truth[int(key.split(":")[1])] for key in event["refs"]]
            expected = abs(b["front"]-a["front"])*1000/(b["ms"]-a["ms"])
            speed.append([*event["mps"],expected])
    return dict(**asdict(trial), key=trial.key, media_sha256=digest(videos["west"]),
                truth_sha256=digest(canonical(truth)), report_sha256=digest(canonical(result)),
                found=predictions(events), frames=len(frames), detected=len(front), raw_verified=True,
                rms_px=view["rms_px"], front=front, speed=speed, forecast=forecast,
                entry=[[*e["time"],trial.crossing] for e in entries],
                unresolved=not entries or any(e["red_entry"]=="unresolved" for e in entries))


def campaign(source):
    started = time.monotonic()
    rows = [run_episode(Trial(*args)) for args in SPLIT]
    return dict(version=1, source=source, generated_episodes=len(rows), actual_episodes=0,
                split_sha256=digest(canonical(SPLIT)), platform=platform.platform(),
                python=platform.python_version(), wall_s=time.monotonic()-started,
                peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                rss_unit="bytes" if sys.platform=="darwin" else "KiB",
                episodes=rows, summary=stratify(rows))


def main():
    source = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    result = campaign(source)
    path = Path(sys.argv[1])
    with path.open("xb") as stream:
        stream.write(canonical(result))
    print(result["summary"]["all"])


if __name__ == "__main__":
    main()
