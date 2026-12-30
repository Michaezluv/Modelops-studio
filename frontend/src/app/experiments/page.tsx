"use client";

import { FormEvent, useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Shell, { useProjectId } from "@/components/Shell";
import {
  ChartTooltip,
  ConfusionMatrixView,
  CrossValidationTable,
  ErrorAnalysisTable,
  ExperimentMetricChart,
  FeatureImportanceBars,
  MetricsTable,
} from "@/components/Results";
import { Badge, Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";
import { formatMetric, metricLabel } from "@/lib/format";

export default function ExperimentsPage() {
  const projectId = useProjectId();
  const [jobs, setJobs] = useState<any[]>([]);
  const [experiments, setExperiments] = useState<any[] | null>(null);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [form, setForm] = useState({
    name: "rf-baseline",
    task_type: "classification",
    algorithm: "random_forest",
    dataset_version_id: "",
    target_column: "churn",
    feature_columns: "tenure_months,monthly_charges,support_tickets,contract_type,internet_service,paperless_billing",
    test_size: 0.2,
    random_seed: 42,
    cv_folds: 3,
  });

  function load() {
    if (!projectId) return;
    api<any[]>(`/api/training-jobs?project_id=${projectId}`).then(setJobs).catch((e) => setError(e.message));
    api<any[]>(`/api/experiments?project_id=${projectId}`).then(setExperiments).catch((e) => setError(e.message));
    api<any[]>(`/api/datasets?project_id=${projectId}`).then((rows) => {
      setDatasets(rows);
      if (!form.dataset_version_id && rows[0]?.versions[0]) {
        setForm((f) => ({ ...f, dataset_version_id: rows[0].versions[0].id }));
      }
    });
  }
  useEffect(load, [projectId]);
  useEffect(() => {
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [projectId]);

  async function train(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await api("/api/training-jobs", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          ...form,
          feature_columns: form.feature_columns.split(",").map((s) => s.trim()),
          hyperparameters: {},
          preprocessing: {
            missing_numeric: "median",
            missing_categorical: "most_frequent",
            encoding: "onehot",
            scaling: "standard",
          },
        }),
      });
      setOk("Training job queued");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function choose(exp: any) {
    await api(`/api/experiments/${exp.id}/select`, { method: "POST", body: JSON.stringify({ criteria: "highest primary metric" }) });
    setOk(`Selected ${exp.name} using highest primary metric`);
    load();
  }

  const compare = (experiments || []).map((e) => ({
    label: e.name,
    algorithm: e.algorithm,
    value: e.evaluation?.primary_metric?.value ?? 0,
  }));
  const metricName = experiments?.[0]?.evaluation?.primary_metric?.name;

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Experiments</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      <form onSubmit={train} className="card mb-4 grid gap-3 md:grid-cols-3">
        <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <select className="input" value={form.algorithm} onChange={(e) => setForm({ ...form, algorithm: e.target.value })}>
          {["logistic_regression", "decision_tree", "random_forest", "xgboost", "linear_regression", "random_forest_regressor", "gradient_boosting", "xgboost_regressor"].map((a) => (
            <option key={a}>{a}</option>
          ))}
        </select>
        <select className="input" value={form.task_type} onChange={(e) => setForm({ ...form, task_type: e.target.value })}>
          <option>classification</option>
          <option>regression</option>
        </select>
        <select className="input" value={form.dataset_version_id} onChange={(e) => setForm({ ...form, dataset_version_id: e.target.value })}>
          {datasets.flatMap((d) => d.versions.map((v: any) => (
            <option key={v.id} value={v.id}>{d.name} v{v.version}</option>
          )))}
        </select>
        <input className="input" value={form.target_column} onChange={(e) => setForm({ ...form, target_column: e.target.value })} />
        <input className="input" value={form.feature_columns} onChange={(e) => setForm({ ...form, feature_columns: e.target.value })} />
        <button className="btn">Start training job</button>
      </form>
      <div className="card mb-4">
        <div className="mb-2 text-sm text-slate-400">Training jobs</div>
        {jobs.map((j) => (
          <div key={j.id} className="flex justify-between border-b border-line/40 py-2 text-sm">
            <span>{j.name} · {j.algorithm}</span>
            <Badge value={j.status} />
          </div>
        ))}
      </div>
      {!experiments ? <Loading /> : experiments.length === 0 ? <Empty label="No completed experiments yet." /> : (
        <>
          <div className="card mb-4">
            <div className="mb-2 text-sm text-slate-400">
              Metric comparison ({metricLabel(metricName)} by run)
            </div>
            <ExperimentMetricChart rows={compare} metricName={metricName} />
          </div>
          <div className="card overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Algorithm</th>
                  <th>Primary metric</th>
                  <th>Selected</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {experiments.map((e) => (
                  <tr key={e.id}>
                    <td>{e.name}</td>
                    <td>{e.algorithm}</td>
                    <td>
                      {metricLabel(e.evaluation?.primary_metric?.name)}:{" "}
                      {formatMetric(e.evaluation?.primary_metric?.value ?? 0)}
                    </td>
                    <td>{e.selected ? e.selection_criteria : ""}</td>
                    <td className="space-x-2">
                      <button className="btn-secondary" onClick={() => setSelected(e)}>Evaluate</button>
                      <button className="btn" onClick={() => choose(e)}>Select</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {selected && (
        <div className="mt-4 space-y-4">
          <div className="text-sm text-slate-400">
            Evaluation for {selected.name} · {selected.algorithm}
            {selected.evaluation?.n_train != null ? ` · train ${selected.evaluation.n_train}` : ""}
            {selected.evaluation?.n_test != null ? ` · test ${selected.evaluation.n_test}` : ""}
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Measured metrics</div>
              <MetricsTable metrics={selected.metrics} />
            </div>
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Confusion matrix</div>
              <ConfusionMatrixView data={selected.metrics?.confusion_matrix} />
            </div>
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Feature importance</div>
              <FeatureImportanceBars rows={selected.evaluation?.feature_importance} />
            </div>
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Cross-validation</div>
              <CrossValidationTable cv={selected.evaluation?.cv} />
            </div>
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Error analysis</div>
              <ErrorAnalysisTable analysis={selected.evaluation?.error_analysis} />
            </div>
            <div className="card h-80">
              <div className="mb-2 text-sm text-slate-400">Learning curve</div>
              {selected.evaluation?.learning_curve ? (
                <ResponsiveContainer width="100%" height="90%">
                  <LineChart data={selected.evaluation.learning_curve.train_sizes.map((s: number, i: number) => ({
                    size: s,
                    train: selected.evaluation.learning_curve.train_mean[i],
                    val: selected.evaluation.learning_curve.val_mean[i],
                    label: `n=${s}`,
                  }))}>
                    <CartesianGrid stroke="#243049" />
                    <XAxis dataKey="size" stroke="#94a3b8" />
                    <YAxis stroke="#94a3b8" tickFormatter={(v) => formatMetric(v, 2)} />
                    <Tooltip content={<ChartTooltip />} />
                    <Line dataKey="train" name="train" stroke="#3b82f6" />
                    <Line dataKey="val" name="validation" stroke="#22c55e" />
                  </LineChart>
                </ResponsiveContainer>
              ) : <Empty label="Learning curve not available for this run." />}
            </div>
          </div>
        </div>
      )}
    </Shell>
  );
}
