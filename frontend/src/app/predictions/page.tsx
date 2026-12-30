"use client";

import { useEffect, useMemo, useState } from "react";
import Shell, { useProjectId } from "@/components/Shell";
import { CountBars, PredictionHistoryTable, PredictionResultCard } from "@/components/Results";
import { Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { API, api, getToken } from "@/lib/api";

const DEMO_DEFAULTS: Record<string, string> = {
  tenure_months: "12",
  monthly_charges: "70.5",
  support_tickets: "2",
  contract_type: "month-to-month",
  internet_service: "fiber",
  paperless_billing: "yes",
};

type SchemaFeature = { name: string; type?: string };

function defaultsFor(features: SchemaFeature[]): Record<string, string> {
  const next: Record<string, string> = {};
  for (const feature of features) {
    next[feature.name] = DEMO_DEFAULTS[feature.name] ?? (feature.type === "numeric" ? "0" : "");
  }
  return next;
}

function exactSchemaPayload(features: SchemaFeature[], values: Record<string, string>) {
  const expected = features.map((f) => f.name);
  const incoming = Object.keys(values);
  const missing = expected.filter((name) => !(name in values) || values[name] === "");
  const extra = incoming.filter((name) => !expected.includes(name));
  if (missing.length || extra.length || incoming.length !== expected.length) {
    throw new Error(
      `Feature schema mismatch. Features are not reordered or discarded. Missing: ${missing.join(", ") || "none"}. Unexpected: ${extra.join(", ") || "none"}.`,
    );
  }
  const payload: Record<string, string | number> = {};
  for (const feature of features) {
    const raw = values[feature.name];
    if (feature.type === "numeric") {
      const n = Number(raw);
      if (!Number.isFinite(n)) {
        throw new Error(`Feature ${feature.name} must be numeric.`);
      }
      payload[feature.name] = n;
    } else {
      payload[feature.name] = raw;
    }
  }
  const keys = Object.keys(payload);
  if (keys.length !== expected.length || keys.some((k, i) => k !== expected[i] && !expected.includes(k))) {
    throw new Error("Feature schema mismatch. Features are not reordered or discarded.");
  }
  return payload;
}

export default function PredictionsPage() {
  const projectId = useProjectId();
  const [deps, setDeps] = useState<any[]>([]);
  const [depId, setDepId] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [options, setOptions] = useState<Record<string, string[]>>({});
  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any>(null);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");

  const selected = deps.find((d) => d.id === depId);
  const schemaFeatures: SchemaFeature[] = useMemo(
    () => selected?.feature_schema?.features || [],
    [selected],
  );

  useEffect(() => {
    if (!projectId) return;
    api<any[]>(`/api/deployments?project_id=${projectId}`).then((rows) => {
      setDeps(rows);
      if (rows[0]) setDepId(rows[0].id);
    });
    api<any[]>(`/api/datasets?project_id=${projectId}`).then(async (rows) => {
      const collected: Record<string, Set<string>> = {};
      for (const ds of rows) {
        const versionId = ds.versions?.[0]?.id;
        if (!versionId) continue;
        const version = await api<any>(`/api/datasets/versions/${versionId}`);
        const distributions = version.profile?.distributions || {};
        for (const [name, dist] of Object.entries(distributions) as Array<[string, any]>) {
          if (dist?.type !== "categorical") continue;
          collected[name] = collected[name] || new Set();
          for (const item of dist.top || []) {
            if (item.value && item.value !== "__MISSING__") collected[name].add(String(item.value));
          }
        }
      }
      const next: Record<string, string[]> = {};
      for (const [name, set] of Object.entries(collected)) next[name] = Array.from(set).sort();
      setOptions(next);
    }).catch(() => setOptions({}));
  }, [projectId]);

  useEffect(() => {
    setValues(defaultsFor(schemaFeatures));
    setResult(null);
  }, [depId, schemaFeatures]);

  useEffect(() => {
    if (!depId) return;
    api(`/api/predictions/${depId}/history`).then(setHistory).catch(() => setHistory(null));
  }, [depId, result]);

  const expectedLabel = useMemo(
    () => schemaFeatures.map((f) => f.name).join(", ") || "none",
    [schemaFeatures],
  );

  async function predict() {
    setError("");
    setOk("");
    try {
      const features = exactSchemaPayload(schemaFeatures, values);
      const res = await api(`/api/predictions/${depId}`, { method: "POST", body: JSON.stringify({ features }) });
      setResult(res);
      setOk("Prediction returned by the serving service");
    } catch (e: any) {
      setOk("");
      setResult(null);
      setError(e.message);
    }
  }

  async function batch(file: File) {
    setError("");
    setOk("");
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api(`/api/predictions/${depId}/batch`, { method: "POST", body: fd });
      setResult(res);
      setOk(`${res.count} batch predictions returned by serving`);
    } catch (e: any) {
      setOk("");
      setResult(null);
      setError(e.message);
    }
  }

  async function download() {
    const res = await fetch(`${API}/api/predictions/${depId}/download`, { headers: { Authorization: `Bearer ${getToken()}` } });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "predictions.csv";
    a.click();
  }

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Prediction playground</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      {deps.length === 0 ? <Empty label="Deploy a model before predicting." /> : (
        <>
          <select className="input mb-3 max-w-md" value={depId} onChange={(e) => setDepId(e.target.value)}>
            {deps.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.status})</option>)}
          </select>
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">
                Single prediction — features must match the registered schema exactly
              </div>
              <p className="mb-3 text-xs text-slate-500">Expected features: {expectedLabel}</p>
              {schemaFeatures.length === 0 ? (
                <Empty label="This deployment has no registered feature schema." />
              ) : (
                <div className="grid gap-3">
                  {schemaFeatures.map((feature) => (
                    <label key={feature.name} className="block text-sm">
                      <span className="mb-1 block text-slate-400">
                        {feature.name} <span className="text-xs">({feature.type || "value"})</span>
                      </span>
                      {feature.type !== "numeric" && options[feature.name]?.length ? (
                        <select
                          className="input"
                          value={values[feature.name] ?? ""}
                          onChange={(e) => setValues({ ...values, [feature.name]: e.target.value })}
                        >
                          <option value="">Select {feature.name}</option>
                          {options[feature.name].map((opt) => (
                            <option key={opt} value={opt}>{opt}</option>
                          ))}
                        </select>
                      ) : (
                        <input
                          className="input"
                          type={feature.type === "numeric" ? "number" : "text"}
                          step="any"
                          value={values[feature.name] ?? ""}
                          onChange={(e) => setValues({ ...values, [feature.name]: e.target.value })}
                        />
                      )}
                    </label>
                  ))}
                </div>
              )}
              <button className="btn mt-3" onClick={predict} disabled={schemaFeatures.length === 0}>Predict</button>
              <div className="mt-3">
                <div className="mb-1 text-xs text-slate-400">Batch CSV must contain exactly the schema columns</div>
                <input type="file" accept=".csv" onChange={(e) => e.target.files && batch(e.target.files[0])} />
              </div>
            </div>
            <div className="card">
              <div className="mb-2 text-sm text-slate-400">Result</div>
              <PredictionResultCard result={result} />
            </div>
          </div>
          <div className="card mt-4">
            <div className="mb-3 flex justify-between">
              <span className="text-sm text-slate-400">History and distribution</span>
              <button className="btn-secondary" onClick={download}>Download results</button>
            </div>
            {!history ? <Loading /> : (
              <div className="grid gap-4 lg:grid-cols-2">
                <div>
                  <div className="mb-2 text-xs uppercase tracking-wide text-slate-400">Prediction distribution</div>
                  <CountBars counts={history.distribution} emptyLabel="No predictions logged yet." />
                </div>
                <div>
                  <div className="mb-2 text-xs uppercase tracking-wide text-slate-400">Recent requests</div>
                  <PredictionHistoryTable history={history.history} />
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </Shell>
  );
}
