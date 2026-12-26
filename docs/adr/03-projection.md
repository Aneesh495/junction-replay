# Carry a bounded pixel box

A single mapped center discards localization error. Project four corners per point and expand by the survey budget.

The method assumes fixed calibration coefficients. A denominator crossing the horizon invalidates the whole estimate.

Reject collinear markers and confirm bounds on a rectangle. See the [implementation](../../junction/geometry.py) and [diagram](../diagrams/03-projection.svg).
