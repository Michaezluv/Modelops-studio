"use client";

import { useEffect, useState } from "react";
import Shell, { useProjectId } from "@/components/Shell";
import { DriftFeatureTable, KeyValueTable } from "@/components/Results";
import { Badge, Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";
import { formatMetric, formatTime } from "@/lib/format";

export default function DriftPage() {
  const projectId = useProjectId();
  const [datasets, setDatasets] = useState<any[]>([]);
  const [reports, setReports] = useState<any[] | null>(null);
  const [refId, setRefId] = useState("");
  const [curId, setCurId] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [latest, setLatest] = useState<any>(null);

  function load() {
    if (!projectId) return;
    api<any[]>(`/api/datasets?project_id=${projectId}`).then((rows) => {
      setDatasets(rows);
      const baseline = rows.find((d) => d.name.includes("baseline")) || rows[0];
      const drifted = rows.find((d) => d.name.includes("drifted")) || rows[1] || rows[0];
      if (baseline?.versions[0]) setRefId(baseline.versions[0].id);
      if (drifted?.versions[0]) setCurId(drifted.versions[0].id);
    });
    api<any[]>(`/api/drift?project_id=${projectId}`).then((rows) => {
      setReports(rows);
      setLatest((current: any) => current || rows[0] || null);
    });
  }
  useEffect(load, [projectId]);

  async function run() {
    try {
      const res = await api("/api/drift/run", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          reference_dataset_version_id: refId,
          current_dataset_version_id: curId,
        }),
      });
      setLatest(res);
      setOk(`Drift check completed: ${res.status}`);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  const versions = datasets.flatMap((d) => d.versions.map((v: any) => ({ ...v, name: d.name })));
  const results = latest?.results || {};

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Drift Detection</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      <div className="card mb-4 grid gap-3 md:grid-cols-3">
        <select className="input" value={refId} onChange={(e) => setRefId(e.target.value)}>
          {versions.map((v) => <option key={v.id} value={v.id}>Reference: {v.name} v{v.version}</option>)}
        </select>
        <select className="input" value={curId} onChange={(e) => setCurId(e.target.value)}>
          {versions.map((v) => <option key={`c-${v.id}`} value={v.id}>Current: {v.name} v{v.version}</option>)}
        </select>
        <button className="btn" onClick={run}>Run drift check</button>
      </div>
      {latest && (
        <div className="card mb-4 space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            Status <Badge value={latest.status} />
            <span className="text-sm text-slate-400">Detected at {formatTime(latest.detection_time || latest.created_at)}</span>
          </div>
          <div className="text-sm">
            Affected features: {(results.affected_features || latest.affected_features || []).join(", ") || "none"}
          </div>
          <div>
            <div className="mb-2 text-sm text-slate-400">Feature tests</div>
            <DriftFeatureTable features={results.features} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <div>
              <div className="mb-2 text-sm text-slate-400">Schema comparison</div>
              <p className="text-sm">
                Missing in current: {(results.schema?.missing_in_current || []).join(", ") || "none"}
              </p>
              <p className="text-sm">
                Unexpected in current: {(results.schema?.unexpected_in_current || []).join(", ") || "none"}
              </p>
            </div>
            <div>
              <div className="mb-2 text-sm text-slate-400">Thresholds</div>
              <KeyValueTable data={results.thresholds || latest.thresholds} />
            </div>
          </div>
          <div>
            <div className="mb-2 text-sm text-slate-400">Prediction distribution drift</div>
            {results.prediction_distribution ? (
              <table className="table">
                <tbody>
                  <tr><td>PSI</td><td className="font-mono">{formatMetric(results.prediction_distribution.psi)}</td></tr>
                  <tr><td>KS statistic</td><td className="font-mono">{formatMetric(results.prediction_distribution.ks_statistic)}</td></tr>
                  <tr><td>KS p-value</td><td className="font-mono">{formatMetric(results.prediction_distribution.ks_pvalue)}</td></tr>
                  <tr><td>Drifted</td><td>{results.prediction_distribution.drifted ? "yes" : "no"}</td></tr>
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-slate-400">Prediction drift was not computed for this dataset comparison.</p>
            )}
          </div>
          <div>
            <div className="mb-2 text-sm text-slate-400">Measured performance drift</div>
            <p className="text-sm text-slate-300">
              {results.performance_drift?.available
                ? "Measured performance drift is available."
                : results.performance_drift?.reason || "Measured performance drift is not claimed without labels on current data."}
            </p>
          </div>
          <div>
            <div className="mb-2 text-sm text-slate-400">Investigation steps</div>
            <ul className="list-disc pl-5 text-sm text-slate-300">
              {(results.investigation_steps || []).map((s: string) => <li key={s}>{s}</li>)}
            </ul>
          </div>
        </div>
      )}
      {!reports ? <Loading /> : reports.length === 0 ? <Empty label="No drift reports yet." /> : (
        <div className="card">
          <div className="mb-2 text-sm text-slate-400">Report history</div>
          {reports.map((r) => (
            <button
              key={r.id}
              className="flex w-full justify-between border-b border-line/40 py-2 text-left text-sm hover:bg-white/5"
              onClick={() => setLatest(r)}
            >
              <span>{formatTime(r.created_at)} · {(r.affected_features || []).join(", ") || "no affected features"}</span>
              <Badge value={r.status} />
            </button>
          ))}
        </div>
      )}
    </Shell>
  );
}
