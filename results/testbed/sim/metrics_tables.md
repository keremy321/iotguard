## Window level (replay; transition windows excluded)

| scope | detector | n anomalous | n normal | precision | recall | macro-F1 | FPR |
|---|---|---|---|---|---|---|---|
| all_scenarios | rule_allowlist | 540 | 5768 | 1.000 | 0.222 | 0.664 | 0.0000 |
| all_scenarios | baseline_zscore | 540 | 5768 | 0.996 | 1.000 | 0.999 | 0.0003 |
| all_scenarios | isolation_forest | 540 | 5768 | 0.819 | 0.419 | 0.762 | 0.0087 |
| all_scenarios | any_detector | 540 | 5768 | 0.915 | 1.000 | 0.976 | 0.0087 |
| high_rate | rule_allowlist | 120 | 5768 | 0.000 | 0.000 | 0.495 | 0.0000 |
| high_rate | baseline_zscore | 120 | 5768 | 0.984 | 1.000 | 0.996 | 0.0003 |
| high_rate | isolation_forest | 120 | 5768 | 0.669 | 0.842 | 0.870 | 0.0087 |
| high_rate | any_detector | 120 | 5768 | 0.706 | 1.000 | 0.912 | 0.0087 |
| irregular_interval | rule_allowlist | 180 | 5768 | 0.000 | 0.000 | 0.492 | 0.0000 |
| irregular_interval | baseline_zscore | 180 | 5768 | 0.989 | 1.000 | 0.997 | 0.0003 |
| irregular_interval | isolation_forest | 180 | 5768 | 0.265 | 0.100 | 0.563 | 0.0087 |
| irregular_interval | any_detector | 180 | 5768 | 0.783 | 1.000 | 0.937 | 0.0087 |
| large_payload | rule_allowlist | 120 | 5768 | 0.000 | 0.000 | 0.495 | 0.0000 |
| large_payload | baseline_zscore | 120 | 5768 | 0.984 | 1.000 | 0.996 | 0.0003 |
| large_payload | isolation_forest | 120 | 5768 | 0.000 | 0.000 | 0.493 | 0.0087 |
| large_payload | any_detector | 120 | 5768 | 0.706 | 1.000 | 0.912 | 0.0087 |
| unexpected_topic | rule_allowlist | 120 | 5768 | 1.000 | 1.000 | 1.000 | 0.0000 |
| unexpected_topic | baseline_zscore | 120 | 5768 | 0.984 | 1.000 | 0.996 | 0.0003 |
| unexpected_topic | isolation_forest | 120 | 5768 | 0.682 | 0.892 | 0.884 | 0.0087 |
| unexpected_topic | any_detector | 120 | 5768 | 0.706 | 1.000 | 0.912 | 0.0087 |

## Event level

| mode | scenario | detector | detected / events | median latency s | min | max | chance level |
|---|---|---|---|---|---|---|---|
| live | high_rate | any_detector | 6 / 6 | 0.80 | 0.27 | 0.82 | 0.20 |
| live | high_rate | baseline_zscore | 6 / 6 | 0.80 | 0.27 | 0.82 | 0.01 |
| live | high_rate | isolation_forest | 6 / 6 | 0.80 | 0.27 | 0.82 | 0.20 |
| live | high_rate | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| live | irregular_interval | any_detector | 6 / 6 | 0.80 | 0.27 | 0.82 | 0.26 |
| live | irregular_interval | baseline_zscore | 6 / 6 | 0.80 | 0.27 | 0.82 | 0.01 |
| live | irregular_interval | isolation_forest | 6 / 6 | 0.80 | 0.27 | 0.82 | 0.26 |
| live | irregular_interval | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| live | large_payload | any_detector | 6 / 6 | 1.05 | 0.27 | 1.82 | 0.20 |
| live | large_payload | baseline_zscore | 6 / 6 | 1.05 | 0.27 | 1.82 | 0.01 |
| live | large_payload | isolation_forest | 0 / 6 | nan | nan | nan | 0.20 |
| live | large_payload | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| live | unexpected_topic | any_detector | 6 / 6 | 0.82 | 0.81 | 1.27 | 0.20 |
| live | unexpected_topic | baseline_zscore | 6 / 6 | 0.82 | 0.81 | 1.27 | 0.01 |
| live | unexpected_topic | isolation_forest | 6 / 6 | 2.54 | 1.79 | 3.81 | 0.20 |
| live | unexpected_topic | rule_allowlist | 6 / 6 | 0.82 | 0.81 | 1.27 | 0.00 |
| replay | high_rate | any_detector | 6 / 6 | 0.79 | 0.26 | 0.81 | 0.20 |
| replay | high_rate | baseline_zscore | 6 / 6 | 0.79 | 0.26 | 0.81 | 0.01 |
| replay | high_rate | isolation_forest | 6 / 6 | 0.79 | 0.26 | 0.81 | 0.20 |
| replay | high_rate | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| replay | irregular_interval | any_detector | 6 / 6 | 0.79 | 0.25 | 0.81 | 0.26 |
| replay | irregular_interval | baseline_zscore | 6 / 6 | 0.79 | 0.25 | 0.81 | 0.01 |
| replay | irregular_interval | isolation_forest | 6 / 6 | 0.79 | 0.25 | 0.81 | 0.26 |
| replay | irregular_interval | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| replay | large_payload | any_detector | 6 / 6 | 1.04 | 0.25 | 1.81 | 0.20 |
| replay | large_payload | baseline_zscore | 6 / 6 | 1.04 | 0.25 | 1.81 | 0.01 |
| replay | large_payload | isolation_forest | 0 / 6 | nan | nan | nan | 0.20 |
| replay | large_payload | rule_allowlist | 0 / 6 | nan | nan | nan | 0.00 |
| replay | unexpected_topic | any_detector | 6 / 6 | 0.80 | 0.78 | 1.25 | 0.20 |
| replay | unexpected_topic | baseline_zscore | 6 / 6 | 0.80 | 0.78 | 1.25 | 0.01 |
| replay | unexpected_topic | isolation_forest | 6 / 6 | 2.52 | 1.78 | 3.80 | 0.20 |
| replay | unexpected_topic | rule_allowlist | 6 / 6 | 0.80 | 0.78 | 1.25 | 0.00 |

## False alarms on normal windows

| mode | context | detector | windows | alert windows | rate | incidents | per device-hour |
|---|---|---|---|---|---|---|---|
| live | normal_period | rule_allowlist | 4448 | 0 | 0.0000 | 0 | 0.00 |
| live | normal_period | baseline_zscore | 4448 | 2 | 0.0004 | 2 | 1.62 |
| live | normal_period | isolation_forest | 4448 | 45 | 0.0101 | 25 | 20.23 |
| live | normal_period | any_detector | 4448 | 45 | 0.0101 | 25 | 20.23 |
| live | unaffected_device_during_scenario | rule_allowlist | 1320 | 0 | 0.0000 | 0 | 0.00 |
| live | unaffected_device_during_scenario | baseline_zscore | 1320 | 0 | 0.0000 | 0 | 0.00 |
| live | unaffected_device_during_scenario | isolation_forest | 1320 | 5 | 0.0038 | 5 | 13.64 |
| live | unaffected_device_during_scenario | any_detector | 1320 | 5 | 0.0038 | 5 | 13.64 |
| replay | normal_period | rule_allowlist | 4448 | 0 | 0.0000 | 0 | 0.00 |
| replay | normal_period | baseline_zscore | 4448 | 2 | 0.0004 | 2 | 1.62 |
| replay | normal_period | isolation_forest | 4448 | 45 | 0.0101 | 25 | 20.23 |
| replay | normal_period | any_detector | 4448 | 45 | 0.0101 | 25 | 20.23 |
| replay | unaffected_device_during_scenario | rule_allowlist | 1320 | 0 | 0.0000 | 0 | 0.00 |
| replay | unaffected_device_during_scenario | baseline_zscore | 1320 | 0 | 0.0000 | 0 | 0.00 |
| replay | unaffected_device_during_scenario | isolation_forest | 1320 | 5 | 0.0038 | 5 | 13.64 |
| replay | unaffected_device_during_scenario | any_detector | 1320 | 5 | 0.0038 | 5 | 13.64 |
