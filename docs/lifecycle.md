# Model lifecycle

1. **Ingest** a CSV. The platform stores a new dataset version and computes schema, missingness, duplicates, distributions, outliers, and correlations.
2. **Configure** target, features, and train/test split.
3. **Validate** with editable rules. Failed checks are reported; records are retained.
4. **Train** in a background job with algorithm, seed, CV, hyperparameters, and preprocessing.
5. **Track** params, metrics, and artefacts in MLflow and the experiments table. Only measured results are stored.
6. **Evaluate** with task-specific metrics, confusion matrix or residuals, feature importance, CV, and learning curves where practical.
7. **Register** a version in Development.
8. **Promote** through Staging to Production only if validation and metric requirements pass.
9. **Deploy** to the serving service. Status becomes `running` only after health succeeds.
10. **Predict** through the playground or REST API. Inputs must match the registered schema.
11. **Monitor** live traffic.
12. **Detect drift** against a reference dataset.
13. **Retrain** manually or on a schedule, compare candidate vs production, and require approval. Production is not replaced because training finished.
