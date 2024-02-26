"""Single-operator loopback service. Serve only authenticated redacted frames."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from urllib.parse import urlsplit
import base64
import binascii

import cv2
import numpy as np

from .geometry import Ground
from .codec import canonical
from .config import fields, parse, for_import
from .errors import JunctionError, require
from .evidence import unpack
from .scene import demo

WEB = Path(__file__).with_name("web")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


class Studio(HTTPServer):
    def __init__(self, store, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = "http://127.0.0.1:" + str(self.server_port)
        self.token = token_urlsafe(32)
        self.store = store
        self.cache = None

    def open_case(self, case):
        if not self.cache or self.cache[0] != case:
            data, payload = self.store.load(case)
            images = unpack(data, self.store.public)[1]
            self.cache = (case, payload, images)
        return self.cache[1:]


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        pass

    def send(self, data, mime="application/json", status=200, attachment=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        if attachment:
            self.send_header("Content-Disposition", 'attachment; filename="'+attachment+'"')
        self.end_headers()
        self.wfile.write(data)

    def guard(self):
        require(self.headers.get("Host") == self.server.origin.split("//")[1],
                "host", "Wrong host")
        if self.path not in FILES:
            require(compare_digest(self.headers.get("X-Junction", ""), self.server.token),
                    "access", "Open the private studio URL")
        if self.command == "POST":
            require(self.headers.get("Origin") == self.server.origin,
                    "access", "Wrong origin")

    def fail(self, exc):
        code = getattr(exc, "code", "request")
        self.send(canonical(dict(error=code, message=str(exc))), status=403 if code == "access" else 400)

    def do_GET(self):
        try:
            self.guard()
            if self.path in FILES:
                filename, mime = FILES[self.path]
                self.send((WEB/filename).read_bytes(), mime)
                return
            if self.path == "/key":
                self.send(self.server.store.public, "application/octet-stream", attachment="public.key")
                return
            parts = urlsplit(self.path).path.split("/")
            require(len(parts) in (3, 4), "path", "Unknown route")
            _, route, case, *tail = parts
            if route == "video" and tail:
                from .redacted import render
                data, _ = self.server.store.load(case)
                video, _ = render(data, self.server.store.public, tail[0])
                self.send(video, "video/x-matroska", attachment=tail[0]+".mkv")
                return
            if route == "export" and not tail:
                self.send(self.server.store.load(case)[0], "application/octet-stream", attachment="review.jr")
                return
            payload, images = self.server.open_case(case)
            if route == "case" and not tail:
                report = payload["report"]
                lines = {}
                for camera in report["config"]["cameras"]:
                    rule = report["rule"]
                    x = rule["stop_x"]
                    span = 2 * rule["lane_half_m"]
                    lines[camera["name"]] = Ground(camera).project([(x, -span), (x, span)]).tolist()
                self.send(canonical(dict(payload, stop_bars=lines)))
            elif route == "masked" and tail and tail[0] in images:
                # A mask correction is drawn in original sensor coordinates.
                self.send(images[tail[0]], "image/png")
            elif route == "frame" and tail and tail[0] in images:
                data = images[tail[0]]
                name = tail[0].split(":")[0]
                camera = next(c for c in payload["report"]["config"]["cameras"] if c["name"] == name)
                if any(camera["distortion"]):
                    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                    data = cv2.imencode(".png", Ground(camera).dewarp(image))[1].tobytes()
                self.send(data, "image/png")
            else:
                raise JunctionError("path", "Unknown route")
        except (ValueError, OSError) as exc:
            self.fail(exc)

    def do_POST(self):
        try:
            self.guard()
            length = int(self.headers.get("Content-Length", "0"))
            require(0 < length <= 220_000_000, "size", "Invalid request size")
            body = parse(self.rfile.read(length))
            store = self.server.store
            if self.path == "/demo":
                fields(body, [])
                config, videos, log = demo()
                result = dict(case=store.ingest(config, videos), alternate=store.ingest(config, videos, log))
            elif self.path == "/review":
                fields(body, ["case", "action"])
                result = dict(case=store.revise(body["case"], body["action"]))
            elif self.path == "/ingest":
                fields(body, ["config", "log", "videos"], ["detector", "privacy"])
                config = for_import(body["config"], body["log"], body.get("detector"), body.get("privacy"))
                names = {cam["name"] for cam in config["cameras"]}
                require(isinstance(body["videos"], dict) and names == body["videos"].keys(),
                        "media", "Select one matching video per camera")
                videos = {n: base64.b64decode(v, validate=True) for n, v in body["videos"].items()}
                result = dict(case=store.ingest(config, videos, body["log"]))
            else:
                raise JunctionError("path", "Unknown route")
            self.send(canonical(result))
        except (OSError, ValueError, TypeError, binascii.Error) as exc:
            self.fail(exc)


def serve(store, port):
    require(0 <= port <= 65535, "port", "Invalid port")
    with Studio(store, port) as server:
        print(server.origin + "/#" + server.token, flush=True)
        server.serve_forever()
