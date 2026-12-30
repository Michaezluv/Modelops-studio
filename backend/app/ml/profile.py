from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def infer_schema(df: pd.DataFrame) -> dict[str, Any]:
    columns = []
    for col in df.columns:
        series = df[col]
        dtype = str(series.dtype)
        inferred = "numeric" if pd.api.types.is_numeric_dtype(series) else "categorical"
        if pd.api.types.is_bool_dtype(series):
            inferred = "boolean"
        columns.append(
            {
                "name": str(col),
                "dtype": dtype,
                "inferred_type": inferred,
                "nullable": bool(series.isna().any()),
            }
        )
    return {"columns": columns}


def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    n_rows, n_cols = df.shape
    missing = {str(c): int(df[c].isna().sum()) for c in df.columns}
    duplicate_rows = int(df.duplicated().sum())
    distributions: dict[str, Any] = {}
    outliers: dict[str, Any] = {}
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            clean = series.dropna()
            if len(clean) == 0:
                distributions[str(col)] = {"type": "numeric", "count": 0}
                continue
            q1, q3 = float(clean.quantile(0.25)), float(clean.quantile(0.75))
            iqr = q3 - q1
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            outlier_count = int(((clean < lower) | (clean > upper)).sum())
            hist_counts, hist_edges = np.histogram(clean, bins=min(12, max(5, int(np.sqrt(len(clean))))))
            distributions[str(col)] = {
                "type": "numeric",
                "count": int(clean.count()),
                "mean": float(clean.mean()),
                "std": float(clean.std()) if len(clean) > 1 else 0.0,
                "min": float(clean.min()),
                "max": float(clean.max()),
                "p25": q1,
                "p50": float(clean.median()),
                "p75": q3,
                "histogram": {
                    "counts": [int(x) for x in hist_counts.tolist()],
                    "edges": [float(x) for x in hist_edges.tolist()],
                },
            }
            outliers[str(col)] = {
                "method": "iqr",
                "count": outlier_count,
                "lower": lower,
                "upper": upper,
            }
        else:
            vc = series.fillna("__MISSING__").astype(str).value_counts().head(20)
            distributions[str(col)] = {
                "type": "categorical",
                "unique": int(series.nunique(dropna=True)),
                "top": [{"value": str(k), "count": int(v)} for k, v in vc.items()],
            }

    numeric_df = df.select_dtypes(include=[np.number])
    correlations: dict[str, Any] = {}
    if numeric_df.shape[1] >= 2:
        corr = numeric_df.corr(numeric_only=True).fillna(0)
        correlations = {
            "columns": [str(c) for c in corr.columns],
            "matrix": [[float(v) for v in row] for row in corr.values.tolist()],
        }

    return {
        "row_count": int(n_rows),
        "column_count": int(n_cols),
        "missing_values": missing,
        "missing_total": int(sum(missing.values())),
        "duplicate_rows": duplicate_rows,
        "distributions": distributions,
        "outliers": outliers,
        "correlations": correlations,
        "preview": df.head(25).replace({np.nan: None}).to_dict(orient="records"),
        "columns": [str(c) for c in df.columns],
    }
