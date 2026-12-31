# Sector surrogate v3

[Evaluation](artifacts/eval_report.json) · [Geographic stress](artifacts/loco_report.json)

LightGBM predicts simulation outputs for home and industrial designs across eleven weather anchors. The target is annual INR savings under assumed hardware, load, outage and tariff inputs. Quantiles 10, 50 and 90 receive a held-out conformal interval correction. See src/04_build_dataset.py and src/05_train_surrogate.py for features, sampling and other targets. A city-stratified 70/15/15 split with seed 42 shares locations across partitions. Nominal 80% marginal coverage assumes exchangeability. The grid cannot estimate real-world coverage, comfort, campus demand or new-site accuracy. Keep Gandhinagar out of surrogate evaluation. Use only trusted serialized bundles.
