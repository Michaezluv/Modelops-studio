from __future__ import annotations

import io
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.model_selection import cross_val_score, learning_curve, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from app.ml.algorithms import build_estimator
from app.ml.metrics import classification_metrics, primary_metric, regression_metrics


def _encoder(kind: str):
    if kind == "ordinal":
        return OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    return OneHotEncoder(handle_unknown="ignore", sparse_output=False)


def build_preprocessor(df: pd.DataFrame, features: list[str], preprocessing: dict[str, Any]) -> tuple[ColumnTransformer, list[str], list[str]]:
    numeric, categorical = [], []
    for col in features:
        if pd.api.types.is_numeric_dtype(df[col]):
            numeric.append(col)
        else:
            categorical.append(col)
    num_steps = [("imputer", SimpleImputer(strategy=preprocessing.get("missing_numeric", "median")))]
    if preprocessing.get("scaling", "standard") == "standard":
        num_steps.append(("scaler", StandardScaler()))
    cat_steps = [
        ("imputer", SimpleImputer(strategy=preprocessing.get("missing_categorical", "most_frequent"))),
        ("encoder", _encoder(preprocessing.get("encoding", "onehot"))),
    ]
    transformers = []
    if numeric:
        transformers.append(("num", Pipeline(num_steps), numeric))
    if categorical:
        transformers.append(("cat", Pipeline(cat_steps), categorical))
    pre = ColumnTransformer(transformers, remainder="drop")
    return pre, numeric, categorical


def train_model(df: pd.DataFrame, config: dict[str, Any]) -> dict[str, Any]:
    target = config["target_column"]
    features = list(config["feature_columns"])
    missing = [c for c in features + [target] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    extra_unused = [c for c in df.columns if c not in features and c != target]

    work = df[features + [target]].copy()
    y = work[target]
    X = work[features]
    task_type = config["task_type"]
    seed = int(config.get("random_seed", 42))
    test_size = float(config.get("test_size", 0.2))
    stratify = y if task_type == "classification" and y.nunique() > 1 and y.value_counts().min() >= 2 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=seed, stratify=stratify
    )

    preprocessor, numeric, categorical = build_preprocessor(df, features, config.get("preprocessing") or {})
    estimator = build_estimator(task_type, config["algorithm"], config.get("hyperparameters") or {}, seed)
    pipe = Pipeline([("preprocess", preprocessor), ("model", estimator)])
    pipe.fit(X_train, y_train)

    y_pred = pipe.predict(X_test)
    y_proba = None
    if task_type == "classification" and hasattr(pipe, "predict_proba"):
        try:
            y_proba = pipe.predict_proba(X_test)
        except Exception:
            y_proba = None

    if task_type == "classification":
        metrics = classification_metrics(y_test, y_pred, y_proba)
    else:
        metrics = regression_metrics(y_test, y_pred)

    cv_folds = int(config.get("cv_folds") or 0)
    cv_results = None
    if cv_folds and cv_folds >= 2:
        scoring = "roc_auc" if task_type == "classification" and y.nunique() == 2 else (
            "f1_weighted" if task_type == "classification" else "r2"
        )
        try:
            scores = cross_val_score(pipe, X, y, cv=cv_folds, scoring=scoring)
            cv_results = {
                "scoring": scoring,
                "folds": cv_folds,
                "scores": [float(s) for s in scores],
                "mean": float(np.mean(scores)),
                "std": float(np.std(scores)),
            }
        except Exception as exc:
            cv_results = {"error": str(exc)}

    importance = []
    try:
        perm = permutation_importance(pipe, X_test, y_test, n_repeats=5, random_state=seed, n_jobs=1)
        importance = [
            {"feature": features[i], "importance": float(perm.importances_mean[i])}
            for i in range(len(features))
        ]
        importance.sort(key=lambda x: abs(x["importance"]), reverse=True)
    except Exception:
        model = pipe.named_steps["model"]
        if hasattr(model, "feature_importances_"):
            importance = [{"feature": f"transformed_{i}", "importance": float(v)} for i, v in enumerate(model.feature_importances_)]

    curve = None
    try:
        sizes, train_scores, val_scores = learning_curve(
            pipe,
            X,
            y,
            cv=min(3, max(2, cv_folds or 3)),
            train_sizes=np.linspace(0.3, 1.0, 4),
            scoring="accuracy" if task_type == "classification" else "r2",
        )
        curve = {
            "train_sizes": [int(s) for s in sizes],
            "train_mean": [float(x) for x in np.mean(train_scores, axis=1)],
            "val_mean": [float(x) for x in np.mean(val_scores, axis=1)],
        }
    except Exception:
        curve = None

    error_analysis = {
        "n_test": int(len(y_test)),
        "sample": [
            {"y_true": _jsonable(y_test.iloc[i]), "y_pred": _jsonable(y_pred[i])}
            for i in range(min(50, len(y_test)))
        ],
    }

    buf = io.BytesIO()
    joblib.dump(
        {
            "pipeline": pipe,
            "features": features,
            "target": target,
            "task_type": task_type,
            "algorithm": config["algorithm"],
            "classes": [str(c) for c in getattr(pipe.named_steps["model"], "classes_", [])],
        },
        buf,
    )
    metric_name, metric_value = primary_metric(task_type, metrics)
    return {
        "metrics": metrics,
        "cv": cv_results,
        "feature_importance": importance,
        "learning_curve": curve,
        "error_analysis": error_analysis,
        "primary_metric": {"name": metric_name, "value": metric_value},
        "artefact_bytes": buf.getvalue(),
        "feature_schema": {
            "features": [
                {
                    "name": f,
                    "type": "numeric" if f in numeric else "categorical",
                }
                for f in features
            ],
            "target": target,
            "task_type": task_type,
        },
        "unused_columns": extra_unused,
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }


def _jsonable(v):
    if hasattr(v, "item"):
        return v.item()
    return v if not isinstance(v, (np.floating, np.integer)) else v.item()
