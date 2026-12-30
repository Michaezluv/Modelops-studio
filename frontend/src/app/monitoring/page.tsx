"use client";

import { useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Shell, { useProjectId } from "@/components/Shell";
import {
  ChartTooltip,
  CountBars,
  FeatureDistributionTable,
  MeasuredPerformance,
  ProxyIndicators,
} from "@/components/Results";
import { Empty, ErrorBox, Loading } from "@/components/Status";
import { api } from "@/lib/api";
import { formatLatency, formatPercent } from "@/lib/format";

export default function MonitoringPage() {
  const projectId = useProjectId();
  const [deps, setDeps] = useState<any[]>([]);
  const [depId, setDepId] = useState("");
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!projectId) return;
    api<any[]>(`/api/deployments?project_id=${projectId}`).then((rows) => {
      setDeps(rows);
      if (rows[0]) setDepId(rows[0].id);
    });
  }, [projectId]);

  useEffect(() => {
    if (!depId) return;
    api(`/api/monitoring/${depId}`).then(setData).catch((e) => setError(e.message));
  }, [depId]);

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Monitoring</h1>
      {error && <ErrorBox error={error} />}
      {deps.length === 0 ? <Empty label="No deployments to monitor." /> : (
        <>
          <select className="input mb-4 max-w-md" value={depId} onChange={(e) => setDepId(e.target.value)}>
            {deps.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
          {!data ? <Loading /> : (
            <>
              <div className="grid gap-3 md:grid-cols-4">
                <div className="card">Volume<div className="text-2xl">{data.prediction_volume}</div></div>
                <div className="card">Avg latency<div className="text-2xl">{formatLatency(data.avg_latency_ms)}</div></div>
                <div className="card">Error rate<div className="text-2xl">{formatPercent(data.error_rate)}</div></div>
                <div className="card">Model version<div className="text-2xl">v{data.model_version}</div></div>
              </div>
              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                <div className="card h-72">
                  <div className="mb-2 text-sm text-slate-400">Prediction volume and latency</div>
                  <ResponsiveContainer width="100%" height="90%">
                    <LineChart data={data.history}>
                      <CartesianGrid stroke="#243049" />
                      <XAxis dataKey="hour" stroke="#94a3b8" hide />
                      <YAxis stroke="#94a3b8" />
                      <Tooltip content={<ChartTooltip digits={1} />} />
                      <Line dataKey="volume" name="volume" stroke="#3b82f6" />
                      <Line dataKey="avg_latency_ms" name="avg latency ms" stroke="#f59e0b" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <div className="card">
                  <div className="mb-2 text-sm text-slate-400">Measured performance vs proxy indicators</div>
                  <MeasuredPerformance data={data.measured_performance} />
                  <ProxyIndicators data={data.proxy_indicators} />
                </div>
              </div>
              <div className="mt-4 grid gap-3 md:grid-cols-3">
                <div className="card">Missing-feature requests<div className="text-2xl">{data.missing_feature_requests}</div></div>
                <div className="card">Schema-change requests<div className="text-2xl">{data.schema_change_requests}</div></div>
                <div className="card">p95 latency<div className="text-2xl">{formatLatency(data.p95_latency_ms)}</div></div>
              </div>
              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                <div className="card">
                  <div className="mb-2 text-sm text-slate-400">Prediction distribution</div>
                  <CountBars counts={data.prediction_distribution} emptyLabel="No predictions logged yet." />
                </div>
                <div className="card">
                  <div className="mb-2 text-sm text-slate-400">Feature distributions</div>
                  <FeatureDistributionTable distributions={data.feature_distributions} />
                </div>
              </div>
            </>
          )}
        </>
      )}
    </Shell>
  );
}
