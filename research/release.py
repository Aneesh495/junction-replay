"""Build a self-checking preview on the exact tagged source."""
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import platform

from junction.codec import canonical, digest, read
from junction.errors import require
from junction import __version__
from .campaign import campaign
from .verify import check
from .ambiguity import check_ambiguity
from .scale import measure
from .paired import paired
from .vision_study import study as vision_study, verify_study
from junction.weights import MODELS, model


def git(*args):
    return subprocess.check_output(["git",*args])


def build():
    source = git("rev-parse","HEAD").decode().strip()
    require(not git("status","--porcelain"), "source", "Build a clean commit")
    require(os.getenv("GITHUB_SHA",source)==source, "source", "Wrong checkout")
    require(not os.getenv("GITHUB_REF_NAME") or os.getenv("GITHUB_REF_NAME")=="v"+__version__+"-preview.1",
            "version","Wrong tag")
    dist=Path("dist")
    dist.mkdir()
    files=git("ls-files","-z").decode().strip("\0").split("\0")
    inputs={name:digest(read(name,4_000_000)) for name in files}
    require(all(git("show",source+":"+name)==Path(name).read_bytes() for name in files),
            "source","Working tree differs from Git")
    for name in MODELS:
        model(name)
    subprocess.run([sys.executable,"-m","pip","wheel","--no-build-isolation","--no-deps",
                    "--no-cache-dir","--wheel-dir",str(dist),"."],check=True)
    source_zip=git("archive","--format=zip","--prefix=junction-replay/",source)
    (dist/"junction-source.zip").write_bytes(source_zip)
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        demo=paired(root)
        sample=root/"sample"
        for f in sample.iterdir():
            (dist/f.name).write_bytes(f.read_bytes())
        require(not (dist/"signing.key").exists(),"privacy","Private key in staging")
        photos = root/"photos"
        photos.mkdir()
        vision = vision_study(source, photos, dist)
        verify_study(vision, source, photos)
        (dist/"vision.json").write_bytes(canonical(vision))
    study=campaign(source)
    check(study,source)
    (dist/"study.json").write_bytes(canonical(study))
    evidence=dict(source=source,files=inputs,paired=demo,scale=measure(),ambiguity=check_ambiguity(),
                  generated=True,actual_footage=0,python=platform.python_version(),
                  versions=subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True).splitlines())
    (dist/"evidence.json").write_bytes(canonical(evidence))
    summary=study["summary"]["all"]
    m=summary["micro"]
    v = vision["summary"]
    notes=f"""# Junction Replay 0.2 Preview 1

Source `{source}`

The wheel bundles three offline models. New recording imports detect cars, buses, trucks, motorcycles and bicycles. Automatic masks cover detected faces, plates, people and vehicles. Inspect all frames before sharing. Opaque mode hides every pixel. The browser and CLI export verified silent MKV files.

Across {v['photos']} public photos and {v['generated_frames']} generated pan frames, the detector matched {v['matched']} of {v['vehicles']} marked vehicles. Dedicated face and plate detections matched {v['direct']} of {v['privacy_instances']} marked regions. The final masks fully covered {v['fully_masked']} of those regions. See `vision.json` for per-image evidence. The included `privacy.jr` is fully opaque and uses `privacy.key`.

The two supplied MKV files are generated lab scenes.
The same {demo['frames']} frames yield unresolved red entry without the synchronized log and supported red entry with it.

The {summary['episodes']} generated episodes yielded micro-F1 {m['f1']:.3f}, {m['fp']} false alarms and {m['fn']} misses. Mean speed interval width was {summary['calibration']['speed']['mean_width']:.2f} m/s.

Open gates include physical capture, field validation, privacy coverage under difficult conditions and the flagship source and history floors. The rules are fictional. Image boxes need measured ground annotations before they can support motion claims.

See the source archive for the operator guide and `study.json` for every trial. Pin the public key from this release separately before checking a dossier.
"""
    (dist/"RELEASE.md").write_text(notes)
    manifest="".join(f"{digest(path.read_bytes())}  {path.name}\n" for path in sorted(dist.iterdir()))
    (dist/"SHA256SUMS").write_text(manifest)
    print(notes)


if __name__=="__main__":
    build()
