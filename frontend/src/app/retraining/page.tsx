"use client";

import { useEffect, useState } from "react";
import Shell, { useProjectId } from "@/components/Shell";
import { ComparisonMetricsTable } from "@/components/Results";
import { Badge, Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";
import { formatTime } from "@/lib/format";

export default function RetrainingPage() {
  const projectId = useProjectId();
  const [data, setData] = useState<any>(null);
  const [models, setModels] = useState<any[]>([]);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [modelId, setModelId] = useState("");
  const [versionId, setVersionId] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");

  function load() {
    if (!projectId) return;
    api(`/api/retraining?project_id=${projectId}`).then(setData);
    api<any[]>(`/api/registry?project_id=${projectId}`).then((rows) => {
      setModels(rows);
      if (rows[0]) setModelId(rows[0].id);
    });
    api<any[]>(`/api/datasets?project_id=${projectId}`).then((rows) => {
      setDatasets(rows);
      if (rows[0]?.versions[0]) setVersionId(rows[0].versions[0].id);
    });
  }
  useEffect(load, [projectId]);
  useEffect(() => {
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [projectId]);

  async function start() {
    try {
      await api("/api/retraining", { method: "POST", body: JSON.stringify({ project_id: projectId, model_id: modelId, dataset_version_id: versionId }) });
      setOk("Retraining queued. Production will not be replaced automatically.");
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function schedule() {
    const ds = datasets[0];
    if (!ds) return;
    await api("/api/retraining/schedules", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, model_id: modelId, dataset_id: ds.id, interval_minutes: 1440, enabled: true }),
    });
    setOk("Daily retraining schedule created. Approval is still required before production.");
    load();
  }

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Retraining</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      <div className="card mb-4 grid gap-3 md:grid-cols-4">
        <select className="input" value={modelId} onChange={(e) => setModelId(e.target.value)}>
          {models.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </select>
        <select className="input" value={versionId} onChange={(e) => setVersionId(e.target.value)}>
          {datasets.flatMap((d) => d.versions.map((v: any) => <option key={v.id} value={v.id}>{d.name} v{v.version}</option>))}
        </select>
        <button className="btn" onClick={start}>Start manual retrain</button>
        <button className="btn-secondary" onClick={schedule}>Schedule daily</button>
      </div>
      {!data ? <Loading /> : data.jobs.length === 0 ? <Empty label="No retraining history." /> : (
        <div className="space-y-3">
          {data.jobs.map((j: any) => (
            <div key={j.id} className="card">
              <div className="flex justify-between"><span>{j.trigger} · {formatTime(j.created_at)}</span><Badge value={j.status} /></div>
              <p className="mt-2 text-sm text-slate-400">{j.comparison?.note || "Production is never replaced automatically. Approval is required."}</p>
              <div className="mt-3">
                <ComparisonMetricsTable
                  production={j.comparison?.production_metrics}
                  candidate={j.comparison?.candidate_metrics}
                />
              </div>
              {j.status === "awaiting_approval" && (
                <div className="mt-2 space-x-2">
                  <button className="btn" onClick={async () => { await api(`/api/retraining/${j.id}/approve`, { method: "POST" }); load(); }}>Approve candidate to Staging</button>
                  <button className="btn-secondary" onClick={async () => { await api(`/api/retraining/${j.id}/reject`, { method: "POST" }); load(); }}>Reject</button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </Shell>
  );
}
