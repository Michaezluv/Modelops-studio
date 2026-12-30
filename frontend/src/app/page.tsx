"use client";

import { useEffect, useState } from "react";
import Shell, { useWorkspaceId } from "@/components/Shell";
import { ExperimentMetricChart } from "@/components/Results";
import { Empty, ErrorBox, Loading } from "@/components/Status";
import { api } from "@/lib/api";
import { metricLabel } from "@/lib/format";

export default function OverviewPage() {
  const ws = useWorkspaceId();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!ws) return;
    api(`/api/overview?workspace_id=${ws}`).then(setData).catch((e) => setError(e.message));
  }, [ws]);

  const cards = data
    ? [
        ["Projects", data.projects],
        ["Datasets", data.datasets],
        ["Experiments", data.experiments],
        ["Registered models", data.registered_models],
        ["Production deployments", data.production_deployments],
        ["Prediction requests", data.prediction_requests],
        ["Failed training runs", data.failed_training_runs],
        ["Drift alerts", data.drift_alerts],
      ]
    : [];

  const chart = (data?.experiment_comparison || []).map((e: any) => ({
    label: e.name || e.algorithm,
    algorithm: e.algorithm,
    value: e.metric?.value ?? 0,
  }));
  const metricName = data?.experiment_comparison?.[0]?.metric?.name;

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Overview</h1>
      {!ws || (!data && !error) ? <Loading /> : null}
      {error && <ErrorBox error={error} />}
      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {cards.map(([label, value]) => (
              <div key={String(label)} className="card">
                <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
                <div className="mt-2 text-3xl font-semibold">{value as number}</div>
              </div>
            ))}
          </div>
          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">
                Experiment comparison ({metricLabel(metricName)} by run)
              </div>
              {chart.length === 0 ? (
                <Empty label="No experiments yet. Train a model to populate this chart." />
              ) : (
                <ExperimentMetricChart rows={chart} metricName={metricName} />
              )}
            </div>
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Deployment status</div>
              {(data.deployment_status || []).length === 0 ? (
                <Empty label="No deployments yet." />
              ) : (
                <ul className="space-y-2 text-sm">
                  {data.deployment_status.map((d: any) => (
                    <li key={d.id} className="flex justify-between border-b border-line/50 py-2">
                      <span>{d.name}</span>
                      <span>{d.healthy ? "running" : d.status}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </>
      )}
    </Shell>
  );
}
