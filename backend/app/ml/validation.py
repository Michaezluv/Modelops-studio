from __future__ import annotations

from typing import Any

import pandas as pd


DEFAULT_RULES: dict[str, Any] = {
    "max_missing_fraction": 0.3,
    "allow_duplicate_rows": False,
    "expected_columns": [],
    "column_types": {},
    "allowed_categories": {},
    "numeric_ranges": {},
    "target_column": None,
    "leakage_correlation_threshold": 0.98,
    "fail_on_schema_change": True,
}


def validate_dataframe(
    df: pd.DataFrame,
    rules: dict[str, Any],
    previous_schema: dict[str, Any] | None = None,
) -> dict[str, Any]:
    merged = {**DEFAULT_RULES, **(rules or {})}
    checks: list[dict[str, Any]] = []

    missing_frac = {str(c): float(df[c].isna().mean()) for c in df.columns}
    bad_missing = {c: v for c, v in missing_frac.items() if v > merged["max_missing_fraction"]}
    checks.append(
        {
            "name": "missing_values",
            "passed": len(bad_missing) == 0,
            "severity": "error" if bad_missing else "info",
            "details": {"fractions": missing_frac, "violations": bad_missing, "threshold": merged["max_missing_fraction"]},
            "message": "Missing-value fractions exceed threshold" if bad_missing else "Missing values within threshold",
        }
    )

    expected = merged.get("expected_columns") or []
    unexpected = [str(c) for c in df.columns if expected and str(c) not in expected]
    missing_cols = [c for c in expected if c not in df.columns]
    checks.append(
        {
            "name": "unexpected_columns",
            "passed": not unexpected and not missing_cols,
            "severity": "error" if unexpected or missing_cols else "info",
            "details": {"unexpected": unexpected, "missing": missing_cols, "expected": expected},
            "message": "Column set does not match expected schema"
            if unexpected or missing_cols
            else "Columns match expected schema or no expected schema configured",
        }
    )

    type_issues = []
    for col, expected_type in (merged.get("column_types") or {}).items():
        if col not in df.columns:
            type_issues.append({"column": col, "issue": "missing"})
            continue
        series = df[col]
        if expected_type == "numeric" and not pd.api.types.is_numeric_dtype(series):
            coerced = pd.to_numeric(series, errors="coerce")
            bad = int(coerced.isna().sum() - series.isna().sum())
            if bad > 0:
                type_issues.append({"column": col, "issue": "not_numeric", "invalid_count": bad})
        if expected_type == "categorical" and pd.api.types.is_numeric_dtype(series) and series.nunique() > 20:
            type_issues.append({"column": col, "issue": "expected_categorical"})
    checks.append(
        {
            "name": "incorrect_types",
            "passed": len(type_issues) == 0,
            "severity": "error" if type_issues else "info",
            "details": {"issues": type_issues},
            "message": "Type mismatches detected" if type_issues else "Column types match configured rules",
        }
    )

    dup_count = int(df.duplicated().sum())
    dup_ok = merged["allow_duplicate_rows"] or dup_count == 0
    checks.append(
        {
            "name": "duplicates",
            "passed": dup_ok,
            "severity": "warning" if not dup_ok else "info",
            "details": {"duplicate_rows": dup_count, "note": "Duplicate records are reported and retained"},
            "message": f"{dup_count} duplicate rows detected" if dup_count else "No duplicate rows",
        }
    )

    cat_issues = []
    for col, allowed in (merged.get("allowed_categories") or {}).items():
        if col not in df.columns:
            continue
        values = set(df[col].dropna().astype(str).unique())
        invalid = sorted(values - set(map(str, allowed)))
        if invalid:
            cat_issues.append({"column": col, "invalid_values": invalid[:50], "invalid_count": len(invalid)})
    checks.append(
        {
            "name": "invalid_categoricals",
            "passed": len(cat_issues) == 0,
            "severity": "error" if cat_issues else "info",
            "details": {"issues": cat_issues},
            "message": "Invalid categorical values found" if cat_issues else "Categorical values are within allowed sets",
        }
    )

    range_issues = []
    for col, bounds in (merged.get("numeric_ranges") or {}).items():
        if col not in df.columns:
            continue
        series = pd.to_numeric(df[col], errors="coerce")
        lo, hi = bounds.get("min"), bounds.get("max")
        mask = pd.Series(False, index=series.index)
        if lo is not None:
            mask = mask | (series < lo)
        if hi is not None:
            mask = mask | (series > hi)
        count = int(mask.fillna(False).sum())
        if count:
            range_issues.append({"column": col, "out_of_range": count, "min": lo, "max": hi})
    checks.append(
        {
            "name": "numerical_ranges",
            "passed": len(range_issues) == 0,
            "severity": "error" if range_issues else "info",
            "details": {"issues": range_issues},
            "message": "Numeric range violations found" if range_issues else "Numeric values are within configured ranges",
        }
    )

    leakage = []
    target = merged.get("target_column")
    threshold = float(merged.get("leakage_correlation_threshold") or 0.98)
    if target and target in df.columns and pd.api.types.is_numeric_dtype(df[target]):
        for col in df.columns:
            if col == target or not pd.api.types.is_numeric_dtype(df[col]):
                continue
            pair = df[[col, target]].dropna()
            if len(pair) < 5:
                continue
            corr = float(pair[col].corr(pair[target]))
            if abs(corr) >= threshold:
                leakage.append({"column": col, "correlation": corr})
    if target and target in df.columns:
        for col in df.columns:
            if col == target:
                continue
            if df[col].equals(df[target]):
                leakage.append({"column": col, "reason": "identical_to_target"})
    checks.append(
        {
            "name": "target_leakage",
            "passed": len(leakage) == 0,
            "severity": "error" if leakage else "info",
            "details": {"suspects": leakage, "threshold": threshold},
            "message": "Possible target leakage detected" if leakage else "No obvious target leakage detected",
        }
    )

    schema_changes = []
    if previous_schema and merged.get("fail_on_schema_change"):
        prev_cols = {c["name"]: c for c in previous_schema.get("columns", [])}
        curr_cols = {str(c): str(df[c].dtype) for c in df.columns}
        for name, meta in prev_cols.items():
            if name not in curr_cols:
                schema_changes.append({"column": name, "change": "removed"})
            elif meta.get("dtype") and meta["dtype"] != curr_cols[name]:
                schema_changes.append(
                    {"column": name, "change": "dtype", "from": meta.get("dtype"), "to": curr_cols[name]}
                )
        for name in curr_cols:
            if name not in prev_cols:
                schema_changes.append({"column": name, "change": "added"})
    checks.append(
        {
            "name": "schema_changes",
            "passed": len(schema_changes) == 0,
            "severity": "error" if schema_changes else "info",
            "details": {"changes": schema_changes},
            "message": "Schema changed versus previous version" if schema_changes else "No schema changes detected",
        }
    )

    failed = [c for c in checks if not c["passed"] and c["severity"] == "error"]
    warnings = [c for c in checks if not c["passed"] and c["severity"] == "warning"]
    status = "failed" if failed else ("warning" if warnings else "passed")
    return {
        "status": status,
        "summary": {
            "row_count": int(len(df)),
            "failed_checks": len(failed),
            "warning_checks": len(warnings),
            "passed_checks": len([c for c in checks if c["passed"]]),
            "records_retained": True,
            "note": "Problematic records are reported and retained; they are never silently discarded.",
        },
        "checks": checks,
    }
