"use client";

import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";

export default function SettingsPage() {
  const [data, setData] = useState<any>(null);
  const [audit, setAudit] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [maxBytes, setMaxBytes] = useState(52428800);
  const [maxRows, setMaxRows] = useState(200000);

  useEffect(() => {
    api("/api/settings").then((d: any) => {
      setData(d);
      setMaxBytes(d.max_upload_bytes);
      setMaxRows(d.max_dataset_rows);
    }).catch((e) => setError(e.message));
    api<any[]>("/api/settings/audit").then(setAudit).catch(() => setAudit([]));
  }, []);

  async function save() {
    try {
      await api("/api/settings", {
        method: "PUT",
        body: JSON.stringify({ max_upload_bytes: Number(maxBytes), max_dataset_rows: Number(maxRows), require_validation_pass: true }),
      });
      setOk("Settings saved");
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Settings</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      {!data ? <Loading /> : (
        <div className="card mb-4 grid gap-3 md:grid-cols-3">
          <label className="text-sm">Max upload bytes<input className="input mt-1" value={maxBytes} onChange={(e) => setMaxBytes(Number(e.target.value))} /></label>
          <label className="text-sm">Max dataset rows<input className="input mt-1" value={maxRows} onChange={(e) => setMaxRows(Number(e.target.value))} /></label>
          <button className="btn self-end" onClick={save}>Save limits</button>
        </div>
      )}
      <div className="card">
        <div className="mb-2 text-sm text-slate-400">Audit logs</div>
        <ul className="max-h-96 overflow-auto text-xs">
          {audit.map((a) => <li key={a.id}>{a.created_at} · {a.action} · {a.resource_type}</li>)}
        </ul>
      </div>
    </Shell>
  );
}
