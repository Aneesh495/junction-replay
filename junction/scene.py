"""Generated, physically scaled lab intersection. Coordinates are in metres."""
from math import cos, sin

import cv2
import numpy as np

from .media import encode

PAINT = {"cyan": (211, 165, 36), "orange": (28, 111, 244)}
LIGHTS = {"red": (41, 53, 255), "amber": (18, 211, 255), "green": (64, 230, 52)}


class View:
    def __init__(self, name="west", scale=2, angle=0, lens=0, offset=0):
        self.scale = scale
        self.w, self.h = 320*scale, 192*scale
        self.k = np.array([[self.w, 0, self.w/2], [0, self.w, self.h/2], [0, 0, 1]])
        self.d = np.array([lens, 0., 0., 0., 0.])
        self.matrix = scale * np.array([[12*cos(angle), -10*sin(angle)],
                                        [10*sin(angle), 10*cos(angle)]])
        self.center = np.array([self.w*.54, self.h*.54])
        self.crop = [275*scale, 7*scale, 18*scale, 48*scale]
        survey = [(x, y) for x in (-10, 0, 9) for y in (-5, 5)]
        markers = self.screen(survey)
        if lens:
            uv = np.c_[(markers-self.k[:2, 2])/self.w, np.ones(len(markers))]
            markers = cv2.projectPoints(uv, np.zeros(3), np.zeros(3), self.k, self.d)[0][:, 0]
            pixels = np.indices((self.h, self.w), dtype=np.float32)[::-1].transpose(1, 2, 0)
            self.warp = cv2.undistortPoints(pixels.copy().reshape(-1, 2), self.k, self.d, P=self.k).reshape(pixels.shape)
        # Survey inputs are measured pixels. Store a fixed precision so platform
        # differences in the projection library do not change the input record.
        markers = np.round(markers, 9)
        self.camera = dict(name=name, size=[self.w, self.h], intrinsics=self.k.tolist(),
                           distortion=self.d.tolist(), signal=self.crop, offset_s=offset,
                           clock_error_s=.004, pixel_error=1.5, survey_m=.015,
                           control=np.c_[markers, survey].tolist(), masks=[])
        self.background = self.road()

    def screen(self, points):
        return np.asarray(points) @ self.matrix.T + self.center

    def shape(self, image, vertices, color):
        cv2.fillConvexPoly(image, np.rint(self.screen(vertices)).astype(np.int32), color)

    def box(self, image, x, y, w, h, color):
        self.shape(image, [(x, y), (x+w, y), (x+w, y+h), (x, y+h)], color)

    def road(self):
        image = np.full((self.h, self.w, 3), (81, 101, 83), np.uint8)
        for x, y, w, h in [(-20, -5, 40, 10), (2, -16, 8, 32)]:
            self.box(image, x, y, w, h, (158, 162, 158))
            self.box(image, x+.3, y+.3, w-.6, h-.6, (63, 66, 70))
        for x in range(-18, 18, 3):
            if x < 0 or x > 10:
                self.box(image, x, -.06, 1.4, .12, (196, 198, 203))
        for y in np.arange(-4, 4, .8):
            self.box(image, .7, y, 1.1, .43, (197, 199, 197))
        self.box(image, -.2, -4.3, .2, 8.6, (237, 240, 233))
        for x, y in np.array(self.camera["control"])[:, 2:]:
            p = np.rint(self.screen([x, y])).astype(int)
            cv2.drawMarker(image, p, (245, 240, 233), cv2.MARKER_CROSS, 7*self.scale, self.scale)
        return image

    def paint(self, image, front, y, name):
        x = front - 4
        self.box(image, x+.13, y-.78, 4, 1.8, (41, 43, 45))
        self.box(image, x, y-.9, 4, 1.8, PAINT[name])
        for p in (x+.5, x+2.75):
            self.box(image, p, y-.71, .56, 1.42, (47, 57, 60))
        for dy in (-.74, .56):
            self.box(image, x+3.72, y+dy, .24, .17, (228, 235, 249))
            self.box(image, x+.04, y+dy, .16, .17, (41, 45, 195))
        self.box(image, x+3.92, y-.33, .08, .66, (233, 232, 228))

    def draw(self, cars, phase, blind=False, occluded=False, glare=False):
        image = self.background.copy()
        for name, front, y in cars:
            self.paint(image, front, y, name)
        if occluded:
            self.box(image, -5, -4, 7, 7, (103, 108, 110))
        x, y, w, h = self.crop
        image[y:y+h, x:x+w] = (26, 28, 31)
        for i, color in enumerate(LIGHTS):
            fill = LIGHTS[color] if phase == color else (52, 54, 56)
            cv2.circle(image, (x+w//2, y+(2*i+1)*h//6), 6*self.scale, fill, -1)
        if blind:
            image[y:y+h, x:x+w] = (100, 102, 105)
        if glare:
            center = tuple(self.screen([0, -1]).astype(int))
            cv2.circle(image, center, 10*self.scale, (250, 250, 250), -1)
            image = cv2.addWeighted(image, .76, np.full_like(image, 240), .24, 0)
        if self.d.any():
            image = cv2.remap(image, self.warp, None, cv2.INTER_LINEAR)
        return image


def ticks(duration=3000):
    ms = 0
    while ms <= duration:
        yield ms
        ms += (80, 110, 90, 120)[(ms//100) % 4]


def demo():
    views = [View(), View("east", angle=-.32, lens=.045, offset=.04)]
    for view in views:
        view.camera.update(mode="paint", privacy="manual")
    log = dict(version=1, synchronized=True, error_s=.015,
               phases=[dict(start=-.1, end=1.2, color="green"),
                       dict(start=1.2, end=4, color="red")])
    videos = {}
    for view in views:
        def frames():
            for ms in ticks():
                t = ms/1000 + view.camera["offset_s"]
                cars = [("cyan", 5*(t-1.6), -1.8), ("orange", 2.8-2*t, 1.8)]
                yield ms, view.draw(cars, "red" if t >= 1.2 else "green", blind=1.1 <= t <= 2.1)
        videos[view.camera["name"]] = encode(frames())
    return dict(version=1, cameras=[v.camera for v in views]), videos, log
