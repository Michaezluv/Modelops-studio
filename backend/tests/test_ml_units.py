import pandas as pd

from app.ml.drift import detect_drift
from app.ml.metrics import classification_metrics, regression_metrics
from app.ml.train import train_model
from app.ml.validation import validate_dataframe


def test_classification_and_regression_metrics():
    m = classification_metrics([0, 1, 1, 0], [0, 1, 0, 0], y_proba=[[0.8, 0.2], [0.1, 0.9], [0.6, 0.4], [0.7, 0.3]])
    assert 0 <= m["accuracy"] <= 1
    assert "confusion_matrix" in m
    r = regression_metrics([1.0, 2.0, 3.0], [1.1, 1.9, 3.2])
    assert r["rmse"] >= 0
    assert r["r2"] <= 1


def test_training_produces_real_metrics():
    df = pd.DataFrame(
        {
            "x1": [0, 1, 0, 1, 0, 1, 0, 1, 1, 0],
            "x2": [1, 2, 1, 3, 1, 2, 0, 4, 3, 1],
            "y": [0, 1, 0, 1, 0, 1, 0, 1, 1, 0],
        }
    )
    result = train_model(
        df,
        {
            "task_type": "classification",
            "algorithm": "logistic_regression",
            "target_column": "y",
            "feature_columns": ["x1", "x2"],
            "test_size": 0.3,
            "random_seed": 1,
            "cv_folds": 2,
            "hyperparameters": {},
            "preprocessing": {"missing_numeric": "median", "scaling": "standard", "encoding": "onehot"},
        },
    )
    assert "accuracy" in result["metrics"]
    assert result["artefact_bytes"]
    assert result["primary_metric"]["value"] is not None


def test_validation_and_drift_units():
    df = pd.DataFrame({"a": [1, 2, None], "b": ["x", "y", "x"], "target": [0, 1, 0]})
    report = validate_dataframe(df, {"target_column": "target", "max_missing_fraction": 0.5})
    assert report["summary"]["records_retained"] is True
    drifted = detect_drift(
        pd.DataFrame({"a": [1, 2, 3, 4, 5] * 10, "b": ["x"] * 50}),
        pd.DataFrame({"a": [10, 11, 12, 13, 14] * 10, "b": ["z"] * 50}),
        {"psi": 0.1, "ks_pvalue": 0.05, "chi2_pvalue": 0.05, "missing_delta": 0.1, "prediction_psi": 0.2},
    )
    assert drifted["status"] in {"drifted", "warning"}
    assert drifted["performance_drift"]["available"] is False
