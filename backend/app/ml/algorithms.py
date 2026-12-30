from __future__ import annotations

from typing import Any

from sklearn.ensemble import (
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier, XGBRegressor

CLASSIFIERS = {
    "logistic_regression": LogisticRegression,
    "decision_tree": DecisionTreeClassifier,
    "random_forest": RandomForestClassifier,
    "xgboost": XGBClassifier,
}

REGRESSORS = {
    "linear_regression": LinearRegression,
    "random_forest_regressor": RandomForestRegressor,
    "gradient_boosting": GradientBoostingRegressor,
    "xgboost_regressor": XGBRegressor,
}

DEFAULT_HPARAMS: dict[str, dict[str, Any]] = {
    "logistic_regression": {"max_iter": 500},
    "decision_tree": {"max_depth": 8},
    "random_forest": {"n_estimators": 80, "max_depth": 10},
    "xgboost": {"n_estimators": 80, "max_depth": 5, "learning_rate": 0.1, "eval_metric": "logloss"},
    "linear_regression": {},
    "random_forest_regressor": {"n_estimators": 80, "max_depth": 10},
    "gradient_boosting": {"n_estimators": 80, "max_depth": 3},
    "xgboost_regressor": {"n_estimators": 80, "max_depth": 5, "learning_rate": 0.1},
}


def build_estimator(task_type: str, algorithm: str, hyperparameters: dict[str, Any], seed: int):
    catalog = CLASSIFIERS if task_type == "classification" else REGRESSORS
    if algorithm not in catalog:
        raise ValueError(f"Unsupported algorithm '{algorithm}' for task '{task_type}'")
    params = {**DEFAULT_HPARAMS.get(algorithm, {}), **(hyperparameters or {})}
    cls = catalog[algorithm]
    if algorithm in {"random_forest", "random_forest_regressor", "decision_tree", "gradient_boosting"}:
        params.setdefault("random_state", seed)
    if algorithm in {"logistic_regression"}:
        params.setdefault("random_state", seed)
    if algorithm.startswith("xgboost"):
        params.setdefault("random_state", seed)
        params.setdefault("n_jobs", 2)
        params.setdefault("verbosity", 0)
    return cls(**params)
