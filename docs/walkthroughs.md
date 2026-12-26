# Four paths through a case

## Follow a frame

Start at [decode](../junction/media.py). A variable-rate FFV1 stream carries integer PTS values and a rational base. The first presentation timestamp establishes local zero. [Inspect](../junction/detect.py) applies the privacy mask in original coordinates and reads the signal. [Ground](../junction/geometry.py) dewarps the image and maps the footprint vertices to metres. The first video uses the axial camera. The second uses a tilted plane with radial distortion and a 40 ms clock offset.

## Explain a red entry

[Association](../junction/tracking.py) gates the previous track prediction against each new detection. [Entries](../junction/rules.py) finds a reliable before and after bracket and computes an interval. [Signal resolution](../junction/signal.py) looks for continuous coverage. The demonstration hides both signals around the crossing. A phase log changes the verdict while leaving the observations byte-identical. [The paired audit](../research/paired.py) checks the actual CLI results against the two sealed reports.

## Revisit a claim

The [browser](../junction/web/app.js) sends a reason and frame reference to the [loopback service](../junction/server.py). The [store](../junction/store.py) verifies the original before loading its source. [Review](../junction/review.py) reapplies the entire action list. [Replay](../junction/replay.py) reconstructs all tracks and dependent events. A new immutable case appears with the changed measurements. Reopen the original ID to compare.

## Audit an export

[Evidence](../junction/evidence.py) checks the signature, member inventory and redacted pixels. [The independent checker](../junction/oracle.py) evaluates PTS, camera ownership and signal coverage. Reconstruction repeats the domain logic on the signed frame sequence. Pass the original footage to verify every pixel against its private source. [Re-signed negative controls](../tests/test_evidence.py) exercise failures after ordinary hashes and signatures are recomputed.
