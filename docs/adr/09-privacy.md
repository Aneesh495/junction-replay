# Mask pixels before classification

An export-only blur would let private pixels affect derived observations. Apply fixed and frame-specific masks before lamp reading or tracking.

Masks require operator coverage. Raw recordings stay in a separate private directory.

Inspect exported pixels for the masked lamp and moving region. See the [implementation](../../junction/detect.py) and [diagram](../diagrams/09-privacy.svg).
