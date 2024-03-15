# Vehicle and privacy study

## Models

The offline wheel bundles [YOLOX-S](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/object_detection_yolox) for road users, [YuNet](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet) for faces and [Tinylens D-FINE](https://huggingface.co/tinylens/license-plate-detector-small/tree/1b6f82f3be16c1fa1214576807721202275357e7) for plates. The model manifest pins the source revision, exact length and SHA-256 of each file. See junction/models for licenses and the plate model card. These are pretrained models. The project implements the detection pipeline, association, redaction, review and evidence checks.

A calibrated traffic image box is a proposal. A roof or windshield can project far away from the road contact point. Traffic mode marks these observations unreliable for motion and entry rules. Replace the box with a measured ground polygon to promote an observation. Keep the class label consistent across frames. The paint detector still supports the generated lab scenes.

## Privacy profiles

Auto applies operator rectangles before inference. It blacks out faces and plates with a 35% margin and detected people and vehicles with a 10% margin. The larger regions cover small plates and occupants. A previous or next frame within 240 ms provides a wider mask to cover brief misses. Pixels are replaced before presentation, dewarping and export. Masking can hide a signal. Hidden signals are unknown. The model outputs contain no recognition or plate text.

A missed person, distant plate, reflection or partial object can remain visible. Inspect all frames before sharing. Use a mask correction to cover a missed region or select opaque to hide every pixel. Opaque still carries the signed detection geometry. Manual applies only operator masks.

The verifier checks exact model identities, the mask plan and every masked pixel. Public replay uses the signed detection inventory because the original objects are hidden. With private footage supplied, verification independently reruns the models. A valid signature cannot establish that an unmarked person is absent. The MKV export decodes every generated frame again and compares pixels and time to the signed dossier. Its millisecond timestamps are relative to the first presentation time. It carries no audio.

## Reproduction

Run `make vision` and `make verify-vision` from a clean checkout after bootstrap. The study fetches the seven sources listed with attribution, licenses, hashes and target coordinates in [photo_labels.json](../research/photo_labels.json). An optional second argument to `python -m research.vision_study OUTPUT INPUT_DIRECTORY` uses local copies named by the photo keys and their original extensions. The release includes aggregate and per-image statistics, plus a fully opaque sample dossier. It contains no original photos.

The target list covers prominent vehicles and selected sensitive regions. Some photo examples were inspected during development. The study uses seven public stills and 21 generated frames, with 0 field recordings. The scripted pan offsets are 0, 4 and 9 pixels. A vehicle match requires the correct class and at least 0.5 intersection over union in the first frame. Extra unlabeled detections are unscored. The paint baseline uses the same images and threshold. It only needs an overlapping box. Privacy counts use all three frames. A direct match requires a face or plate prediction. Full coverage requires every pixel in the annotated rectangle to be zero on export, including wider fallback masks.

The initial local run matched 24 of 24 marked vehicles, including a bicycle and a motorcycle. The paint baseline matched none. Dedicated detectors matched 19 of 48 marked face and plate instances. The wider masks covered all 48. Doubling the face input resolution left direct matches unchanged. These small selected samples cannot estimate field precision or guarantee anonymity. Night scenes, fast motion, tiny objects and weather remain open.
