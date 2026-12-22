# Smoke run v1 — superseded S2 definition (kept for transparency)

- Full dataset (309 files), 100k-row sample, seed 42 — same sample as `../smoke/`.
- **S2 here is strictly file-disjoint**: classes with fewer than 3 source files stayed in train only, so
  S2 val/test contained only BENIGN plus window-100 classes (DDoS/DoS/Mirai, 16 attack labels).
  Every window-10 attack class (Web, Recon, BruteForce, Spoofing) was absent from S2 val/test
  (see `capture_coverage.csv`).
- Result: S2 scores (~0.99 macro-F1) looked *higher* than S1 (~0.88–0.90). That reflects the easier
  class mix, not better generalisation, and is why S2 was redefined as "capture-aware" (file-disjoint
  for classes with >= 3 files, contiguous capture blocks otherwise) before the final run.
- Not a reported result.
