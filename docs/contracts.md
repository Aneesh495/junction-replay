# Recording contract

The input is one UTF-8 JSON file with `version: 1` and a `cameras` array. Use one to four camera names with a leading ASCII letter and up to 23 additional letters, numerals or underscores. Each name selects a video. The demonstration writes a working pair of inputs. Numbers must be finite. Unknown keys, repeated keys and malformed arrays fail validation.

| Camera field | Meaning |
|---|---|
| size | Original width and height in pixels, 64 to 1920 each. The decoded frame must match. |
| intrinsics | Three rows of a pinhole matrix with focal lengths, principal point and final row [0,0,1]. |
| distortion | OpenCV k1, k2, p1, p2, k3. Use five zeros for an already corrected image. |
| control | Four to 64 rows [u, v, x, y]. Original pixel location and corresponding metres on a flat surface. Spread markers around the area you will measure. |
| pixel_error, survey_m | Pixel localization bound and survey allowance. The largest fitted residual is added to the pixel allowance. |
| offset_s, clock_error_s | Common time of the first decoded frame and symmetric timing allowance. |
| signal | Original pixel rectangle over a vertical red, amber, green stack. Use null for an unavailable lamp. |
| masks | Fixed list of original pixel rectangles [x, y, width, height] to black out. |
| frame_masks | Optional mapping from zero-based frame index strings to extra rectangles, for moving sensitive regions. |
| mode | Traffic for new imports by default. Paint for the controlled lab. Manual starts with zero objects. |
| privacy | Auto for new imports by default. Opaque hides every pixel. Manual uses operator masks only and is incompatible with traffic. |
| control_type | Optional signal (default) or stop. All views must describe the same approach. |

Use a shared coordinate system with positive x in the approach direction. The leading edge is maximum x. The stop bar is at x=0. A lane centered on y=0 is flagged for review under the fictional lab convention. The footprint is a ground projection. A roof contour in a pitched image usually needs a height correction before it can represent a ground footprint.

A v1 dossier without explicit profiles retains the original paint and manual-mask behavior. The CLI and studio write the choices into new imports. The supplied demo explicitly selects paint and manual masks. Traffic reports include each model digest, frame detections and derived masks. Image rectangles are measured in source pixels. Their dewarped outlines remain proposals until a reviewer supplies ground footprints.

## Clock and phase records

Use `{"version":1,"synchronized":true,"error_s":0.015,"phases":[{"start":1.2,"end":4,"color":"red"}]}`. Supply the complete authorized history. Rows must be ordered and disjoint. Gaps and uncertainty around edges leave time unresolved. An unsynchronized log is retained as context. Verify the clock alignment externally. The flag records an operator assertion.

Presentation time is (PTS minus first PTS) multiplied by the frame time base, plus offset. Source timestamps and rational bases remain in the dossier. Intervals use seconds. An uncertain entry can span several frames. A camera run requires consecutive visible samples, a maximum gap of 0.24 seconds and complete coverage of the crossing interval. A synchronized log takes precedence. A log gap blocks camera fallback. Conflicts remain visible.

## Harbor Lab 2026-01-01/v1

These fictional definitions apply to one straight approach. Stop control requires one second in the five metres before the bar. The x-displacement envelope over a candidate span must fit within 0.5 m/s times elapsed time. Short slow segments can trigger rolling stop. Missed halt requires full zone observation and no plausible halt. Partial coverage yields unresolved. The speed events measure planar displacement between samples. The dwell test uses longitudinal envelope and assumes monotone approach. A possible contact means bounding footprints overlap. Driver reaction windows measure elapsed time from logged red onset to entry.

## Review

A challenge records a reason against the selected frame. A signal correction changes the observation and preserves the action. Object actions use dewarped coordinates. Replace and remove require a zero-based object index. Add and replace require a label and a convex polygon. The CLI accepts an action or an ordered array of actions. An invalid action rejects the entire revision. Keep the same label on consecutive manual measurements to associate a vehicle. A case accepts up to 256 actions. Example actions follow.

```json
{"kind":"signal","color":"unknown","frame":"west:16","reason":"Lamp obscured"}
```

```json
{"kind":"add","label":"vehicle1","frame":"west:16","polygon":[[245,153],[342,153],[342,189],[245,189]],"reason":"Ground footprint traced from visible road marks"}
```

To add a blackout, use the two-corner mask tool or submit `{"kind":"mask","frame":"west:16","rect":[300,150,50,50],"reason":"Missed private region"}`. This creates a new case, adds a sensor-space mask and reruns analysis from the original private source. Earlier exports still contain their previous pixels.

Reference strings are camera name plus frame index, or log plus row index. Track IDs are camera-local. An entry's bracket names the ordered vehicle observations used for its geometry. Its refs include those observations and any additional signal evidence. Each report includes status flags, calibration, rules, log, views, paired frames, review and events. The archive signs the canonical JSON including the SHA-256 inventory of every redacted PNG, the source video digests and review actions. Trust the verification key through an independent channel.
