"""Compare manually marked pixels with the plane and independent dimension references."""
from pathlib import Path
from math import dist
from junction.config import parse
from junction.geometry import Ground
from junction.replay import analyze
from junction.scene import demo


def measure():
    marks = parse(Path(__file__).with_name("annotations.json").read_bytes())
    config, videos, _ = demo()
    result = analyze(config, videos)
    rows = []
    for camera in config["cameras"]:
        name = camera["name"]
        ground = Ground(camera)
        view = result["views"][name]
        points = marks[name]
        refs = ground.undistort(points["reference"])
        plane = [(-10,-5),(-10,5),(0,-5),(0,5),(9,5)]
        errors = [dist(p,q) for p,q in zip(refs,ground.project(plane))]
        positions = []
        for index,fx,fy,bx,by in points["car"]:
            frame = view["frames"][index]
            vehicle = next(o for o in frame["objects"] if o["paint"]=="cyan")
            front, rear = ground.undistort([[fx,fy],[bx,by]])
            lo, hi, _ = ground.locate([front,rear])
            x = (lo[0][0]+hi[0][0])/2
            length = x-(lo[1][0]+hi[1][0])/2
            positions.append(dict(frame=frame["id"],time=frame["time"],manual_m=x,
                                  detected_m=vehicle["front"],length_m=length,reference_m=4))
        rows.append(dict(camera=name,reference_errors_px=errors,positions=positions))
    return rows
