# Monitoring

The Monitoring page reads prediction logs written by the serving service.

Measured fields:

- prediction volume
- latency (average and p95)
- error rate
- model version
- feature and prediction distributions
- missing features and schema mismatches

**Measured performance** (for example accuracy) is shown only when prediction logs include labels.

**Proxy indicators** are labelled as such. Volume, latency, error rate, missingness, and distribution shift do not by themselves prove that model quality changed.

Prometheus-compatible metrics are exposed at `/metrics` on the backend and serving services.

Drift detection compares a reference dataset with a current dataset or recent prediction inputs using KS, chi-square, PSI, and missing-value deltas. Reports include status, affected features, statistical tests, scores, detection time, and investigation steps.
