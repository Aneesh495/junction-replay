# Keep camera-local associations

A nearest-neighbor match can silently switch two similar cars. Use linear extrapolation and a gated graph. Only an isolated one-to-one match extends a track.

Ambiguity creates fresh IDs. A gap remains explicitly uncertain even after a match.

Bring two same-color predictions within range of one detection. See the [implementation](../../junction/tracking.py) and [diagram](../diagrams/05-identity.svg).
