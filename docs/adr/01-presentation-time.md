# Keep rational presentation timestamps

Decoding frame number divided by nominal FPS drifts on variable-rate recordings. Normalize first PTS to zero, add the surveyed offset and retain the original numerator and time base.

Reject missing or non-increasing timestamps. A slow camera can still create an unresolved gap.

Decode the variable-rate paired example and inspect the first six timestamps. See the [implementation](../../junction/media.py) and [diagram](../diagrams/01-presentation-time.svg).
