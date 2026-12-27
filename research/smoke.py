"""Test a wheel outside the checkout using only published assets."""
import sys
from pathlib import Path
import subprocess
import tempfile
import hashlib
import json
import zipfile


def main():
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("Usage: smoke.py DIST SOURCE")
        return
    if len(sys.argv) != 3 or sys.argv[1].startswith("-"):
        raise SystemExit("Usage: smoke.py DIST SOURCE")
    dist = Path(sys.argv[1]).resolve()
    source = sys.argv[2]
    files = set()
    for row in (dist/"SHA256SUMS").read_text().splitlines():
        expected,name=row.split("  ")
        assert Path(name).name==name and name not in files
        assert hashlib.sha256((dist/name).read_bytes()).hexdigest()==expected, name
        files.add(name)
    assert files=={p.name for p in dist.iterdir()}-{"SHA256SUMS"}
    evidence=json.loads((dist/"evidence.json").read_text())
    assert evidence["source"]==source
    assert json.loads((dist/"study.json").read_text())["source"]==source
    vision=json.loads((dist/"vision.json").read_text())
    assert vision["source"]==source and len(vision["photos"])==7
    wheel=next(dist.glob("*.whl"))
    with zipfile.ZipFile(wheel) as package:
        for key,spec in vision["models"].items():
            data=package.read("junction/models/"+key+".onnx")
            assert hashlib.sha256(data).hexdigest()==spec["sha256"]
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        subprocess.run([sys.executable,"-m","venv",tmp],check=True)
        exe=path/"bin"/"python"
        subprocess.run([exe,"-m","pip","install","--no-cache-dir",*dist.glob("*.whl")],check=True,cwd=tmp)
        junction=path/"bin"/"junction"
        for label in ("camera","log"):
            checked=subprocess.check_output([junction,"verify",dist/(label+".jr"),"--key",dist/"public.key",
                                               "--raw","west="+str(dist/"west.mkv"),"east="+str(dist/"east.mkv")],cwd=tmp)
            assert json.loads(checked)["raw"]
        opaque=json.loads(subprocess.check_output([junction,"verify",dist/"privacy.jr",
                                                    "--key",dist/"privacy.key"],cwd=tmp))
        assert opaque["frames"]==3
        scan = subprocess.check_output([exe,"-c",
            "import numpy as np;from junction.vision import scan;print(scan(np.zeros((96,128,3),np.uint8)))"],
            cwd=tmp)
        assert scan.strip()==b"[]"
        result=json.loads(subprocess.check_output([junction,"demo"],cwd=tmp))
        for label,status in [("camera","unresolved"),("log","supported")]:
            assert [e["red_entry"] for e in result[label]["entries"]]==[status,status]
        failed=subprocess.run([junction,"verify",dist/"camera.jr","--key",dist/"camera.json"],
                              cwd=tmp,capture_output=True)
        assert failed.returncode==2
        print("Wheel installed outside checkout. Both dossiers, raw videos, demo and invalid key checked.")


if __name__=="__main__":
    main()
