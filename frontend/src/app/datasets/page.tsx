"use client";

import { FormEvent, useEffect, useState } from "react";
import Shell, { useProjectId } from "@/components/Shell";
import { DatasetProfileTables } from "@/components/Results";
import { Badge, Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";

export default function DatasetsPage() {
  const projectId = useProjectId();
  const [datasets, setDatasets] = useState<any[] | null>(null);
  const [version, setVersion] = useState<any>(null);
  const [report, setReport] = useState<any>(null);
  const [rules, setRules] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [target, setTarget] = useState("");
  const [features, setFeatures] = useState("");

  function load() {
    if (!projectId) return;
    api<any[]>(`/api/datasets?project_id=${projectId}`).then(setDatasets).catch((e) => setError(e.message));
    api(`/api/validation/rules/${projectId}`).then((r: any) => setRules(JSON.stringify(r.rules, null, 2)));
  }
  useEffect(load, [projectId]);

  async function upload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    fd.set("project_id", projectId);
    try {
      await api("/api/datasets/upload", { method: "POST", body: fd });
      setOk("Dataset uploaded");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function inspect(id: string) {
    const v = await api(`/api/datasets/versions/${id}`);
    setVersion(v);
    setTarget(v.target_column || "");
    setFeatures((v.feature_columns || []).join(","));
  }

  async function saveConfig() {
    await api(`/api/datasets/versions/${version.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        target_column: target,
        feature_columns: features.split(",").map((s) => s.trim()).filter(Boolean),
        split_config: { test_size: 0.2, random_seed: 42 },
      }),
    });
    setOk("Target, features, and split configuration saved");
  }

  async function validate() {
    const r = await api(`/api/validation/run/${version.id}`, { method: "POST" });
    setReport(r);
  }

  async function saveRules() {
    await api(`/api/validation/rules/${projectId}`, {
      method: "PUT",
      body: JSON.stringify({ name: "Project rules", rules: JSON.parse(rules) }),
    });
    setOk("Validation rules updated");
  }

  const profile = version?.profile;

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Datasets</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      <form onSubmit={upload} className="card mb-4 grid gap-3 md:grid-cols-4">
        <input className="input" name="name" placeholder="Dataset name" required />
        <input className="input" name="description" placeholder="Description" />
        <input className="input" name="file" type="file" accept=".csv" required />
        <button className="btn">Upload CSV</button>
      </form>
      {!datasets ? (
        <Loading />
      ) : datasets.length === 0 ? (
        <Empty label="No datasets yet." />
      ) : (
        <div className="card mb-4 overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Dataset</th>
                <th>Latest version</th>
                <th>Rows</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {datasets.map((d) => (
                <tr key={d.id}>
                  <td>{d.name}</td>
                  <td>v{d.versions[0]?.version}</td>
                  <td>{d.versions[0]?.row_count}</td>
                  <td>
                    <button className="btn-secondary" onClick={() => inspect(d.versions[0].id)}>
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {version && profile && (
        <div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-4">
            <div className="card">Rows<div className="text-2xl">{profile.row_count}</div></div>
            <div className="card">Columns<div className="text-2xl">{profile.column_count}</div></div>
            <div className="card">Missing values<div className="text-2xl">{profile.missing_total}</div></div>
            <div className="card">Duplicate rows<div className="text-2xl">{profile.duplicate_rows}</div></div>
          </div>
          <div className="card overflow-x-auto">
            <div className="mb-2 text-sm text-slate-400">Schema and preview</div>
            <table className="table">
              <thead>
                <tr>
                  {profile.columns.map((c: string) => (
                    <th key={c}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {profile.preview.slice(0, 8).map((row: any, i: number) => (
                  <tr key={i}>
                    {profile.columns.map((c: string) => (
                      <td key={c}>{String(row[c] ?? "")}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card grid gap-3 md:grid-cols-3">
            <input className="input" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="Target column" />
            <input className="input" value={features} onChange={(e) => setFeatures(e.target.value)} placeholder="Feature columns, comma separated" />
            <button className="btn" onClick={saveConfig}>Save target / features / split</button>
          </div>
          <div className="card">
            <div className="mb-2 text-sm text-slate-400">Distributions, outliers, correlations</div>
            <DatasetProfileTables profile={profile} />
          </div>
          <div className="flex gap-2">
            <button className="btn" onClick={validate}>Run validation</button>
          </div>
          {report && (
            <div className="card">
              <div className="mb-2 flex items-center gap-2">Validation report <Badge value={report.status} /></div>
              <p className="mb-2 text-sm text-slate-400">{report.summary?.note}</p>
              <ul className="space-y-2 text-sm">
                {report.checks.map((c: any) => (
                  <li key={c.name} className="border-b border-line/50 py-2">
                    <Badge value={c.passed ? "passed" : c.severity} /> {c.name}: {c.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
      <div className="card mt-4">
        <div className="mb-2 text-sm text-slate-400">Editable validation rules</div>
        <textarea className="input min-h-48 font-mono text-xs" value={rules} onChange={(e) => setRules(e.target.value)} />
        <button className="btn mt-2" onClick={saveRules}>Save rules</button>
      </div>
    </Shell>
  );
}
