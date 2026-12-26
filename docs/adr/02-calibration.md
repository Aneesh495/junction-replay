# Fit the road after lens correction

Mapping raw pixels directly with a homography confounds radial distortion with perspective. Undistort both markers and frames, then fit a single plane.

A planar model excludes changing grades and ignores above-ground parallax. The reference hull identifies extrapolation.

Compare the five marked survey references in each camera. See the [implementation](../../junction/geometry.py) and [diagram](../diagrams/02-calibration.svg).
