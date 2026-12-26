"""Operator entry points for the local studio and portable evidence."""
import argparse
import json
from pathlib import Path
import sys

from .codec import digest, read
from .config import parse, for_import
from .errors import JunctionError, require
from .evidence import verify, LIMIT
from .media import MAX_BYTES
from .scene import demo
from .store import Store, write_private


def command_line():
    parser = argparse.ArgumentParser(prog="junction")
    parser.add_argument("--store", default=".local", help="Private case directory")
    commands = parser.add_subparsers(dest="command", required=True)
    sample = commands.add_parser("demo")
    sample.add_argument("--out", type=Path)
    ingest = commands.add_parser("ingest")
    ingest.add_argument("config")
    ingest.add_argument("videos", nargs="+", metavar="NAME=VIDEO")
    ingest.add_argument("--log")
    ingest.add_argument("--detector", choices=["traffic", "manual", "paint"])
    ingest.add_argument("--privacy", choices=["auto", "opaque", "manual"])
    for name in ("inspect", "export", "review"):
        sub = commands.add_parser(name)
        sub.add_argument("case")
        if name == "export":
            sub.add_argument("output")
        if name == "review":
            sub.add_argument("action", help="JSON action or ordered list of actions")
    clip = commands.add_parser("video", help="Export one masked camera to a silent MKV")
    clip.add_argument("case")
    clip.add_argument("camera")
    clip.add_argument("output")
    key = commands.add_parser("key")
    key.add_argument("output")
    check = commands.add_parser("verify")
    check.add_argument("dossier")
    check.add_argument("--key", required=True)
    check.add_argument("--raw", nargs="+", metavar="NAME=VIDEO")
    server = commands.add_parser("serve")
    server.add_argument("--port", type=int, default=8042)
    return parser.parse_args()


def video_map(items):
    videos = {}
    for item in items:
        name, sep, path = item.partition("=")
        require(sep and name and path and name not in videos and len(videos)<4,
                "video", "Expected distinct NAME=VIDEO arguments")
        videos[name] = read(path, MAX_BYTES)
    return videos


def sample(store, out):
    config, videos, log = demo()
    result = {}
    for label, source in (("camera", None), ("log", log)):
        case = store.ingest(config, videos, source)
        data, payload = store.load(case)
        report = verify(data, store.public, videos)["report"]
        result[label] = dict(case=case, entries=[e for e in report["events"] if e["kind"] == "entry"],
                             videos=payload["inputs"]["video"])
    if out:
        out.mkdir(mode=0o700)
        write_private(out/"public.key", store.public)
        for label, row in result.items():
            write_private(out/(label+".jr"), store.load(row["case"])[0])
        for name, data in videos.items():
            write_private(out/(name+".mkv"), data)
        write_private(out/"camera.json", json.dumps(config, indent=2).encode())
        write_private(out/"log.json", json.dumps(log, indent=2).encode())
    return result


def dispatch(args):
    if args.command == "verify":
        data = read(args.dossier, LIMIT+18_000_000)
        payload = verify(data, read(args.key, 32), video_map(args.raw) if args.raw else None)
        return dict(status="verified", raw=bool(args.raw), sha256=digest(data),
                    frames=len(payload["images"]), events=len(payload["report"]["events"]))
    store = Store(args.store)
    if args.command == "demo":
        return sample(store, args.out)
    if args.command == "key":
        write_private(args.output, store.public)
        return dict(fingerprint=digest(store.public))
    if args.command == "ingest":
        config = parse(read(args.config, 1_000_000))
        log = parse(read(args.log, 1_000_000)) if args.log else None
        config = for_import(config, log, args.detector, args.privacy)
        case = store.ingest(config, video_map(args.videos), log)
        return dict(case=case, status=store.load(case)[1]["report"]["status"])
    if args.command == "review":
        return dict(case=store.revise(args.case, parse(read(args.action, 1_000_000))))
    if args.command == "inspect":
        return store.load(args.case)[1]
    if args.command == "export":
        data, payload = store.load(args.case)
        write_private(args.output, data)
        return dict(sha256=digest(data), frames=len(payload["images"]))
    if args.command == "video":
        from .redacted import export
        return export(store, args.case, args.camera, args.output)
    if args.command == "serve":
        from .server import serve
        serve(store, args.port)
        return dict(status="closed")


def main():
    try:
        print(json.dumps(dispatch(command_line()), allow_nan=False))
    except (JunctionError, OSError, ValueError) as exc:
        print(json.dumps(dict(error=getattr(exc, "code", "io"), message=str(exc))), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
