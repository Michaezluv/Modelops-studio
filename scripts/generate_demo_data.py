"""Generate clearly identified synthetic classification datasets for the demo project."""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data" / "demo"
OUT.mkdir(parents=True, exist_ok=True)


def make_frame(n: int, seed: int, drift: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    tenure = rng.integers(1, 72, n)
    monthly = rng.normal(70 if not drift else 95, 18 if not drift else 25, n).clip(15, 180)
    support = rng.integers(0, 8 if not drift else 14, n)
    contract = rng.choice(["month-to-month", "one-year", "two-year"], n, p=[0.55, 0.25, 0.20] if not drift else [0.75, 0.15, 0.10])
    internet = rng.choice(["dsl", "fiber", "none"], n, p=[0.4, 0.45, 0.15] if not drift else [0.2, 0.7, 0.1])
    paperless = rng.choice(["yes", "no"], n)
    logit = (
        -1.2
        + 0.03 * (monthly - 70)
        + 0.18 * support
        - 0.025 * tenure
        + np.where(contract == "month-to-month", 0.8, -0.4)
        + np.where(internet == "fiber", 0.35, 0.0)
    )
    prob = 1 / (1 + np.exp(-logit))
    churn = (rng.random(n) < prob).astype(int)
    df = pd.DataFrame(
        {
            "customer_id": [f"SYN-{seed}-{i:04d}" for i in range(n)],
            "tenure_months": tenure,
            "monthly_charges": np.round(monthly, 2),
            "support_tickets": support,
            "contract_type": contract,
            "internet_service": internet,
            "paperless_billing": paperless,
            "churn": churn,
        }
    )
    # Inject a few missing values so inspection/validation have something real to report.
    df.loc[rng.choice(n, size=max(3, n // 80), replace=False), "monthly_charges"] = np.nan
    return df


def main() -> None:
    train = make_frame(800, seed=7, drift=False)
    drifted = make_frame(400, seed=99, drift=True)
    train.to_csv(OUT / "synthetic_churn_train.csv", index=False)
    drifted.to_csv(OUT / "synthetic_churn_drifted.csv", index=False)
    (OUT / "README.txt").write_text(
        "SYNTHETIC DATA — generated for ModelOps Studio demo. Not real customer records.\n"
        "synthetic_churn_train.csv: baseline classification dataset (target=churn).\n"
        "synthetic_churn_drifted.csv: second dataset with shifted charges, tickets, and contract mix.\n"
    )
    print(f"Wrote demo CSVs to {OUT}")


if __name__ == "__main__":
    main()
