from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def population_stability_index(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    expected = expected[~np.isnan(expected)]
    actual = actual[~np.isnan(actual)]
    if len(expected) == 0 or len(actual) == 0:
        return 0.0
    quantiles = np.linspace(0, 100, bins + 1)
    cuts = np.unique(np.percentile(expected, quantiles))
    if len(cuts) < 3:
        return 0.0
    e_counts, _ = np.histogram(expected, bins=cuts)
    a_counts, _ = np.histogram(actual, bins=cuts)
    e_perc = e_counts / max(e_counts.sum(), 1)
    a_perc = a_counts / max(a_counts.sum(), 1)
    e_perc = np.clip(e_perc, 1e-6, None)
    a_perc = np.clip(a_perc, 1e-6, None)
    return float(np.sum((a_perc - e_perc) * np.log(a_perc / e_perc)))


def detect_drift(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    thresholds: dict[str, Any],
    reference_preds: np.ndarray | None = None,
    current_preds: np.ndarray | None = None,
) -> dict[str, Any]:
    psi_th = float(thresholds.get("psi", 0.2))
    ks_p = float(thresholds.get("ks_pvalue", 0.05))
    chi_p = float(thresholds.get("chi2_pvalue", 0.05))
    miss_delta = float(thresholds.get("missing_delta", 0.1))
    pred_psi_th = float(thresholds.get("prediction_psi", 0.2))

    features = []
    drifted = []
    common = [c for c in reference.columns if c in current.columns]
    missing_ref = set(reference.columns) - set(current.columns)
    extra = set(current.columns) - set(reference.columns)

    for col in common:
        ref_s, cur_s = reference[col], current[col]
        miss_r, miss_c = float(ref_s.isna().mean()), float(cur_s.isna().mean())
        missing_drift = abs(miss_c - miss_r) >= miss_delta
        item: dict[str, Any] = {
            "feature": str(col),
            "missing_reference": miss_r,
            "missing_current": miss_c,
            "missing_drift": missing_drift,
        }
        if pd.api.types.is_numeric_dtype(ref_s) and pd.api.types.is_numeric_dtype(cur_s):
            a = pd.to_numeric(ref_s, errors="coerce").dropna().to_numpy()
            b = pd.to_numeric(cur_s, errors="coerce").dropna().to_numpy()
            ks_stat, ks_pvalue = (0.0, 1.0)
            if len(a) and len(b):
                ks_stat, ks_pvalue = stats.ks_2samp(a, b)
            psi = population_stability_index(a, b)
            feature_drift = bool(psi >= psi_th or ks_pvalue < ks_p or missing_drift)
            item.update(
                {
                    "type": "numeric",
                    "test": "ks_2samp+psi",
                    "ks_statistic": float(ks_stat),
                    "ks_pvalue": float(ks_pvalue),
                    "psi": psi,
                    "drifted": feature_drift,
                }
            )
        else:
            ref_counts = ref_s.fillna("__MISSING__").astype(str).value_counts()
            cur_counts = cur_s.fillna("__MISSING__").astype(str).value_counts()
            cats = sorted(set(ref_counts.index) | set(cur_counts.index))
            ref_vec = np.array([ref_counts.get(c, 0) for c in cats], dtype=float)
            cur_vec = np.array([cur_counts.get(c, 0) for c in cats], dtype=float)
            chi_stat, chi_pvalue = (0.0, 1.0)
            if ref_vec.sum() and cur_vec.sum() and len(cats) > 1:
                table = np.vstack([ref_vec, cur_vec])
                try:
                    chi_stat, chi_pvalue, _, _ = stats.chi2_contingency(table)
                except ValueError:
                    chi_stat, chi_pvalue = 0.0, 1.0
            feature_drift = bool(chi_pvalue < chi_p or missing_drift)
            item.update(
                {
                    "type": "categorical",
                    "test": "chi2_contingency",
                    "chi2_statistic": float(chi_stat),
                    "chi2_pvalue": float(chi_pvalue),
                    "drifted": feature_drift,
                }
            )
        features.append(item)
        if item["drifted"]:
            drifted.append(item["feature"])

    prediction_drift = None
    if reference_preds is not None and current_preds is not None:
        rp = np.asarray(reference_preds, dtype=float)
        cp = np.asarray(current_preds, dtype=float)
        psi = population_stability_index(rp, cp)
        ks_stat, ks_pvalue = stats.ks_2samp(rp, cp) if len(rp) and len(cp) else (0.0, 1.0)
        prediction_drift = {
            "psi": psi,
            "ks_statistic": float(ks_stat),
            "ks_pvalue": float(ks_pvalue),
            "drifted": bool(psi >= pred_psi_th or ks_pvalue < ks_p),
            "test": "ks_2samp+psi",
        }

    status = "ok"
    if drifted or (prediction_drift and prediction_drift["drifted"]) or missing_ref or extra:
        status = "drifted" if len(drifted) >= 1 or (prediction_drift and prediction_drift["drifted"]) else "warning"

    investigation = [
        "Compare reference and current feature distributions for the flagged columns.",
        "Check whether missing-value rates changed because of upstream ingestion issues.",
        "Inspect prediction volume and latency in Monitoring before attributing quality loss.",
        "Measured model performance drift can only be confirmed when ground-truth labels exist.",
        "If drift is confirmed, start a retraining job on a newer dataset version and require approval before production promotion.",
    ]
    return {
        "status": status,
        "affected_features": drifted,
        "features": features,
        "schema": {"missing_in_current": sorted(missing_ref), "unexpected_in_current": sorted(extra)},
        "prediction_distribution": prediction_drift,
        "performance_drift": {
            "available": False,
            "reason": "Measured performance drift is not claimed without labels on current data.",
        },
        "investigation_steps": investigation,
        "thresholds": thresholds,
    }
