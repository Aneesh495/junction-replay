# Research protocol

The controlled generator uses metres. Its cars are 4 by 1.8 m. Two views use different projections and offset clocks. The 640 by 384 demonstration places ground survey marks over a 19 by 10 m reference rectangle. Independent visual marks on three frames per camera supply the comparison in research/annotations.json. The measurements include actual pixel rounding and lens warping in the rendered images. No physical captures or external datasets are included.

The study fixes a 10 × 2 × 3 × 4 grid before measurement. The factors are incident type, axial or oblique setup, clear, glare or blind visibility, and seed. Pilot examples used seed 0. The held-out seeds are 10 through 13. Each trial renders a full FFV1 recording and supplies a separate trajectory and phase ledger. A transparent linear tracker uses the last two reliable observations. The baseline holds the latest position. Both forecast one frame ahead on the same triples. There is no fitting step or external training set.

The eight target labels use one vote per episode. The neutral green and normal-lane controls contribute negatives. F1 uses 2TP/(2TP+FP+FN). False alarm rate uses FP/(FP+TN). Abstention on a positive counts as a miss. Reported interval calibration is empirical inclusion and width, with center error in the same units. Speed truth uses displacement over the exact sample pair. The qualifying footprint count excludes missed and unreliable observations. Shape confidence measures conformity to the nominal vehicle dimensions. It has no probability interpretation.

Use `make acceptance` on a clean revision, then `make verify`. Each trial signs a dossier with a temporary key, verifies the redacted frame sequence, then checks the original recording. Verification regenerates all 240 episodes and checks media, annotations, reconstructed report hashes and metrics. Record the platform and use the same decoder and dependency versions. The study keeps raw per-episode observations. Run a new study after changing source. The generated scene and generated truths share a model, so calibration can be optimistic.

The first measured study at 6f09c4b had 165 true positives, 27 misses, zero false positives and 1,728 true negatives. The 24 missed signal cases occurred during blind intervals. Three unusual-lane cases failed under oblique glare. The mean speed width was 5.78 m/s. Read the release study for the tagged measurements. The renderer now uses deterministic Matroska identifiers to compare hidden scenarios byte for byte.

Missing views, clock drift, reflections, camera motion, glare beyond the simulated levels, nonplanar roads, partial objects and similar paint can invalidate measurements. The rule checks assume the camera sees the correct signal group and the vehicle remains within the declared model. Continuous behavior between samples remains an assumption. Use controlled, consented low-speed work with measured markers for further validation. Keep all simulated contacts inert.

## Portability

The first release candidate produced identical video bytes, reference annotations and decisions on Linux and macOS. Small CPU-dependent differences in the inferred geometry caused strict replay to reject the Linux dossier on macOS. The current version rounds the lower and upper spatial bounds outward to a nanometre grid with a small guard band. It records residuals and headings to nine decimal places. These digits serve reproducibility and give no guarantee of physical accuracy. The verifier still compares entire reports exactly.

The second candidate passed paired replay on both platforms. The 120 oblique reports still had different hashes despite identical measurements, truth, video and event labels. The renderer now stores generated marker pixels at nine decimal places before fitting. Imported survey values retain the original input precision. The clear-light test also exposed extra signal references in the vehicle bracket. Each entry now carries a dedicated bracket and a combined reference list.

## References

The fictional rules are pinned in junction/rules.py. The following references informed data representation and scope.

- [FHWA MUTCD 11th edition with Revision 1, Part 4](https://mutcd.fhwa.dot.gov/pdfs/11th_Editionr1/part4r1.pdf)
- [NHTSA Model Minimum Uniform Crash Criteria, sixth edition](https://www.nhtsa.gov/traffic-records/model-minimum-uniform-crash-criteria)
- [AI City Challenge 2026](https://www.aicitychallenge.org/)

The reconstruction campaign uses only generated data. The separate [vision study](vision.md) uses licensed public photos. The referenced work on [Convect](https://github.com/Aneesh495/convect/blob/76e6351e494ec806f284e9deaf0bd4b9656ebca1/README.md) concerns spatial streams. [Pelorus](https://github.com/Aneesh495/pelorus/blob/519066f4bdd11c52e7c761594b47b2b2fb781a74/README.md) estimates geometry. [Crossing Atlas](https://github.com/Aneesh495/crossing-atlas/blob/467abce0c14ffaffae156c99c8c437fc159dd1fa/README.md) models arcade traffic. Junction Replay starts from recorded pixels and bounded clocks.
