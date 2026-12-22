"""Environment smoke test: every runtime dependency imports and does a tiny bit of real work."""

import importlib

import numpy as np
import pytest

PACKAGES = ["numpy", "pandas", "pyarrow", "sklearn", "xgboost", "matplotlib", "plotly", "streamlit",
            "paho.mqtt.client", "psutil"]


@pytest.mark.parametrize("name", PACKAGES)
def test_import(name):
    mod = importlib.import_module(name)
    print(name, getattr(mod, "__version__", "n/a"))


def test_tiny_fits():
    from sklearn.ensemble import IsolationForest, RandomForestClassifier
    from xgboost import XGBClassifier

    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, 4)).astype(np.float32)
    y = (X[:, 0] > 0).astype(int)
    assert RandomForestClassifier(n_estimators=10, random_state=0).fit(X, y).score(X, y) > 0.9
    assert XGBClassifier(n_estimators=10, tree_method="hist", device="cpu").fit(X, y).score(X, y) > 0.9
    assert IsolationForest(n_estimators=20, random_state=0).fit(X).decision_function(X).shape == (200,)


def test_parquet_roundtrip(tmp_path):
    import pandas as pd

    df = pd.DataFrame({"a": np.arange(5, dtype=np.float32), "s": pd.Categorical(list("abcab"))})
    df.to_parquet(tmp_path / "x.parquet")
    assert pd.read_parquet(tmp_path / "x.parquet").equals(df)


def test_paho_v2_api():
    import paho.mqtt.client as mqtt

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="smoke", protocol=mqtt.MQTTv311)
    assert c is not None
