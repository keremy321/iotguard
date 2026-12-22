# Trial run — NOT a reported result

- **Purpose:** pipeline debugging while the dataset was still downloading (2026-12-04).
- **Data:** only the 76 per-pcap files complete at that moment (9 of 34 classes; ≈11.0 M of the
  ≈46.7 M rows), sample target 30,000 rows.
- **Config:** `config_used.toml` (outputs pointed to a scratch directory, later copied here).
- The figures were later re-rendered after a styling fix; metric values are unchanged.
- The results are not representative of CICIoT2023 (class coverage incomplete). Kept only for
  transparency; the smoke and final runs live in `../smoke/` and `../final/`.
- **Why `Number` alone scored 0.996 here (vs. 0.812 in the final run):** the 9 classes were benign
  (10-packet windows) and almost only 100-packet-window DDoS floods; the S1 val split had 444 benign
  rows but only 6 attack rows with 10-packet windows. With all 34 classes, 14 attack classes share
  the 10-packet window with benign (final val: 3,849 such attack rows vs. 3,505 benign rows).
  See docs/methodology.md §A.4.
