# Operator guide

## Before import

Use only recordings and logs you are authorized to handle. Keep the store in a private directory on a protected volume. An operator who can read the signing key can issue new dossiers. Back up the key separately. The loopback server prints a private URL. Keep it out of shared terminals and screenshots.

Survey the plane, verify dimensions, confirm the upstream direction and check a known time reference. New imports apply automatic masks unless the calibration or an explicit override chooses another profile. Add fixed and per-frame rectangles in original coordinates for known sensitive regions. Those masks apply before inference. Review every export for remaining identifiers, including descriptions and log content. Treat raw video, case directories and signing keys as private.

## Import and inspect

```sh
junction --store private ingest sample/camera.json west=sample/west.mkv east=sample/east.mkv --log sample/log.json
junction --store private inspect "$CASE"
junction --store private review "$CASE" action.json
junction --store private key trusted.key
junction --store private export "$CASE" shared.jr
junction --store private video "$CASE" west shared.mkv
junction verify shared.jr --key trusted.key
```

Set CASE to the 64-character ID returned by ingest or review. A correction creates a new ID. Keep the original when comparing changes. To check source provenance, append `--raw west=sample/west.mkv east=sample/east.mkv` to verify. This redecodes all private source frames. The public verifier alone establishes the signed redacted inventory and reconstructs the findings. It trusts the signing operator's source description.

In the browser, use Open case to choose a calibration and its named recordings. A frame reference jumps to the matching time. Step using the arrow buttons. Switch to the speed, lane, contact or signal timeline. Use Challenge or correct to record a reason and update the evidence. The alternative scenarios panel lists unknowns and corrections. Export downloads the dossier and public key. Compare the key fingerprint with a separately confirmed copy.

## Failure and recovery

| Condition | Action |
|---|---|
| video, pts or size | Inspect the camera export format, dimensions and presentation order. Preserve the original. |
| calibration or control | Recheck the survey for duplicate or collinear markers. Confirm the intrinsics and distortion convention. |
| privacy | Check every rectangle and frame index. Use a directory owned by the operator with permissions 0700. |
| budget | Split into separately calibrated excerpts. Record each new clock offset and preserve the original. |
| signature, raw, replay | Quarantine the disputed export. Check the independently supplied key and recording digests. |
| limited status | Inspect clock error, gaps, missed objects and uncertain footprints. Retain the unresolved result. |

Interrupted imports use temporary directories inside the store. The commit point is directory rename. Restart with the same inputs to deduplicate completed cases. After process termination, first confirm that no operator is writing, then inspect any abandoned temporary directories. Keep valid cases and unique evidence. For a stale browser session, reopen the exact case ID. For key loss, use the original external public key to verify previously exported dossiers.

## Resource limits

One local process, one request at a time. Up to 40 MB per video, four views, 120 seconds, 1200 frames and 100 million decoded pixels per view. Maximum image area 2,073,600 pixels. A dossier has a 160 MB image allowance and 16 MB JSON allowance. The default private store budget is 1 GB. Imports currently buffer whole files. Use short excerpts on a machine with adequate memory. Keep the process supervised. Stop the server with Ctrl-C.

The decoder runs in the operator process. Use trusted files and an isolated environment for outside recordings. The service does not provide remote multi-user access.
