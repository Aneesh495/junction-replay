"""Produce a static, read-only viewer from the original generated scene only."""
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from junction.__main__ import sample
from junction.codec import canonical
from junction.evidence import unpack, verify
from junction.geometry import Ground
from junction.redacted import render
from junction.store import Store

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "junction/web"
SITE = ROOT / "web/hosted-preview/site"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("Original studio changed; review hosted boundary")
    return text.replace(old, new, 1)


def build():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    with TemporaryDirectory(prefix="junction-public-synthetic-") as tmp:
        store = Store(Path(tmp) / "private")
        cases = sample(store, None)
        (SITE / "public.key").write_bytes(store.public)
        ids = {}
        for name, row in cases.items():
            case = row["case"]
            assert re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", case)
            ids[name] = case
            out = SITE / "cases" / case
            (out / "frames").mkdir(parents=True)
            data, payload = store.load(case)
            # Only the freshly generated scene may enter this path. sample() verifies
            # both signed dossiers against the original generated raw recordings.
            verified = verify(data, store.public)
            assert verified["report"] == payload["report"]
            _, images = unpack(data, store.public)
            report = payload["report"]
            bars = {}
            for camera in report["config"]["cameras"]:
                cam = camera["name"]
                assert re.fullmatch(r"[a-zA-Z0-9_-]+", cam)
                rule = report["rule"]
                x = rule["stop_x"]
                span = 2 * rule["lane_half_m"]
                bars[cam] = Ground(camera).project([(x, -span), (x, span)]).tolist()
                movie, _ = render(data, store.public, cam)
                (out / (cam + ".mkv")).write_bytes(movie)
            for frame, png in images.items():
                assert re.fullmatch(r"[a-zA-Z0-9_-]+:[0-9]+", frame)
                cam = next(c for c in report["config"]["cameras"] if c["name"] == frame.split(":")[0])
                if any(cam["distortion"]):
                    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
                    png = cv2.imencode(".png", Ground(cam).dewarp(img))[1].tobytes()
                (out / "frames" / (frame.replace(":", "-") + ".png")).write_bytes(png)
            (out / "case.json").write_bytes(canonical(dict(payload, stop_bars=bars)))
            (out / "review.jr").write_bytes(data)
        (SITE / "demo.json").write_bytes(canonical(dict(case=ids["camera"], alternate=ids["log"])))
        # Never copy the private workspace, signing key, raw inputs, imported videos or model assets.
    html = (ORIGINAL / "index.html").read_text()
    html = replace_once(html, 'href="/style.css"', 'href="style.css"')
    html = replace_once(html, 'src="/app.js"', 'src="app.js"')
    html = replace_once(html, '<button id="import">Open case</button>', "")
    html = replace_once(html, '<button id="challenge">Challenge or correct</button>', "")
    html = replace_once(html, '<main>', '<main><p role="note" style="padding:0 18px;color:#b4cbd0">Public synthetic, read-only scene. All reports and redacted frames were generated and verified by Junction Replay. Import, review edits and real-world decisions are not available in this preview.</p>')
    marker = '<dialog id="open">'
    assert html.count(marker) == 1
    html = html.split(marker)[0] + "</body></html>\n"
    (SITE / "index.html").write_text(html)
    js = (ORIGINAL / "app.js").read_text()
    js = replace_once(js, 'const token = location.hash.slice(1);', "")
    js = replace_once(js, 'const headers = {"X-Junction":token};', "")
    old = '''async function api(path, body) {
  const response = await fetch(path,body ? {method:"POST",headers,body:JSON.stringify(body)} : {headers});
  if(!response.ok) throw Error((await response.json()).message);
  return response;
}'''
    new = '''async function api(path, body) {
  const safe = /^[a-zA-Z0-9_-]+$/;
  let asset;
  const p = path.split("/");
  if(path === "/demo") asset = "demo.json";
  else if(path === "/key") asset = "public.key";
  else if(p.length >= 3 && safe.test(p[2])) {
    const base = "cases/" + p[2] + "/";
    if(p[1] === "case" && p.length === 3) asset = base+"case.json";
    if(p[1] === "export" && p.length === 3) asset = base+"review.jr";
    if(p[1] === "video" && p.length === 4 && safe.test(p[3])) asset = base+p[3]+".mkv";
    if(p[1] === "frame" && p.length === 4 && /^[a-zA-Z0-9_-]+:[0-9]+$/.test(p[3])) asset = base+"frames/"+p[3].replace(":","-")+".png";
  }
  if(!asset) throw Error("Only generated read-only evidence is available");
  const response = await fetch(asset);
  if(!response.ok) throw Error("Generated evidence is unavailable");
  return response;
}'''
    js = replace_once(js, old, new)
    marker = '$("import").onclick='
    assert js.count(marker) == 1
    js = js.split(marker)[0] + "\ntask(demo);\n"
    (SITE / "app.js").write_text(js)
    shutil.copyfile(ORIGINAL / "style.css", SITE / "style.css")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    (SITE / "source.json").write_text(json.dumps({"commit": revision, "synthetic_only": True}))
    (SITE / ".nojekyll").touch()
    print("Native generated paired dossiers and actual masked frame viewer verified; no private source or key copied.")


if __name__ == "__main__":
    build()
