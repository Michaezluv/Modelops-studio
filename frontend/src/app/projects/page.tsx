"use client";

import { FormEvent, useEffect, useState } from "react";
import Shell, { useWorkspaceId } from "@/components/Shell";
import { Empty, ErrorBox, Loading, Success } from "@/components/Status";
import { api } from "@/lib/api";

export default function ProjectsPage() {
  const ws = useWorkspaceId();
  const [projects, setProjects] = useState<any[] | null>(null);
  const [activity, setActivity] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  function load() {
    if (!ws) return;
    api<any[]>(`/api/projects?workspace_id=${ws}`)
      .then(setProjects)
      .catch((e) => setError(e.message));
  }

  useEffect(load, [ws]);

  async function create(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await api("/api/projects", { method: "POST", body: JSON.stringify({ workspace_id: ws, name, description }) });
      setName("");
      setDescription("");
      setOk("Project created");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function open(p: any) {
    localStorage.setItem("mos_project", p.id);
    setOk(`Active project: ${p.name}`);
    const rows = await api<any[]>(`/api/projects/${p.id}/activity`);
    setActivity(rows);
  }

  return (
    <Shell>
      <h1 className="mb-4 text-2xl font-semibold">Projects</h1>
      {error && <ErrorBox error={error} />}
      {ok && <div className="mb-3"><Success label={ok} /></div>}
      <form onSubmit={create} className="card mb-4 grid gap-3 md:grid-cols-3">
        <input className="input" placeholder="Project name" value={name} onChange={(e) => setName(e.target.value)} />
        <input className="input" placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} />
        <button className="btn">Create project</button>
      </form>
      {!projects ? (
        <Loading />
      ) : projects.length === 0 ? (
        <Empty label="No projects in this workspace." />
      ) : (
        <div className="card overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Description</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {projects.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}</td>
                  <td className="text-slate-400">{p.description}</td>
                  <td>
                    <button className="btn-secondary" onClick={() => open(p)}>
                      Open
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {activity.length > 0 && (
        <div className="card mt-4">
          <div className="mb-2 text-sm text-slate-400">Activity history</div>
          <ul className="space-y-1 text-sm">
            {activity.map((a) => (
              <li key={a.id}>
                {a.created_at} — {a.action} {a.entity_type}
              </li>
            ))}
          </ul>
        </div>
      )}
    </Shell>
  );
}
