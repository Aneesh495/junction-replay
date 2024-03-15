# Mask pixels before classification

An export-only blur would let private pixels affect derived observations. Apply fixed and frame-specific masks before lamp reading or tracking.

Local models propose additional masks. Cover whole vehicles and people to guard against small missed plates and faces. A one-frame look-ahead protects against brief dropouts. Raw recordings stay in a separate private directory. Opaque mode removes all pixels.

Inspect exported pixels for the masked lamp and moving region. See the [implementation](../../junction/privacy.py) and [diagram](../diagrams/09-privacy.svg).
