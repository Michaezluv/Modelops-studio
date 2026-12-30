from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)


def classification_metrics(y_true, y_pred, y_proba=None) -> dict[str, Any]:
    labels = sorted(list({*map(_to_py, y_true), *map(_to_py, y_pred)}), key=lambda x: str(x))
    average = "binary" if len(labels) == 2 else "weighted"
    pos_label = labels[1] if len(labels) == 2 else None
    kwargs = {"average": average, "zero_division": 0}
    if average == "binary":
        kwargs["pos_label"] = pos_label
    metrics: dict[str, Any] = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, **kwargs)),
        "recall": float(recall_score(y_true, y_pred, **kwargs)),
        "f1": float(f1_score(y_true, y_pred, **kwargs)),
        "confusion_matrix": {
            "labels": [str(x) for x in labels],
            "matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        },
    }
    if y_proba is not None:
        try:
            if len(labels) == 2:
                scores = y_proba[:, 1] if getattr(y_proba, "ndim", 1) == 2 else y_proba
                metrics["roc_auc"] = float(roc_auc_score(y_true, scores))
                metrics["pr_auc"] = float(average_precision_score(y_true, scores))
            else:
                metrics["roc_auc"] = float(roc_auc_score(y_true, y_proba, multi_class="ovr", average="weighted"))
                metrics["pr_auc"] = float(average_precision_score(y_true, y_proba, average="weighted"))
        except Exception:
            metrics["roc_auc"] = None
            metrics["pr_auc"] = None
    else:
        metrics["roc_auc"] = None
        metrics["pr_auc"] = None
    return metrics


def regression_metrics(y_true, y_pred) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mse = float(mean_squared_error(y_true, y_pred))
    mape = None
    if np.all(y_true != 0):
        mape = float(mean_absolute_percentage_error(y_true, y_pred))
    residuals = (y_true - y_pred).tolist()
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_true, y_pred)),
        "mape": mape,
        "residuals_preview": residuals[:100],
        "y_true_preview": y_true[:100].tolist(),
        "y_pred_preview": y_pred[:100].tolist(),
    }


def primary_metric(task_type: str, metrics: dict[str, Any]) -> tuple[str, float]:
    if task_type == "classification":
        if metrics.get("roc_auc") is not None:
            return "roc_auc", float(metrics["roc_auc"])
        return "f1", float(metrics.get("f1") or 0)
    return "r2", float(metrics.get("r2") or 0)


def _to_py(v):
    if hasattr(v, "item"):
        return v.item()
    return v
