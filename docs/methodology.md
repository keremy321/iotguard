# Methodology

## Experiment A — Offline binary intrusion detection on CICIoT2023

### A.1 Data
- **Source:** CICIoT2023 (Neto et al., 2023), revised CSV release with **39 features**. Each row aggregates a
  window of packets: features are averages, proportions or window-level totals.
- **Used files:** the 309 per-pcap CSV files (`CSV/CSV/<class>/<capture>.pcap.csv`). They carry no label
  column. The label is the class folder (34 classes: 1 benign + 33 attacks; 8 categories). Using
  per-pcap files instead of the shuffled `MERGED_CSV` files preserves each row's **source capture
  file**, which makes a capture-aware evaluation possible (S2 below).
- **Provenance:** pinned Hugging Face mirror, hash-verified; see [data_provenance.md](data_provenance.md).

### A.2 Label encoding and metrics
- `y = 0` for `BENIGN`, `y = 1` for any attack. **Attack is the positive class.**
- Reported metrics: accuracy, attack precision/recall/F1, benign precision/recall/F1, **macro-F1 (primary
  metric)**, balanced accuracy, ROC-AUC, **FPR = FP / (FP + TN)** (benign windows flagged as attack),
  FNR, confusion matrix, training time of the selected configuration, and inference time (median of 5
  runs, ms per 1,000 rows).
- Accuracy is reported but not used for conclusions: attacks are ~97% of the data, so the majority
  Dummy classifier already reaches ~97% accuracy, with FPR = 1.

### A.3 Sampling → cleaning → deduplication → splitting
Order is fixed: **sample → clean → deduplicate → split**. No class-based resampling anywhere.

0. **Parsing.** Malformed lines with the wrong number of fields (4 truncated lines in the whole release)
   are skipped and listed in `prepare_report.json`.
1. **Sampling** (`prepare`). Every row of every file is kept independently with the same probability
   `p = target_rows / total_rows`. RNGs are seeded per file from (seed 42, CRC32 of the file path). There
   are no per-label quotas, so the sample's class distribution approximates the full release.
   Profiles: `smoke` ≈ 100k rows (pipeline validation) and `final` ≈ 1M rows (reported results).
   Results are kept separately under `results/offline/`: `trial_partial_download/` (debug run on
   9 classes), `smoke_v1_S2_file_only/` (superseded S2 definition), `smoke/` and `final/`.
2. **Cleaning** (`dedup`). ±inf becomes NaN, and rows with NaN are dropped (counts reported; the run
   aborts if more than 1% of rows would be dropped). Features are cast to float32, the precision the
   tree models use internally.
3. **Deduplication on the feature vector, independently of the label.** Identical 39-feature vectors
   form a group (64-bit hash, verified exactly):
   - groups with more than one distinct 34-class label (**conflicting labels**): all rows removed;
   - consistent groups: the first occurrence is kept.

   In both the smoke and final samples almost all conflicting groups pair DDoS and DoS variants of the
   same flood (e.g. `DDOS-TCP_FLOOD | DOS-TCP_FLOOD`, `DDOS-SYNONYMOUSIP_FLOOD | DDOS-SYN_FLOOD`). These
   windows are identical and differ only in the number of attacking machines. Very few groups conflict
   at the binary level (final: 22 groups, 131 rows, e.g. `BENIGN | MITM-ARPSPOOFING`). The rule was fixed before testing and is applied as specified.
   For the binary task it removes some attack rows that are not ambiguous; for any 34-class follow-up
   it shows that single windows cannot separate DDoS from DoS floods.

   Afterwards every feature vector is unique, so **identical vectors cannot appear in two splits**. An
   assertion re-checks this per split scheme.
4. **Splitting** (`split`). Two schemes, both 70/15/15 with seed 42 and saved to disk, so every model
   uses identical splits:
   - **S1_random** — stratified on the 34-class label. Comparable with most published work, but adjacent
     windows of the same capture can land in different splits.
   - **S2_capture** — a **hybrid capture-aware split**, *not* a fully capture-disjoint split (decided
     before the final run, from class coverage, not test scores):
     - classes with ≥3 source files (benign: 4 files; 16 DDoS/DoS/Mirai labels): whole files are
       shuffled (seeded) and assigned to val (≥1), test (≥1) and train → **file-disjoint**;
     - classes with <3 files (17 labels: all Web, Recon, BruteForce, Spoofing classes plus
       DDOS-HTTP_FLOOD, DDOS-SLOWLORIS, DOS-HTTP_FLOOD): each capture file is cut into contiguous
       row blocks in capture order (first 70 % → train, next 15 % → val, last 15 % → test) →
       **temporal-block-disjoint within the same capture**.

     The first smoke run used file-disjoint splitting only and left those 17 classes in train only. S2
     val/test then contained just benign plus window-100 attacks, so S2 *looked* easier than S1 (kept in
     `results/offline/smoke_v1_S2_file_only/`). Per-class method, files and rows per split:
     `capture_coverage.csv`. S2 class proportions differ from S1 and are reported per split
     (`split_distribution.csv`). Per-label test results (`per_label_test.csv`) allow class-by-class
     comparison of S1 and S2.
5. **Near-duplicate diagnostic** (report only): the share of val/test rows whose feature vector, rounded
   to 3 significant figures, also occurs in train. Deduplication removes only *exact* duplicates, so
   this overlap **remains** in the final splits: 43.0 % / 42.6 % of val/test rows in S1 and
   38.9 % / 39.6 % in S2 (§A.7). Separating S1 and S2 reduces it only slightly.

### A.4 Shortcut audit and feature-set ablation (defined before any test evaluation)
In CICIoT2023, the packet-window size depends on the class: 10 packets for benign and most attacks,
100 for DDoS/DoS/Mirai (paper, Section 4). Features that are **window-level totals or counts** therefore
encode the window size, and through it the label, rather than traffic behaviour.

- `F0_full`: all 39 features.
- `F1_no_window_count`: F0 minus the features that README.pdf defines as window totals or counts:
  `Number` (packets in the window), `Tot sum` (total packet length in the window), and `ack_count`,
  `syn_count`, `fin_count`, `rst_count` (flag counts). This list was fixed in `configs/offline.toml`
  from the feature definitions alone, before any experiment ran. (The plan named `Number`/`Weight`;
  `Weight` does not exist in the 39-feature release, so the a-priori list follows the README
  definitions.)
- `F2_no_shortcuts`: F1 minus every feature whose **single-feature depth-3 decision tree** reaches
  validation macro-F1 ≥ 0.95. Trees are trained on train and scored on validation only. Membership is
  computed per split scheme and frozen in `feature_sets.json` before `train_eval` runs; `train_eval`
  records the file's SHA-256.

All models are evaluated on all three feature sets. No feature set or model is chosen by test
performance.

**What the ablation does not show.** Removing the window-count features and testing single features
only addresses *known* and *single-feature* shortcuts. It does not exclude shortcut learning in
general: combinations of features can still encode capture- or lab-specific artefacts (for example
protocol mix or packet sizes of a particular attack tool), and the remaining near-duplicate overlap
(§A.3 step 5) means part of the test set closely resembles training data. The results therefore show
that the models do not *depend on the window-count features*, not that they learned only
attack-relevant behaviour.

**Why the partial-download trial showed a much stronger single-feature result.** In the debugging
trial (`results/offline/trial_partial_download/`), `Number` alone reached val macro-F1 **0.996**;
in the final run it reaches only **0.812** (S1). The trial contained only the 9 classes downloaded
first: benign (window size 10) and almost exclusively window-100 DDoS floods. Its S1 validation split
had 444 benign rows and only 6 attack rows with window size 10, so "window size 10 → benign"
separated the classes almost perfectly. In the full release 14 attack classes (all Recon, Web,
BruteForce and Spoofing classes) also use 10-packet windows. The final S1 validation split has 3,849
such attack rows next to 3,505 benign rows, so `Number` can no longer separate benign from attack
traffic. The trial's score was an artefact of incomplete class coverage, not of the feature.

### A.5 Models, selection and evaluation
- Models: Dummy (most frequent), Decision Tree, Random Forest (200 trees), XGBoost (300 rounds, `hist`,
  CPU). Seed 42, 16 threads for RF/XGBoost.
- Imbalance handling without resampling: DT/RF use `class_weight="balanced"`; XGBoost uses
  `scale_pos_weight = n_benign_train / n_attack_train` (< 1, because the positive class is the
  majority). The value is computed from the actual training split and logged in `run_info.json`.
- Hyperparameters: a small fixed grid per model (≤ 6 configurations, listed in the config), selected by
  **validation macro-F1** separately for every split scheme × feature set. The selected fitted model is
  evaluated **once** on the test split.

### A.6 Limitations
- **Capture-level leakage in S1.** S1 places neighbouring windows of the same capture in train and
  test.
- **What S2 does and does not guarantee.** S2 is a **hybrid** split: file-disjoint for 17 labels,
  but only time-block-disjoint *within the same capture* for the other 17. It is not a fully
  capture-disjoint split. It is **not** disjoint in devices, attacker machines, victims or network: all captures come
  from the same laboratory topology (105 devices), and different pcap files of one attack were probably
  recorded in the same session by the same tools. S2 therefore measures generalisation to *unseen
  recordings from the same environment*, not to new devices or networks.
- **Block-split classes** (17 labels with <3 files): train and test come from different time segments of
  the *same* capture, which is weaker than file disjointness. Windows at block boundaries are
  neighbours, but with ~2 % row sampling only a handful of boundary rows are affected.
- **Few benign captures.** Only 4 benign files exist, so S2 uses 2 for training and 1 each for
  validation and test. Benign FPR in S2 therefore reflects a single unseen benign capture.
- **Remaining near-duplicate overlap.** 39–43 % of val/test rows have a training row with the same
  feature vector at 3 significant figures (S1 0.430 / 0.426, S2 0.389 / 0.396 for val / test).
  Scores are therefore likely optimistic for traffic that differs more from the training captures.
- **Window size is a label proxy.** `Number` equals 10 for all 15 window-10 classes and 100 for all 19
  window-100 classes (`source_verification.json`). F1/F2 remove it and the other window-count features,
  but this does not rule out other, multi-feature shortcuts (§A.4).
- **Revised 39-feature release.** Results aren't directly comparable to papers using the original
  46-feature CSVs.
- **Laboratory data.** CICIoT2023 was generated in a lab topology; performance on other networks isn't
  established by these experiments.

### A.7 Results (final profile, `results/offline/final/`)
All numbers come from the files in `results/offline/final/`. Running the full pipeline a second time
(`--from prepare`) gave identical `metrics.csv`, `grid_results.csv`, `per_label_test.csv` (timing columns
excepted), `confusion_matrices.json` and `feature_sets.json`. Peak memory: 2.2 GB.

**Data after each step**

| Step | Rows | Notes |
|---|---|---|
| Sampled (p = 0.021437 of 46,649,056) | 1,000,862 | benign 23,406 (2.34 %) |
| After cleaning | 1,000,842 | 20 rows with `inf` in `Rate` dropped |
| Duplicates | — | 402,665 rows in 95,869 groups of identical vectors (306,796 redundant copies) |
| Conflicting-label groups removed | −172,448 rows | 32,215 groups, almost all DDoS↔DoS / SYN-flood variants of the same flood; 22 groups (131 rows) conflict at the binary level (e.g. `BENIGN \| MITM-ARPSPOOFING`) |
| **Unique, used for splitting** | **661,831** | benign 23,365 (3.53 %), attack 638,466 |

**Splits** (all 34 labels present in train, val and test for both schemes; exact cross-split overlap = 0)

| Scheme | train / val / test rows | benign share train / val / test | near-duplicate share val / test |
|---|---|---|---|
| S1_random | 463,281 / 99,275 / 99,275 | 3.53 % / 3.53 % / 3.53 % | 0.430 / 0.426 |
| S2_capture (hybrid) | 457,784 / 102,875 / 101,172 | 2.28 % / 6.46 % / 6.21 % | 0.389 / 0.396 |

In S2, benign comes from 2 / 1 / 1 capture files (10,435 / 6,643 / 6,287 rows). The 8-category shares
of S1 stay within 0.053 of the paper's Table 3 proportions; S2 within 0.10 (`split_report.json`).
`scale_pos_weight`: 0.03659 (S1), 0.02333 (S2).

**Shortcut audit.** The strongest single feature is `Number` (val macro-F1 0.812 in S1, 0.876 in S2),
below the 0.95 threshold. No other feature reaches it, so **F2 = F1** (33 features) in both schemes and
F2 results repeat F1.

**Test results** (selected on validation, evaluated once; full table: `metrics_table.md`)

| Scheme | Features | Model | macro-F1 | FPR | FNR | ROC-AUC | fit s | ms / 1k rows |
|---|---|---|---|---|---|---|---|---|
| S1 | F0 (39) | Dummy | 0.491 | 1.000 | 0.000 | 0.500 | — | — |
| S1 | F0 (39) | DT | 0.895 | 0.030 | 0.017 | 0.981 | 0.6 | 0.03 |
| S1 | F0 (39) | RF | **0.916** | 0.066 | 0.011 | 0.997 | 5.8 | 0.94 |
| S1 | F0 (39) | XGB | 0.908 | 0.033 | 0.014 | 0.997 | 4.7 | 0.69 |
| S1 | F1 (33) | DT | 0.889 | 0.035 | 0.018 | 0.979 | 1.8 | 0.03 |
| S1 | F1 (33) | RF | **0.914** | 0.074 | 0.011 | 0.997 | 15.9 | 1.30 |
| S1 | F1 (33) | XGB | 0.908 | 0.032 | 0.014 | 0.997 | 4.4 | 0.82 |
| S2 | F0 (39) | Dummy | 0.484 | 1.000 | 0.000 | 0.500 | — | — |
| S2 | F0 (39) | DT | 0.925 | 0.034 | 0.018 | 0.979 | 0.6 | 0.03 |
| S2 | F0 (39) | RF | **0.937** | 0.069 | 0.012 | 0.996 | 5.9 | 1.22 |
| S2 | F0 (39) | XGB | 0.932 | 0.023 | 0.017 | 0.997 | 4.5 | 0.95 |
| S2 | F1 (33) | DT | 0.924 | 0.032 | 0.019 | 0.979 | 1.9 | 0.05 |
| S2 | F1 (33) | RF | **0.937** | 0.070 | 0.012 | 0.996 | 6.3 | 1.14 |
| S2 | F1 (33) | XGB | 0.932 | 0.025 | 0.017 | 0.996 | 4.4 | 0.97 |

Timing: one run on the machine described in the README; it varies between runs and is indicative only.

**Per category** (F1 features; share of test rows classified correctly: TNR for benign, detection rate
for attack categories; `per_label_test.csv`)

| Category (test n S1 / S2) | S1 DT / RF / XGB | S2 DT / RF / XGB |
|---|---|---|
| Benign (3,505 / 6,287) | 0.965 / 0.926 / 0.968 | 0.968 / 0.930 / 0.975 |
| DDoS, DoS, Mirai (~92k / ~91k) | 0.999–1.000 | 0.999–1.000 |
| Spoofing (1,497 / 1,504) | 0.787 / 0.866 / 0.814 | 0.787 / 0.874 / 0.803 |
| Recon (2,228 / 2,282) | 0.446 / 0.657 / 0.559 | 0.407 / 0.612 / 0.462 |
| Web (81 / 84) | 0.333 / 0.654 / 0.469 | 0.440 / 0.690 / 0.429 |
| BruteForce (42 / 41) | 0.238 / 0.595 / 0.381 | 0.341 / 0.707 / 0.366 |

**Interpretation**
- **Accuracy is not informative here:** the Dummy classifier reaches 96.5 % (S1) accuracy with FPR = 1.
  All trained models are around 98–99 %.
- **Volumetric attacks (DDoS, DoS, Mirai) are almost perfectly separated; low-rate attacks are not.**
  Recon, Web and BruteForce are detected only 24–71 % of the time, and the Web and BruteForce estimates
  rest on fewer than 100 test rows each.
- **Trade-off between models:** RF has the highest macro-F1 and the best detection of low-rate attacks,
  but about twice the FPR of DT/XGB (≈7 % vs. 2–3 % of benign windows flagged). XGB has the lowest FPR.
  No single model is best on both.
- **Removing the window-count features (F0 → F1) changes macro-F1 by ≤ 0.006.** The models don't depend
  on the window-size proxy for the binary task. This does not show that no other shortcut exists
  (§A.4).
- **S2 scores higher than S1 in macro-F1, but this is not evidence of better generalisation.** Per-category
  rates are similar in S1 and S2. The higher macro-F1 comes from the larger benign share in S2 val/test
  (6.2–6.5 % vs. 3.5 %), which raises benign F1. Comparisons across schemes should use the per-category
  table, not macro-F1.
- **Comparison with the paper** (RF binary accuracy 0.9968, random 80/20 split, 46 features, no
  deduplication): not like-for-like. Our numbers use the 39-feature release, remove duplicates and
  conflicting rows, and report macro-F1.

---

## Experiment B — MQTT testbed (Phase 2 software pipeline, Phase 3A detection and alarm)

### B.1 Scope
Application-layer **behavioural monitoring at an MQTT subscriber**. The monitor sees only PUBLISH messages
delivered by the broker: topic, payload and its own receive time. It does not see packets, TCP
connections, client identities or other protocols, so this is **not** packet-level intrusion detection.
Device attribution trusts the topic (`iotguard/dev/<device>/...`); topic spoofing is out of scope.
Experiment A does not validate this experiment.

### B.2 Data collection
- Broker: Mosquitto 2.0.22, MQTT 3.1.1, QoS 0. Development broker bound to 127.0.0.1 only.
- Monitor (`iotguard.testbed.monitor`): subscribes to `#`. Each message is timestamped with the
  monitor's clock (one clock for all devices) and stored in SQLite (`messages`). Messages on
  `iotguard/control/#` are parsed into `ground_truth` (scenario start/end). Control and alarm topics are
  **excluded from features** (unit-tested).
- Simulated devices (`iotguard.testbed.simulator`): `sim01..sim03`, telemetry every 1.0 s ± 0.1 s
  (uniform jitter, JSON with temperature/humidity random walk, RSSI, uptime), and a status message every
  ~30 s. A session is first built as a deterministic plan from (seed 42, CRC32 of the session name), then
  replayed in real time. Receive times include real scheduling and network jitter, so stored timestamps
  are not bit-reproducible; the *plan* is.
- **Payload format v2 (from Phase 3A).** In v1, telemetry carried `seq` and uptime as plain JSON
  numbers. Their growing digit count made normal payload size depend on session age: in the 20-min v1
  training recording, sim01's mean window payload rose from 64.6 B (first 2 min) to 66.5 B and then
  68.4 B (after minute 16). A model would learn uptime instead of behaviour, and any session or demo
  longer than training would leave the normal range. v2 uses fixed-length string fields (zero-padded
  counters, fixed decimals). Normal telemetry size is now constant (unit-tested). The v1 recordings are
  kept, renamed `*_payload_v1` with kind `obsolete_payload_v1`, so the tools cannot use them. All
  Phase 3A sessions use v2. The Phase 2 check session (`phase2_check_eval`) used v1.
- **Parallel recordings.** Independent sessions may be recorded at the same time on separate
  loopback-only brokers (ports 1884, 1885, …): a monitor only sees its own broker.

### B.3 Anomaly scenarios (bounded, own isolated broker only)
| Scenario | Behaviour of the affected device | Default duration |
|---|---|---|
| `high_rate` | telemetry at 20 msg/s instead of 1 msg/s | 20 s |
| `large_payload` | telemetry padded to 1,500–3,000 bytes (normal ≈ 66 bytes) | 20 s |
| `unexpected_topic` | normal telemetry plus 1 msg/s on non-allowlisted topics (`cmd/exec`, `config/dump`, `debug/shell`, `ota/upload`) | 20 s |
| `irregular_interval` | bursts of 5 messages 50 ms apart, then 4–7 s pauses (similar average rate) | 30 s |

Hard limits (config `[limits]`, validated before any session): ≤ 50 msg/s per device, ≤ 4,096-byte
payloads, ≤ 60 s per scenario, and only loopback or RFC 1918 broker addresses.

Evaluation sessions (`--mode eval`): 60 s normal warm-up, then each scenario twice in seeded random order
on seeded random devices, each followed by 60 s of normal traffic (≈12 min).

### B.4 Window features
Per device, sliding windows of 5 s, ending at every 1 s boundary (both configurable). Messages with
receive time in (t_end − 5 s, t_end]:
`message_count`, `total_payload_bytes`, `mean_payload`, `std_payload` (population), `mean_iat`, `std_iat`
(inter-arrival times inside the window), `unique_topics`, `unexpected_topic_ratio` (share of messages
on topics outside the device allowlist `telemetry`/`status`). Edge cases: an empty window gives zeros
with `mean_iat` = window length; with <2 messages `mean_iat` = window length; with <3, `std_iat` = 0.
A device that has been seen but goes silent still produces windows (count 0). The same pure function
computes live windows and offline replays; recording sessions verify that both are identical.

### B.5 Detectors (Phase 3A, `iotguard.testbed.detectors`)
Three alert sources stay distinct in scores, events and the alarm colour:

| Source | What it is | Trained / calibrated | Alarm |
|---|---|---|---|
| `rule_allowlist` | deterministic: ≥ 1 message on a topic outside the device allowlist (`telemetry`, `status`) in the window | neither | yellow (warning) |
| `baseline_zscore` | max over the 8 features of \|x − mean\| / σ, with mean/σ from normal training windows | yes | yellow (warning) |
| `isolation_forest` | scikit-learn IsolationForest (200 trees, 256 samples per tree, seed 42); score = −`score_samples` (higher = more anomalous) | yes | red (alarm) |

Rules fixed before any evaluation session was scored:
- **Data separation.** Training: normal session(s) only. Calibration: *different* normal session(s)
  only. Both must have zero ground-truth rows (checked). No scenario or evaluation data is used for
  fitting or thresholds.
- **Threshold** = empirical 99th percentile of the detector's scores on the calibration windows, with
  numpy `method="higher"` (an observed score, no interpolation). Nominal false-alarm rate per normal
  window ≤ 1 %.
- **Comparison and ties.** Alert ⇔ `score > threshold + 1e-9 · max(1, |threshold|)`. A score equal to
  the threshold is not an alert. If all calibration scores are identical, the threshold is that value
  and only strictly larger scores alert. The realised calibration alert rate and the number of ties are
  stored in the model card.
- **Zero-variance features** (constant in training, e.g. `unexpected_topic_ratio` = 0): the z-score
  uses σ = max(std, 1e-6), so any deviation gives a large but finite z. The Isolation Forest drops these
  columns (it cannot split on them). Both are listed in the model card.
- **Missing values** (NaN/±inf): replaced by the training median for the learned detectors and
  flagged (`imputed` in `scores`). The rule then has no evidence and does not fire.
- **Empty windows** (device silent for the whole window) are valid observations and are scored.
  Training windows never contain a 5 s silence, so a silent device is flagged.
- **Warm-up.** The first 5 windows after a device (re)appears only partly cover observed time and are
  not scored (status `warmup`).
- **Inactive devices.** From the 10th consecutive empty window (silence ≥ 14 s), a device's windows are
  not scored (status `inactive`) until it publishes again (then warm-up again). Otherwise a device that
  was switched off would keep the alarm on forever.
- **Windows after the traffic stops** (t_end later than the session's last device message) are
  excluded from training, calibration and evaluation.

### B.6 Live operation and alarm (Phase 3A, `monitor`, `alarm`)
- Every second the monitor computes the windows, gates and scores them, and writes one row per window
  and detector to `scores` (status, score, threshold, alert, **`emitted_at`** = wall-clock time when the
  score/alert was produced, model id). Alerts of one (device, detector) less than 5 s apart form one
  **incident** (`events`, phase `open`/`close`). Alarm-state changes are stored as `events` with
  source `alarm`.
- **Alarm state** (configurable `[alarm] policy`; current = **hybrid**, §B.10): the policy maps alerts to
  yellow/red triggers; red is latched 10 s, yellow 5 s; otherwise `normal` (green). The *original*
  policy of the first iteration (IF alert → red, rule/baseline alert → yellow, every single alert) is
  kept for comparison. Incidents carry the highest level they reached under the policy (`logged` =
  alert without trigger, `warning`, `alarm`); an `escalate` event records when an incident turned
  yellow or red, so the responsible detector is always visible.
- **Publishing:** `iotguard/alarm/state`, QoS 1, retained, every 2 s (heartbeat) and immediately on a
  change. The payload carries `state`, `seq`, `boot` (random per monitor run), `ts`, sources and devices.
  **Last Will** = retained `{"state":"offline","reason":"lwt"}`. A clean shutdown publishes
  `offline (shutdown)` explicitly.
- **Subscriber rules** (`AlarmView`, used by the dashboard's virtual alarm, the optional serial alarm bridge
  and the optional node03 firmware): no accepted live message for 6 s, a broker disconnect, or
  `offline` → **stale** (fail-safe; the virtual alarm shows STALE / OFFLINE). **Stale retained messages**
  are never shown as green/yellow/red. With the retain flag, retained non-offline messages are ignored.
  Without it (PubSubClient), the first message after every (re)connect only primes (boot, seq) and needs
  a second message with a higher seq. Older or duplicate `seq` values of the same `boot` are ignored.
- After a broker outage, paho reconnects automatically, re-subscribes, and publishes the current state.

### B.7 Evaluation protocol (Phase 3A, `iotguard.testbed.evaluate`)
- **Sessions (simulator profile `sim`):** `sim_train_normal` (20 min, normal only) for training,
  `sim_val_normal` (5 min, normal only, separate recording and seed) for calibration, and
  `sim_eval_01..03` (scripted, ≈12 min each: 60 s warm-up, every scenario twice in seeded random order
  on seeded random devices, 60 s normal after each). The evaluation sessions are recorded with the
  trained model running live in the monitor. **Final round (§B.10):** calibration `sim_cal_normal_20m`
  (20 min) and evaluation `sim_eval_04..06`, recorded after the policy freeze.
- **Alarm-policy metrics** (both policies replayed on the same scored windows; live-stored states
  reported separately): events raising the alarm / reaching red and their latency, false-alarm
  episodes (alarm not green outside every scenario interval + window + red latch) per device-hour of
  no-scenario time, episode durations, and the share of no-scenario time with a green display.
- **Device association.** Ground truth and alerts are matched per device. A window is *anomalous* if
  ≥ 50 % of it overlaps a scenario interval *of the same device*, *normal* if there is no overlap, and
  *transition* (0–50 %, excluded from window metrics) otherwise. Another device's alert never counts
  as detection.
- **Window level:** precision, recall, F1 for the anomalous class, macro-F1 (mean of normal and anomalous
  F1), and FPR, per detector, plus "any detector" (= the alarm is not green). Per scenario: that
  scenario's anomalous windows against all normal windows.
- **Event level:** an event (one injected scenario) is detected if the detector alerts on the
  affected device in any window overlapping the interval. **Latency** = first such alert's emission
  time − scenario start. **Live:** `scores.emitted_at` (wall clock in the running monitor). **Replay:**
  window end `t_end` (earliest possible emission, no processing delay). Both are reported separately.
  The **chance level** 1 − (1 − FPR)^n (n = windows of the event) estimates how often a detector would
  "detect" the event through false alerts alone.
- **False alarms:** alert rate and incidents per device-hour on normal windows, split into normal
  periods and *unaffected devices while another device runs a scenario*.
- **Replay check:** scores recomputed offline from the stored windows are compared with the live
  scores (maximum difference, alert disagreements).

### B.8 Results of the first iteration (simulator model `ef8c3ad355a3`, original policy; archived in
`results/testbed/sim/archive/v1_original_policy_5min_calibration/`)

> Superseded by §B.10 (20-min calibration, hybrid policy, new sessions). Kept unchanged as the record
> of the first iteration; its weaknesses motivated the changes in §B.10.
**Data.**
- Training `sim_train_normal`: 20 min, 3,725 messages, 3,579 scored windows.
- Calibration `sim_val_normal`: 5 min, 930 messages, 881 windows.
- Evaluation `sim_eval_01..03`: 3 × ≈12 min, 9,141 messages, 24 events (6 per scenario), 6,425 scored
  windows: 540 anomalous, 5,765 normal, 120 transition (excluded).
- All three evaluation sessions ran at the same time on separate loopback brokers, with live detection
  in each monitor.
- Every recording stored every published message.

**Calibration** (model card): thresholds are z = 2.967 and IF = 0.7255. Each detector alerts on 0.91 %
of calibration windows (8 / 881), with 1 tie at each threshold. `unexpected_topic_ratio` has zero
variance in training: the IF does not use it, and the z-score uses σ = 1e-6. On the 20-min *training*
session, the baseline threshold would alert on 3.4 % of windows. The 5-min calibration session
under-represents the tail of normal behaviour.

**Window level** (replay = live, see below; transition windows excluded)

| Detector | Precision | Recall | macro-F1 | FPR | Recall per scenario: rate / payload / topic / irregular |
|---|---|---|---|---|---|
| Topic allowlist rule | 1.000 | 0.222 | 0.664 | 0.000 | 0 / 0 / **1.00** / 0 |
| z-score baseline | 0.812 | **1.000** | **0.943** | 0.022 | 1.00 / 1.00 / 1.00 / 1.00 |
| Isolation Forest | 0.740 | 0.180 | 0.625 | 0.006 | **0.00 / 0.00** / 0.73 / 0.06 |
| Any detector (alarm) | 0.783 | 1.000 | 0.932 | 0.026 | 1.00 / 1.00 / 1.00 / 1.00 |

**Event level** (6 events per scenario; detected = alert on the affected device; latency median, live)

| Scenario | Rule | z-score | Isolation Forest | Any | Chance level z / IF / any |
|---|---|---|---|---|---|
| high_rate | 0/6 | 6/6, 0.13 s | 5/6\*, 0.14 s | 6/6 | 0.42 / 0.14 / 0.48 |
| large_payload | 0/6 | 6/6, 1.12 s | **0/6** | 6/6 | 0.42 / 0.14 / 0.48 |
| unexpected_topic | 6/6, 1.12 s | 6/6, 1.12 s | 6/6, 4.62 s (2.1–11.1) | 6/6 | 0.42 / 0.14 / 0.48 |
| irregular_interval | 0/6 | 6/6, 0.12 s | 6/6, 0.13 s | 6/6 | 0.54 / 0.19 / 0.60 |

\* Only through the first, partly overlapping window; no fully anomalous high-rate window was flagged.

- **Latency.** Replay latencies are 10–20 ms lower than live (e.g. high_rate z-score 0.11 s replay vs.
  0.13 s live). The live monitor emits scores a median of **14.5 ms** after the window end. Latencies
  below ~1 s happen because the first window that ends after the start already contains scenario
  messages.
- **Live vs. replay.** Re-scoring the stored windows offline reproduces every live score exactly
  (max difference 0, 0 alert disagreements in 6,425 windows).
- **Raw-message replay of the windows.** Identical in 2 sessions. In `sim_eval_03`, 1 of 2,184 windows
  differed (5 vs. 6 messages). Cause: on Windows, `Event.wait` can return a few milliseconds early, so
  the ticker computed a window just before its end time. Fixed afterwards (the ticker re-checks the
  clock; regression test). The sessions were not re-recorded. Evaluation uses the windows the live
  system actually saw.

**False alarms** (normal windows)

| Context (windows) | Rule | z-score | IF | Any |
|---|---|---|---|---|
| Normal periods (4,445; 1.23 device-hours) | 0 % | 2.29 % (32 incidents, 25.9/device-h) | 0.54 % (17, 13.8/device-h) | 2.72 % (42, 34.0/device-h) |
| Unaffected devices during another device's scenario (1,320) | 0 % | 1.74 % | 0.76 % | 2.20 % |

**Live alarm state** (from the stored alarm-state events, after warm-up). With no scenario running,
the alarm was green **72.7 %** of the time, yellow 13.9 %, red 13.5 % (1,201 s). During scenarios
(+10 s), it was not green 97.1 % of the time.

**Interpretation**
- **The z-score baseline detects all four scenarios** at window and event level. Its FPR (2.2 %) is
  above the nominal 1 %. A chance level of 0.42–0.54 means that event detection *alone* would be weak
  evidence for it; window recall of 1.00 is the real signal.
- **Isolation Forest misses the two volumetric scenarios.** This is a property of the method, shown
  *post hoc* (no model change): IF splits are drawn inside the training range, so values far outside it
  are isolated like the most extreme training point. A window with 50 or 100 messages scores 0.7151;
  a 150 B or a 2,250 B payload scores 0.5376. Both are below the threshold (0.7255) and below the highest
  normal score (0.7524). The z-score grows without bound (z = 218 and 1,238). IF does detect the
  *combination* anomalies (unexpected topic: new topic combinations; irregular interval: unusual
  inter-arrival times).
- **The rule is exact for its scenario** (precision 1, FPR 0) and blind to everything else, as designed.
- **The alarm is too noisy in normal operation** for the per-window 99 % calibration: with 3 devices and
  1 window per second, a 1 % per-window rate already means ~108 alert windows per hour, and the 10 s red
  latch stretches every isolated IF false alert. Any change (persistence over several windows, a stricter
  quantile, a longer calibration session) must be fixed in advance and tested on *new* evaluation
  sessions; it is not tuned on these results.

### B.10 Hybrid alarm policy and final simulator evaluation (model `48a0fb3b0c41`, `results/testbed/sim/`)

**Changes, all fixed before any new evaluation data was recorded** (`results/testbed/sim/policy_freeze.json`,
frozen 2026-12-04 13:11:48 UTC, SHA-256 `2583802ae3d1…`):
1. **Calibration session 5 min → 20 min** (`sim_cal_normal_20m`, separate recording and seed). Training
   data unchanged (`sim_train_normal`, 20 min). Same procedure: 99th percentile, ties are not alerts.
2. **Hybrid alarm policy** (no new detector, no new ML algorithm):
   - topic-rule alert → **yellow** immediately; never red by itself;
   - z-score or IF alert: a **single** alert is **logged only** (incident stored, alarm stays green);
     **2 consecutive** alerts of the same detector on the same device → **yellow**; **3 consecutive** → **red**;
   - "consecutive" = scored windows of that device exactly one step (1 s) apart; a warm-up/inactive
     or missing window resets the run; latches, heartbeat, Last Will and stale handling unchanged.
3. **New evaluation sessions** `sim_eval_04..06`, recorded after the freeze with the hybrid policy running
   live. `sim_eval_01..03` are excluded (old model; `sim_eval_03` was affected by the ticker bug).
   Nothing was tuned on 04–06.

**Data.** Calibration: 1,208 s, 3,711 messages, 3,582 scored windows (all messages stored, raw-message
replay identical). Evaluation: 3 × ≈12 min, 9,138 published messages (48 ground-truth markers),
24 events (6 per scenario), 6,428 scored windows: 540 anomalous, 5,768 normal, 120 transition.
The three sessions ran in parallel on separate loopback brokers (ports 1883/1884/1885). Every
published message was stored; the raw-message replay reproduced every live window in all three
sessions (the ticker fix of §B.8 holds); live scores = replay scores (0 disagreements);
median emission delay 15.1–15.4 ms.

**Calibration** (model card). IF threshold 0.71246 (calibration alert rate 0.98 %; 1.45 % on the
training session). z-score threshold 3.5895 — **here the nominal 1 % is not attainable**: 37 calibration
windows (1.03 %) share the maximum value 3.5895 (windows with 7 messages: a status message coinciding
with telemetry), so the 99th percentile falls on this tie group and, since ties are not alerts, the
effective calibration alert rate is 0 %. This follows the pre-declared rule and is reported, not adjusted.

**Individual detectors** (replay = live)

| Detector | Precision | Recall | macro-F1 | FPR | Window recall: rate / payload / topic / irregular | Events detected (live median latency) |
|---|---|---|---|---|---|---|
| Topic allowlist rule | 1.000 | 0.222 | 0.664 | 0.0000 | 0 / 0 / **1.00** / 0 | topic 6/6 (0.82 s); others 0/6 |
| z-score baseline | 0.996 | **1.000** | **0.999** | 0.0003 | 1.00 / 1.00 / 1.00 / 1.00 | 24/24 (0.80–1.05 s) |
| Isolation Forest | 0.819 | 0.419 | 0.762 | 0.0087 | 0.84 / **0.00** / 0.89 / 0.10 | rate 6/6, payload **0/6**, topic 6/6 (2.54 s), irregular 6/6 |

Chance level of event detection through false alerts alone: z-score 0.01, IF 0.20–0.26.
False alerts in normal periods (4,448 windows): z-score 2 windows (2 incidents, 1.6 per device-hour),
IF 45 windows (1.01 %, 25 incidents, 20.2 per device-hour), rule 0. Unaffected devices during another
device's scenario: IF 0.38 %, others 0.

- **The longer calibration fixed the z-score baseline's excess false alarms** (FPR 2.2 % → 0.03 %)
  while keeping recall 1.00 on all four scenarios. It is the strongest single detector here.
- **IF still saturates.** It still misses large_payload (0/6), and its high_rate "detection" is
  marginal: high_rate windows (≈100 messages, 20× normal) score at the saturation value (median
  0.7151, the same value as with the first model), which this time lies 0.003 above the new threshold
  (0.7125) and below the highest normal score (0.7539). This is a threshold coincidence, not a better
  detector. IF remains useful for combination anomalies (unexpected topic 0.89 window recall).

**Alarm policies on the same windows** (`policy_comparison.csv`; replay and live timing give the same
counts; device-hours = no-scenario time per device)

| Metric | Original policy | Hybrid policy |
|---|---|---|
| Events raising the alarm (yellow or red) | 24/24 | 24/24 |
| Events reaching red | 18/24 (large_payload never red: only the z-score fires) | **24/24** |
| Median latency to first alarm / to red (live) | 0.82 s / 0.82 s | 1.80 s / 2.81 s (max red 3.82 s) |
| False-alarm episodes (per device-hour) | 30 (18.7) | **10 (6.2)** |
| Green display during no-scenario time | 81.6 % | **93.2 %** |
| False display episodes, median duration | 17, 11.0 s | 10, 9.5 s |

No-scenario time = session time outside every [scenario start, end + window + red latch] (1,241 s).
**State actually published by the live monitor** (stored alarm events, hybrid): green 91.5 % / 93.6 % /
93.2 % in the three sessions, **92.8 % pooled**.

- The hybrid policy cuts false-alarm episodes by two thirds and raises green time from 81.6 % to
  93.2 % (92.8 % live), at the cost of ≈2 s more latency to red (2 extra windows of evidence).
  Every scenario still reaches red, because the z-score baseline fires on every scenario window.
- **The 95 % green-time engineering target was not reached** (92.8 % live). The remaining non-green
  time comes almost entirely from IF false alerts that persist ≥ 2–3 windows: with 5 s windows and a
  1 s step, one unusual message stays in 5 consecutive windows, so consecutive alerts are correlated
  and the persistence rule is a weaker filter than independent windows would suggest.
  Stricter rules (e.g. requiring two detectors, or a lower IF quantile) were **not** tried on these
  sessions; any such change would need its own freeze and new sessions.
- The improvement over the first iteration (72.7 % green live) mixes two changes (calibration,
  policy) and different sessions; the controlled comparison is the table above (same sessions, same model).

### B.11 Limitations (Experiment B)
- Simulator only: hardware results (Phase 3B) will be produced with a separate model and reported
  separately. Simulated timing jitter is smaller than Wi-Fi jitter.
- Planned hardware (decided before any hardware data; the alarm display was changed on 2026-12-14 and
  nothing else): **one** ESP32 (node02: DHT telemetry + button
  scenarios), with the alarm shown by the dashboard's virtual alarm (change of 2026-12-14: the Arduino Uno
  alarm panel was dropped; no physical alarm device is tested). The hardware model will therefore be
  trained and evaluated on a single device (≈ 1,200 training and ≈ 1,200 calibration windows; 3 evaluation sessions × 8 scenarios
  = 24 events). Its false-alarm rates will rest on one device's normal time, and it says nothing about
  interference between several devices.
- Small evaluation: 24 events (6 per scenario) per evaluation round. Rates such as 5/6 have wide uncertainty.
- Calibration: the first iteration's 5-min session under-estimated the normal tail (baseline FPR 2.2 %);
  the 20-min session fixed that, but its z-score quantile falls on a tie group (effective rate 0 %, §B.10).
- The hybrid policy and its parameters were chosen after seeing the first iteration (on archived
  sessions) and frozen before the final sessions; it was evaluated once, on one simulator, one seed
  set and 3 sessions. The 95 % green-time target was not met (92.8 % live).
- Overlapping windows make successive alerts dependent; persistence rules filter less than expected.
- Scenarios are synthetic and known in advance. Detection of other behaviours isn't established.
- Subscriber-level monitoring: no packet, connection or client-identity information; topic-based device
  attribution can be spoofed.
- The three evaluation sessions ran in parallel on separate brokers on one PC. CPU contention may have
  slightly affected receive timing. Median emission delay (window end → live score) was 15.1 / 15.3 /
  15.4 ms in sessions 04 / 05 / 06 (`evaluation_summary.json`).

### B.12 End-to-end software verification (functional check, not an evaluation)
Run on 2026-12-04 through the real launcher (`python -m iotguard.testbed.launcher start --mode sim`,
loopback broker 127.0.0.1:1883, session `sim_demo_20261204_181538`, simulator model `48a0fb3b0c41`,
frozen hybrid policy). One scenario of each type was injected through the simulator service, the
same path the dashboard buttons use:

| Scenario @ device | Detectors with alert windows during the scenario | Published alarm states |
|---|---|---|
| high_rate @ sim02 | z-score 25, IF 22 | warning → alarm → normal |
| large_payload @ sim03 | z-score 24 | warning → alarm → normal |
| unexpected_topic @ sim01 | z-score 24, IF 20, rule 24 | warning → alarm → normal |
| irregular_interval @ sim02 | z-score 35, IF 10 | warning → alarm → normal |

Also checked: a second `start` is refused while a demo runs (exit code 2); the dashboard health
endpoint answers on 127.0.0.1:8501; the Live Security Monitor page renders the SIMULATION badge,
LIVE status and the MQTT virtual alarm (ALARM during high_rate); `stop` ends all processes (monitor,
simulator, display "stopped cleanly"), the last published alarm event is `offline` with reason
`shutdown`, and the run-state file is removed. These are single-run functional checks. The detection
metrics are those of §B.10; this demo session is not part of any evaluation.
