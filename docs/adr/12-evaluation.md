# Freeze a full episode split

Counting frames overweights long incidents. Score one label per episode and measure interval coverage separately. Use the same triples for linear and last-position forecasts.

The synthetic study shares a scene model with the truth generator. Its calibration cannot establish field performance.

Recompute the split hash, all episode rows and the stratified confusion tables. See the [implementation](../../research/campaign.py) and [diagram](../diagrams/12-evaluation.svg).
