# Junction Replay

A local studio for reconstructing traffic events from calibrated video. Scrub two cameras together, inspect uncertainty, compare signal evidence and export a signed review dossier.

The included demonstration uses generated vehicles and a fictional rule edition. The studio supports qualified human review. Liability, intent, penalties and legal fault require separate expert judgment.

## Quick start

Use Python 3.13 on macOS or Linux. The public release includes a wheel and matching demonstration recordings.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install junction_replay-0.2.0-py3-none-any.whl
junction demo --out sample
junction serve
```

Open the private loopback URL printed by the server. Scrub to 1.6 seconds. Both cameras lose sight of the signal at the crossing. **Camera only** shows unresolved. **With phase log** shows supported red entry. Click a frame ID to see its source. A challenge creates a new case. Press Ctrl-C to stop the studio.

To run from a source checkout, use `make bootstrap demo` and `.venv/bin/junction serve`. Bootstrap downloads and checks the three pinned models. The wheel bundles the models. Inference runs locally.

## Road users and privacy

New imports default to traffic detection and automatic masks. The studio recognizes cars, trucks, buses, motorcycles and bicycles. It blacks out detected faces and plates, plus whole people and vehicles to cover small identifiers. Review the masked frames before sharing. Select **Hide all pixels** for an opaque dossier when visual privacy matters more than footage.

```sh
junction ingest camera.json west=west.mp4 --detector traffic --privacy auto
junction video "$CASE" west masked.mkv
```

Use the returned case ID for CASE. The silent video export verifies the decoded pixels and millisecond timestamps. The studio also offers an MKV download for each view and a mask correction tool. See the [detector and privacy study](docs/vision.md).

## Check the evidence

```sh
junction verify sample/camera.jr --key sample/public.key
junction verify sample/log.jr --key sample/public.key --raw west=sample/west.mkv east=sample/east.mkv
```

Use an independently authenticated public key for real review. The second command also checks every decoded frame against the private source. For the downloadable demonstration, run the commands from the asset directory and omit the sample/ prefix.

[Recording contract](docs/contracts.md) · [Operator guide](docs/operations.md) · [Walkthroughs](docs/walkthroughs.md) · [Research methods](docs/research.md) · [Design records](docs/adr)

## Architecture

```mermaid
flowchart LR
    Video[Authorized video] --> Manual[PTS and operator masks]
    Manual --> Model[Local traffic and privacy models]
    Model --> Mask[Automatic masks]
    Model --> Proposals[Image boxes]
    Proposals --> Tracks
    Manual --> Mask
    Survey[Camera calibration] --> Plane[Ground projection]
    Mask --> Plane
    Mask --> Lamp[Signal crops]
    Plane --> Tracks[Camera-local tracks]
    Tracks --> Rules[Interval rules]
    Lamp --> Rules
    Log[Phase records] --> Rules
    Review[Review actions] --> Rules
    Rules --> Dossier[Signed dossier]
    Dossier --> Check[Independent checks and replay]
    Video --> Check
```

The CLI and browser share the replay engine. The store keeps the original recording private. The dossier carries masked frames, source digests, observations, decisions and correction history.

## Research scope

The lab detector uses paint colors and calibrated ground footprints. Traffic detections are image boxes. Trace the ground footprint to support speed, lane and entry measurements. A camera can miss objects, hidden phases and off-axis motion. A possible contact means overlapping measurement envelopes. A phase-to-entry time measures opportunity under stated assumptions.

The study covers 240 generated episodes with a separate control ledger. Blind signal intervals and oblique glare produced misses. The speed bounds are wide. See the release for per-episode data and the exact measured revision. Physical scene capture and field validation remain open.

## Reproduce

```sh
make bootstrap test
.venv/bin/python -m playwright install chromium
make browser
make acceptance
make verify
make vision
make verify-vision
```

The browser test uses installed Chrome on macOS when available. The full campaign regenerates video and recalculates each event. The release workflow stages a preview from a clean version tag and checks the wheel in a fresh environment.
