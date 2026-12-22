# Archived — Phase 3A first evaluation (original alarm policy, 5-min calibration)

- Model `ef8c3ad355a3`: trained on `sim_train_normal` (20 min), calibrated on `sim_val_normal` (5 min).
  Weights copied to `models/testbed/archive/sim_ef8c3ad355a3.joblib` (git-ignored).
- Evaluation sessions `sim_eval_01..03`, recorded with this model running live and the **original**
  alarm policy (any Isolation Forest alert -> red; any rule/z-score alert -> yellow).
- `sim_eval_03` contains 1 window (of 2,184) affected by the ticker early-wake bug (fixed afterwards);
  it is kept here only for transparency and is excluded from all later results.
- Superseded by the frozen hybrid policy and 20-min calibration (see docs/methodology.md §B.10).
  These numbers are preserved, not deleted, and are reported as the first-iteration result.
