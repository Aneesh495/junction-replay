"""Fit a planar mapping from measured control points after lens correction."""
import cv2
import numpy as np

from .errors import require


class Ground:
    def __init__(self, camera):
        self.k = np.array(camera["intrinsics"], dtype=float)
        self.d = np.array(camera["distortion"], dtype=float)
        self.size = tuple(camera["size"])
        control = np.array(camera["control"], dtype=float)
        pixels = self.undistort(control[:, :2])
        plane = control[:, 2:]
        self.map, _ = cv2.findHomography(pixels, plane, 0)
        require(self.map is not None and np.linalg.cond(self.map) < 1e7,
                "calibration", "Degenerate ground plane")
        self.inverse = np.linalg.inv(self.map)
        residuals = np.linalg.norm(self.project(plane) - pixels, axis=1)
        self.rms = round(float(np.sqrt(np.mean(residuals ** 2))), 9)
        self.error = float(residuals.max()) + camera["pixel_error"]
        self.survey = camera["survey_m"]
        self.hull = cv2.convexHull(pixels.astype(np.float32))
        require(self.rms < 3 and cv2.contourArea(self.hull) > 100,
                "calibration", "Control points disagree or span too little area")

    def undistort(self, pixels):
        return cv2.undistortPoints(np.ascontiguousarray(pixels, dtype=float), self.k, self.d,
                                   P=self.k).reshape(-1, 2)

    def dewarp(self, image):
        if not self.d.any():
            return image
        return cv2.undistort(image, self.k, self.d, None, self.k)

    def project(self, points):
        return cv2.perspectiveTransform(np.asarray(points, dtype=float)[None], self.inverse)[0]

    def locate(self, pixels):
        """Bound coordinates over a pixel error box. A pole invalidates the box."""
        points = np.asarray(pixels, dtype=float)
        signs = np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]])
        corners = points[:, None, :] + signs * self.error
        denominators = corners @ self.map[2, :2] + self.map[2, 2]
        require(np.all(denominators > 1e-6) or np.all(denominators < -1e-6),
                "calibration", "Projection crosses the horizon")
        samples = cv2.perspectiveTransform(corners, self.map)
        # Quantize outwards at nanometre resolution to keep a portable ledger.
        # A small guard band covers numerical noise around grid boundaries.
        lo = np.floor((samples.min(axis=1)-self.survey)*1e9 - .01) / 1e9
        hi = np.ceil((samples.max(axis=1)+self.survey)*1e9 + .01) / 1e9
        inside = all(cv2.pointPolygonTest(self.hull, tuple(p), False) >= 0 for p in points)
        return lo.tolist(), hi.tolist(), inside
