"use client";

import { useEffect, useState } from "react";
import Shell, { useProjectId } from "@/components/Shell";
import { CompactMetrics, ConfusionMatrixView } from "@/components/Results";
import { Badge, Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";
import { formatTime } from "@/lib/format";

export default function RegistryPage() {
  const projectId = useProjectId();
  const [models, setModels] = useState<any[] | null>(null);
  const [experiments, setExperiments] = useState<any[]>([]);
  const [name, setName] = useState("churn-classifier");
  const [experimentId, setExperimentId] = useState("");
  const [openMatrix, setOpenMatrix] = useState<string>("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");

  function load() {
    if (!projectId) return;
    api<any[]>(`/api/registry?project_id=${projectId}`).then(setModels).catch((e) => setError(e.message));
    api<any[]>(`/api/experiments?project_id=${projectId}`).then((rows) => {
      setExperiments(rows);
      if (!experimentId && rows[0]) setExperimentId(rows[0].id);
    });
  }
  useEffect(load, [projectId]);

  async function register() {
    try {
      await api("/api/registry/register", { method: "POST", body: JSON.stringify({ experiment_id: experimentId, name }) });
      setOk("Model registered in Development");
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function stage(id: string, stageName: string) {
    try {
      await api(`/api/registry/versions/${id}/stage`, { method: "POST", body: JSON.stringify({ stage: stageName, reason: "operator action" }) });
      setOk(`Moved to ${stageName}`);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Model Registry</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      <div className="card mb-4 grid gap-3 md:grid-cols-3">
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
        <select className="input" value={experimentId} onChange={(e) => setExperimentId(e.target.value)}>
          {experiments.map((e) => <option key={e.id} value={e.id}>{e.name} · {e.algorithm}</option>)}
        </select>
        <button className="btn" onClick={register}>Register model</button>
      </div>
      {!models ? <Loading /> : models.length === 0 ? <Empty label="No registered models." /> : models.map((m) => (
        <div key={m.id} className="card mb-4 overflow-x-auto">
          <div className="mb-2 font-medium">{m.name} · {m.task_type}</div>
          <table className="table">
            <thead>
              <tr>
                <th>Version</th><th>Stage</th><th>Algorithm</th><th>Metrics</th><th>Created</th><th></th>
              </tr>
            </thead>
            <tbody>
              {m.versions.map((v: any) => (
                <tr key={v.id}>
                  <td>v{v.version}</td>
                  <td><Badge value={v.stage} /></td>
                  <td>{v.algorithm}</td>
                  <td>
                    <CompactMetrics metrics={v.metrics} />
                    {v.metrics?.confusion_matrix ? (
                      <button className="mt-1 text-xs text-accent" onClick={() => setOpenMatrix(openMatrix === v.id ? "" : v.id)}>
                        {openMatrix === v.id ? "Hide confusion matrix" : "Show confusion matrix"}
                      </button>
                    ) : null}
                  </td>
                  <td>{formatTime(v.created_at)}</td>
                  <td className="space-x-1">
                    <button className="btn-secondary" onClick={() => stage(v.id, "Staging")}>Promote Staging</button>
                    <button className="btn" onClick={() => stage(v.id, "Production")}>Promote Production</button>
                    <button className="btn-secondary" onClick={() => stage(v.id, "Archived")}>Archive</button>
                    <button className="btn-secondary" onClick={() => stage(v.id, "Development")}>Reject to Development</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {m.versions.filter((v: any) => v.id === openMatrix).map((v: any) => (
            <div key={`cm-${v.id}`} className="mt-3">
              <div className="mb-2 text-sm text-slate-400">Confusion matrix · v{v.version}</div>
              <ConfusionMatrixView data={v.metrics?.confusion_matrix} />
            </div>
          ))}
        </div>
      ))}
    </Shell>
  );
}
