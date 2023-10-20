"""Check the operator output using only the sealed frame ledger and the reference log."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

from junction.codec import digest
from junction.config import parse
from junction.evidence import verify
from junction.errors import require


def paired(root):
    out = root/"sample"
    result = parse(subprocess.check_output([sys.executable,"-m","junction","--store",
                                           str(root/"private"),"demo","--out",str(out)]))
    key = (out/"public.key").read_bytes()
    raw = {name:(out/(name+".mkv")).read_bytes() for name in ("east","west")}
    camera, logged = [verify((out/(label+".jr")).read_bytes(),key,raw)
                      for label in ("camera","log")]
    require(camera["images"]==logged["images"] and camera["inputs"]["video"]==logged["inputs"]["video"],
            "demonstration","Changed recording")
    require(camera["report"]["views"]==logged["report"]["views"],"demonstration","Changed observations")
    for label, data in (("camera",camera),("log",logged)):
        report=data["report"]
        entries=[e for e in report["events"] if e["kind"]=="entry"]
        require(entries==result[label]["entries"] and len(entries)==2,"demonstration","CLI mismatch")
        for item in entries:
            name=item["track"].split("/")[0]
            frames=report["views"][name]["frames"]
            lo,hi=item["time"]
            require(lo<=1.6<=hi,"entry","Reference crossing outside interval")
            before = max((f for f in frames if f["time"][1]<=lo), key=lambda f:f["index"])
            after = min((f for f in frames if f["time"][0]>=hi), key=lambda f:f["index"])
            require(all(f["color"]=="unknown" for f in frames[before["index"]:after["index"]+1]),
                    "visibility","Blind interval missing")
            require(item["red_entry"]==("supported" if label=="log" else "unresolved"),
                    "verdict","Wrong demonstration outcome")
            if label=="log":
                red=report["log"]["phases"][1]
                error=report["log"]["error_s"]
                require(red["color"]=="red" and red["start"]+error<=lo<=hi<=red["end"]-error,
                        "log","Phase does not cover entry")
    return dict(entries={k:v["entries"] for k,v in result.items()},
                inputs={k:digest(v) for k,v in raw.items()}, frames=len(camera["images"]))


def main():
    with TemporaryDirectory() as tmp:
        print(paired(Path(tmp)))


if __name__=="__main__":
    main()
