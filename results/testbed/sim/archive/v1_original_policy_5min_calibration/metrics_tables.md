## Window level (replay; transition windows excluded)

| scope | detector | n anomalous | n normal | precision | recall | macro-F1 | FPR |
|---|---|---|---|---|---|---|---|
| all_scenarios | rule_allowlist | 540 | 5765 | 1.000 | 0.222 | 0.664 | 0.0000 |
| all_scenarios | baseline_zscore | 540 | 5765 | 0.812 | 1.000 | 0.943 | 0.0217 |
| all_scenarios | isolation_forest | 540 | 5765 | 0.740 | 0.180 | 0.625 | 0.0059 |
| all_scenarios | any_detector | 540 | 5765 | 0.783 | 1.000 | 0.932 | 0.0260 |
| high_rate | rule_allowlist | 120 | 5765 | 0.000 | 0.000 | 0.495 | 0.0000 |
| high_rate | baseline_zscore | 120 | 5765 | 0.490 | 1.000 | 0.823 | 0.0217 |
| high_rate | isolation_forest | 120 | 5765 | 0.000 | 0.000 | 0.493 | 0.0059 |
| high_rate | any_detector | 120 | 5765 | 0.444 | 1.000 | 0.801 | 0.0260 |
| irregular_interval | rule_allowlist | 180 | 5765 | 0.000 | 0.000 | 0.492 | 0.0000 |
| irregular_interval | baseline_zscore | 180 | 5765 | 0.590 | 1.000 | 0.866 | 0.0217 |
| irregular_interval | isolation_forest | 180 | 5765 | 0.227 | 0.056 | 0.536 | 0.0059 |
| irregular_interval | any_detector | 180 | 5765 | 0.545 | 1.000 | 0.846 | 0.0260 |
| large_payload | rule_allowlist | 120 | 5765 | 0.000 | 0.000 | 0.495 | 0.0000 |
| large_payload | baseline_zscore | 120 | 5765 | 0.490 | 1.000 | 0.823 | 0.0217 |
| large_payload | isolation_forest | 120 | 5765 | 0.000 | 0.000 | 0.493 | 0.0059 |
| large_payload | any_detector | 120 | 5765 | 0.444 | 1.000 | 0.801 | 0.0260 |
| unexpected_topic | rule_allowlist | 120 | 5765 | 1.000 | 1.000 | 1.000 | 0.0000 |
| unexpected_topic | baseline_zscore | 120 | 5765 | 0.490 | 1.000 | 0.823 | 0.0217 |
| unexpected_topic | isolation_forest | 120 | 5765 | 0.719 | 0.725 | 0.858 | 0.0059 |
| unexpected_topic | any_detector | 120 | 5765 | 0.444 | 1.000 | 0.801 | 0.0260 |

## Event level

| mode | scenario | detector | detected / events | median latency s | min | max | chance level |
|---|---|---|---|---|---|---|---|
| live | high_rate | any_detector | 6 / 6 | 0.13 | 0.12 | 0.15 | 0.48 |
| live | high_rate | baseline_zscore | 6 / 6 | 0.13 | 0.12 | 0.15 | 0.42 |
| live | high_rate | isolation_forest | 5 / 6 | 0.14 | 0.12 | 0.15 | 0.14 |
| live | high_rate | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| live | irregular_interval | any_detector | 6 / 6 | 0.12 | 0.10 | 0.14 | 0.60 |
| live | irregular_interval | baseline_zscore | 6 / 6 | 0.12 | 0.10 | 0.14 | 0.54 |
| live | irregular_interval | isolation_forest | 6 / 6 | 0.13 | 0.10 | 1.10 | 0.19 |
| live | irregular_interval | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| live | large_payload | any_detector | 6 / 6 | 1.12 | 0.12 | 1.15 | 0.48 |
| live | large_payload | baseline_zscore | 6 / 6 | 1.12 | 0.12 | 1.15 | 0.42 |
| live | large_payload | isolation_forest | 0 / 6 | nan | nan | nan | 0.14 |
| live | large_payload | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| live | unexpected_topic | any_detector | 6 / 6 | 1.12 | 1.11 | 1.14 | 0.48 |
| live | unexpected_topic | baseline_zscore | 6 / 6 | 1.12 | 1.11 | 1.14 | 0.42 |
| live | unexpected_topic | isolation_forest | 6 / 6 | 4.62 | 2.11 | 11.12 | 0.14 |
| live | unexpected_topic | rule_allowlist | 6 / 6 | 1.12 | 1.11 | 1.14 | 0.00 |
| replay | high_rate | any_detector | 6 / 6 | 0.11 | 0.09 | 0.13 | 0.48 |
| replay | high_rate | baseline_zscore | 6 / 6 | 0.11 | 0.09 | 0.13 | 0.42 |
| replay | high_rate | isolation_forest | 5 / 6 | 0.11 | 0.10 | 0.13 | 0.14 |
| replay | high_rate | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| replay | irregular_interval | any_detector | 6 / 6 | 0.11 | 0.09 | 0.12 | 0.60 |
| replay | irregular_interval | baseline_zscore | 6 / 6 | 0.11 | 0.09 | 0.12 | 0.54 |
| replay | irregular_interval | isolation_forest | 6 / 6 | 0.12 | 0.09 | 1.09 | 0.19 |
| replay | irregular_interval | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| replay | large_payload | any_detector | 6 / 6 | 1.10 | 0.10 | 1.13 | 0.48 |
| replay | large_payload | baseline_zscore | 6 / 6 | 1.10 | 0.10 | 1.13 | 0.42 |
| replay | large_payload | isolation_forest | 0 / 6 | nan | nan | nan | 0.14 |
| replay | large_payload | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| replay | unexpected_topic | any_detector | 6 / 6 | 1.11 | 1.09 | 1.12 | 0.48 |
| replay | unexpected_topic | baseline_zscore | 6 / 6 | 1.11 | 1.09 | 1.12 | 0.42 |
| replay | unexpected_topic | isolation_forest | 6 / 6 | 4.61 | 2.10 | 11.11 | 0.14 |
| replay | unexpected_topic | rule_allowlist | 6 / 6 | 1.11 | 1.09 | 1.12 | 0.00 |

## False alarms on normal windows

| mode | context | detector | windows | alert windows | rate | incidents | per device-hour |
|---|---|---|---|---|---|---|---|
| live | normal_period | rule_allowlist | 4445 | 0 | 0.0000 | 0 | 0.00 |
| live | normal_period | baseline_zscore | 4445 | 102 | 0.0229 | 32 | 25.92 |
| live | normal_period | isolation_forest | 4445 | 24 | 0.0054 | 17 | 13.77 |
| live | normal_period | any_detector | 4445 | 121 | 0.0272 | 42 | 34.02 |
| live | unaffected_device_during_scenario | rule_allowlist | 1320 | 0 | 0.0000 | 0 | 0.00 |
| live | unaffected_device_during_scenario | baseline_zscore | 1320 | 23 | 0.0174 | 10 | 27.27 |
| live | unaffected_device_during_scenario | isolation_forest | 1320 | 10 | 0.0076 | 5 | 13.64 |
| live | unaffected_device_during_scenario | any_detector | 1320 | 29 | 0.0220 | 13 | 35.45 |
| replay | normal_period | rule_allowlist | 4445 | 0 | 0.0000 | 0 | 0.00 |
| replay | normal_period | baseline_zscore | 4445 | 102 | 0.0229 | 32 | 25.92 |
| replay | normal_period | isolation_forest | 4445 | 24 | 0.0054 | 17 | 13.77 |
| replay | normal_period | any_detector | 4445 | 121 | 0.0272 | 42 | 34.02 |
| replay | unaffected_device_during_scenario | rule_allowlist | 1320 | 0 | 0.0000 | 0 | 0.00 |
| replay | unaffected_device_during_scenario | baseline_zscore | 1320 | 23 | 0.0174 | 10 | 27.27 |
| replay | unaffected_device_during_scenario | isolation_forest | 1320 | 10 | 0.0076 | 5 | 13.64 |
| replay | unaffected_device_during_scenario | any_detector | 1320 | 29 | 0.0220 | 13 | 35.45 |
