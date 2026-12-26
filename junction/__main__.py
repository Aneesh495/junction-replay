import argparse
import json
from .replay import analyze
from .scene import demo


def main():
    parser = argparse.ArgumentParser(prog="junction")
    parser.add_argument("command", choices=["demo"])
    parser.parse_args()
    config, videos, log = demo()
    for label, source in [("camera", None), ("log", log)]:
        result = analyze(config, videos, source)
        print(json.dumps({label: result["events"]}))


if __name__ == "__main__":
    main()
