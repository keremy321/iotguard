"""Unit tests for Experiment A building blocks (synthetic data, no dataset needed)."""

import numpy as np
import pandas as pd
import pytest

from iotguard.metrics import binary_metrics
from iotguard.offline.common import category_of, label_from_folder, round_sig, row_hash, to_binary
from iotguard.offline.dedup import clean, deduplicate
from iotguard.offline.split import overlap_checks, split_capture, split_random

FEATS = ["a", "b"]


# ---------- labels ----------
def test_label_from_folder():
    assert label_from_folder("Benign_Final", "Benign_Final", "BENIGN") == "BENIGN"
    assert label_from_folder("DDoS-PSHACK_FLOOD", "Benign_Final", "BENIGN") == "DDOS-PSHACK_FLOOD"
    assert label_from_folder("Recon-PingSweep", "Benign_Final", "BENIGN") == "RECON-PINGSWEEP"


@pytest.mark.parametrize("label,cat", [
    ("BENIGN", "Benign"), ("DDOS-ICMP_FLOOD", "DDoS"), ("DOS-UDP_FLOOD", "DoS"),
    ("MIRAI-UDPPLAIN", "Mirai"), ("RECON-OSSCAN", "Recon"), ("VULNERABILITYSCAN", "Recon"),
    ("MITM-ARPSPOOFING", "Spoofing"), ("DNS_SPOOFING", "Spoofing"),
    ("DICTIONARYBRUTEFORCE", "BruteForce"), ("XSS", "Web"), ("BACKDOOR_MALWARE", "Web"),
])
def test_category_of(label, cat):
    assert category_of(label) == cat


def test_category_unknown_raises():
    with pytest.raises(ValueError):
        category_of("SOMETHING_NEW")


def test_binary_encoding_positive_is_attack():
    y = to_binary(pd.Series(["BENIGN", "DDOS-X", "BENIGN", "XSS"]), "BENIGN")
    assert y.tolist() == [0, 1, 0, 1]


# ---------- metrics ----------
def test_binary_metrics_known_values():
    y = [0, 0, 0, 0, 1, 1, 1, 1, 1, 1]
    p = [0, 0, 0, 1, 1, 1, 1, 1, 1, 0]
    m = binary_metrics(y, p)
    assert (m["tn"], m["fp"], m["fn"], m["tp"]) == (3, 1, 1, 5)
    assert m["fpr"] == pytest.approx(0.25)
    assert m["fnr"] == pytest.approx(1 / 6)
    assert m["precision"] == pytest.approx(5 / 6)
    assert m["recall"] == pytest.approx(5 / 6)
    assert m["f1_macro"] == pytest.approx((5 / 6 + 0.75) / 2)


def test_majority_classifier_has_high_accuracy_but_fpr_one():
    y = [0] * 3 + [1] * 97
    m = binary_metrics(y, [1] * 100)
    assert m["accuracy"] == pytest.approx(0.97)
    assert m["fpr"] == 1.0
    assert m["f1_macro"] < 0.5


# ---------- hashing ----------
def test_row_hash_negative_zero_equals_zero():
    a = pd.DataFrame({"a": [0.0, -0.0], "b": [1.0, 1.0]})
    h = row_hash(a)
    assert h[0] == h[1]


def test_round_sig():
    out = round_sig(np.array([0.0, 123456.0, 0.0012345, -98.76]), 3)
    assert out.tolist() == pytest.approx([0.0, 123000.0, 0.00123, -98.8])


# ---------- clean & dedup ----------
def _frame(rows):
    df = pd.DataFrame(rows, columns=["a", "b", "label"])
    df["y"] = to_binary(df["label"], "BENIGN")
    return df


def test_clean_drops_inf_and_nan():
    df = _frame([(1.0, 2.0, "BENIGN"), (np.inf, 2.0, "XSS"), (np.nan, 1.0, "XSS"), (3.0, 4.0, "XSS")])
    out, info = clean(df, FEATS)
    assert len(out) == 2 and info["rows_with_nan_or_inf"] == 2
    assert info["inf_per_feature"] == {"a": 1}


def test_dedup_label_independent_and_conflicts_removed():
    df = _frame([
        (1.0, 1.0, "BENIGN"), (1.0, 1.0, "BENIGN"),          # consistent duplicate -> keep 1
        (2.0, 2.0, "BENIGN"), (2.0, 2.0, "DDOS-X"),          # conflicting (binary) -> remove both
        (3.0, 3.0, "DDOS-X"), (3.0, 3.0, "DDOS-Y"),          # conflicting (34-class only) -> remove both
        (4.0, 4.0, "XSS"),
    ])
    out, rep = deduplicate(df, FEATS)
    assert sorted(map(tuple, out[FEATS].to_numpy().tolist())) == [(1.0, 1.0), (4.0, 4.0)]
    assert rep["conflicting_label_groups"] == 2
    assert rep["conflicting_binary_groups"] == 1
    assert rep["conflicting_label_rows_removed"] == 4
    assert rep["duplicate_rows_redundant"] == 3


# ---------- splits ----------
def _unique_frame(n=600, seed=0):
    rng = np.random.default_rng(seed)
    labels = np.where(rng.random(n) < 0.1, "BENIGN", np.where(rng.random(n) < 0.5, "DDOS-X", "XSS"))
    files = [f"{l}/{l}{rng.integers(0, 5)}.pcap.csv" for l in labels]
    df = pd.DataFrame({"a": np.arange(n, dtype=np.float32), "b": rng.random(n).astype(np.float32),
                       "label": labels, "source_file": files})
    df["file_row"] = df.groupby("source_file").cumcount()
    df["y"] = to_binary(df["label"], "BENIGN")
    return df


def _totals(df):
    return df.groupby("source_file").size().to_dict()


FR = {"train": 0.7, "val": 0.15, "test": 0.15}


def test_split_random_proportions_and_determinism():
    df = _unique_frame()
    s1 = split_random(df["label"], FR, 42)
    s2 = split_random(df["label"], FR, 42)
    assert (s1 == s2).all()
    shares = pd.Series(s1).value_counts(normalize=True)
    assert shares["train"] == pytest.approx(0.70, abs=0.02)
    assert shares["test"] == pytest.approx(0.15, abs=0.02)


def test_split_capture_is_file_disjoint():
    df = _unique_frame()
    s, info = split_capture(df["label"], df["source_file"], df["file_row"], _totals(df), FR, 42, min_files=3)
    by_file = pd.DataFrame({"f": df["source_file"], "s": s}).groupby("f")["s"].nunique()
    assert (by_file == 1).all()
    assert set(info["method_by_label"].values()) == {"file"}
    for label in df["label"].unique():
        assert set(s[df["label"] == label]) == {"train", "val", "test"}


def test_split_capture_block_split_for_few_files():
    df = _unique_frame()
    m = df["label"] == "XSS"
    df.loc[m, "source_file"] = "XSS/XSS.pcap.csv"
    df.loc[m, "file_row"] = np.arange(m.sum())
    s, info = split_capture(df["label"], df["source_file"], df["file_row"], _totals(df), FR, 42, min_files=3)
    assert info["method_by_label"]["XSS"] == "block" and info["block_split_labels"] == ["XSS"]
    xs = pd.DataFrame({"row": df.loc[m, "file_row"], "s": s[m.to_numpy()]}).sort_values("row")
    # contiguous blocks in capture order: train ... then val ... then test
    order = {"train": 0, "val": 1, "test": 2}
    assert xs["s"].map(order).is_monotonic_increasing
    assert xs["s"].value_counts(normalize=True)["train"] == pytest.approx(0.70, abs=0.02)


def test_overlap_check_detects_cross_split_duplicates():
    df = _unique_frame(60)
    df["S"] = ["train"] * 40 + ["val"] * 10 + ["test"] * 10
    overlap_checks(df, FEATS, "S", 3)  # unique vectors -> passes
    df.loc[59, FEATS] = df.loc[0, FEATS].to_numpy()
    with pytest.raises(AssertionError):
        overlap_checks(df, FEATS, "S", 3)
