"use client";

import { useEffect, useState } from "react";
import Shell, { useProjectId } from "@/components/Shell";
import { SampleRequestView } from "@/components/Results";
import { Badge, Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";

export default function DeploymentsPage() {
  const projectId = useProjectId();
  const [rows, setRows] = useState<any[] | null>(null);
  const [models, setModels] = useState<any[]>([]);
  const [versionId, setVersionId] = useState("");
  const [name, setName] = useState("churn-prod");
  const [apiKey, setApiKey] = useState("");
  const [detail, setDetail] = useState<any>(null);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");

  function load() {
    if (!projectId) return;
    api<any[]>(`/api/deployments?project_id=${projectId}`).then(setRows).catch((e) => setError(e.message));
    api<any[]>(`/api/registry?project_id=${projectId}`).then((ms) => {
      setModels(ms);
      const first = ms[0]?.versions[0];
      if (first && !versionId) setVersionId(first.id);
    });
  }
  useEffect(load, [projectId]);

  async function deploy() {
    try {
      const res = await api<any>("/api/deployments", {
        method: "POST",
        body: JSON.stringify({ project_id: projectId, model_version_id: versionId, name }),
      });
      setApiKey(res.api_key);
      setOk(res.status === "running" ? "Serving service is healthy" : `Deployment status: ${res.status}`);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Deployments</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      {apiKey && <div className="card mb-3 text-sm">API key (shown once): <code>{apiKey}</code></div>}
      <div className="card mb-4 grid gap-3 md:grid-cols-3">
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
        <select className="input" value={versionId} onChange={(e) => setVersionId(e.target.value)}>
          {models.flatMap((m) => m.versions.map((v: any) => (
            <option key={v.id} value={v.id}>{m.name} v{v.version} ({v.stage})</option>
          )))}
        </select>
        <button className="btn" onClick={deploy}>Deploy</button>
      </div>
      {!rows ? <Loading /> : rows.length === 0 ? <Empty label="No deployments." /> : (
        <div className="card overflow-x-auto">
          <table className="table">
            <thead>
              <tr><th>Name</th><th>Status</th><th>Health</th><th>Endpoint</th><th></th></tr>
            </thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.id}>
                  <td>{d.name} · {d.model_name} v{d.model_version}</td>
                  <td><Badge value={d.status} /></td>
                  <td>{d.healthy ? "responding" : "not responding"}</td>
                  <td className="text-xs">{d.endpoint}</td>
                  <td className="space-x-2">
                    <button className="btn-secondary" onClick={async () => setDetail(await api(`/api/deployments/${d.id}`))}>Details</button>
                    <button className="btn-secondary" onClick={async () => { await api(`/api/deployments/${d.id}/stop`, { method: "POST" }); load(); }}>Stop</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {detail && (
        <div className="card mt-4">
          <div className="mb-2 text-sm text-slate-400">Sample request / API docs</div>
          <SampleRequestView sample={detail.sample_request} />
          <a className="mt-3 inline-block text-accent" href={detail.docs_url} target="_blank">Open serving API docs</a>
        </div>
      )}
    </Shell>
  );
}
