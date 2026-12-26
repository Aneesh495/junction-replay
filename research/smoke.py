"""Test a wheel outside the checkout using only published assets."""
import sys
from pathlib import Path
import subprocess
import tempfile
import hashlib
import json


def main():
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
        result=json.loads(subprocess.check_output([junction,"demo"],cwd=tmp))
        for label,status in [("camera","unresolved"),("log","supported")]:
            assert [e["red_entry"] for e in result[label]["entries"]]==[status,status]
        failed=subprocess.run([junction,"verify",dist/"camera.jr","--key",dist/"camera.json"],
                              cwd=tmp,capture_output=True)
        assert failed.returncode==2
        print("Wheel installed outside checkout. Both dossiers, raw videos, demo and invalid key checked.")


if __name__=="__main__":
    main()
