"""Fixed held-out workload. Truth comes from scripted trajectories, never from detections."""
from dataclasses import dataclass
import random

from .scene import View, ticks
from .media import encode

KINDS = ("red", "green", "amber", "transition", "halt", "roll", "miss", "occluded", "wrong_lane", "normal")
SETUPS = ("axial", "oblique")
VISIBILITY = ("clear", "glare", "blind")
SPLIT = tuple((kind, angle, light, seed) for kind in KINDS for angle in SETUPS
              for light in VISIBILITY for seed in range(10, 14))


@dataclass(frozen=True)
class Trial:
    kind: str
    setup: str
    light: str
    seed: int

    @property
    def key(self):
        return f"{self.kind}-{self.setup}-{self.light}-{self.seed}"

    @property
    def crossing(self):
        return 2.7 + (self.seed % 10)*.035

    def position(self, t):
        elapsed = t - self.crossing
        if self.kind in ("roll", "halt"):
            if elapsed >= -.45:
                return 4*elapsed
            duration = 1.45 if self.kind == "halt" else .56
            return -1.8 + 4*min(0, elapsed+.45+duration)
        return (4 + (self.seed % 10)*.3)*elapsed

    def phase(self, t):
        if self.kind == "transition":
            return "amber" if t < self.crossing else "red"
        return self.kind if self.kind in ("amber", "red") else "green"

    def render(self):
        angled = self.setup == "oblique"
        view = View(scale=1, angle=-.28 if angled else 0, lens=.05 if angled else 0)
        camera = view.camera
        camera["pixel_error"] = 1.1
        camera["survey_m"] = .01
        if self.kind in ("halt", "roll", "miss"):
            camera["control_type"] = "stop"
            camera["signal"] = None
        config = dict(version=1, cameras=[camera])
        truth = []
        rng = random.Random(self.seed+720)
        y = 0 if self.kind == "wrong_lane" else -2.1 + rng.random()*.45
        def frames():
            for ms in ticks(3300):
                t = ms/1000
                x = self.position(t)
                covered = self.kind == "occluded" and abs(t-self.crossing) < .24
                blind = self.light == "blind" and abs(t-self.crossing) < .38
                phase = self.phase(t)
                truth.append(dict(ms=ms, front=x, y=y, covered=covered, phase=phase, blind=blind))
                yield ms, view.draw([("cyan", x, y)], phase, blind=blind,
                                    occluded=covered, glare=self.light == "glare")
        return config, {"west": encode(frames())}, truth
