"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";
import { api, clearTokens, getToken } from "@/lib/api";

const NAV = [
  ["/", "Overview"],
  ["/projects", "Projects"],
  ["/datasets", "Datasets"],
  ["/experiments", "Experiments"],
  ["/registry", "Model Registry"],
  ["/deployments", "Deployments"],
  ["/predictions", "Predictions"],
  ["/monitoring", "Monitoring"],
  ["/drift", "Drift Detection"],
  ["/retraining", "Retraining"],
  ["/settings", "Settings"],
];

export default function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<any>(null);
  const [workspace, setWorkspace] = useState<any>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    api("/api/auth/me").then(setUser).catch(() => router.replace("/login"));
    api<any[]>("/api/workspaces").then((rows) => {
      const ws = rows[0];
      setWorkspace(ws);
      if (ws) localStorage.setItem("mos_workspace", ws.id);
    });
  }, [router]);

  async function logout() {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {
      /* token already invalid */
    }
    clearTokens();
    router.replace("/login");
  }

  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="border-b border-line bg-panel md:border-b-0 md:border-r">
        <div className="px-4 py-5">
          <div className="text-xs uppercase tracking-[0.2em] text-slate-400">Enterprise MLOps</div>
          <div className="mt-1 text-lg font-semibold">ModelOps Studio</div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-3 md:block md:space-y-1">
          {NAV.map(([href, label]) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={`block whitespace-nowrap rounded-lg px-3 py-2 text-sm ${
                  active ? "bg-accent/20 text-white" : "text-slate-300 hover:bg-white/5"
                }`}
              >
                {label}
              </Link>
            );
          })}
        </nav>
        <div className="hidden px-4 py-4 text-xs text-slate-400 md:block">
          <div>{user?.full_name}</div>
          <div>{workspace?.name}</div>
          <button className="btn-secondary mt-3 w-full" onClick={logout}>
            Log out
          </button>
        </div>
      </aside>
      <main className="p-4 md:p-8">{children}</main>
    </div>
  );
}

export function useWorkspaceId() {
  const [id, setId] = useState<string>("");
  useEffect(() => {
    setId(localStorage.getItem("mos_workspace") || "");
    api<any[]>("/api/workspaces").then((rows) => {
      if (rows[0]) {
        localStorage.setItem("mos_workspace", rows[0].id);
        setId(rows[0].id);
      }
    });
  }, []);
  return id;
}

export function useProjectId() {
  const [id, setId] = useState<string>("");
  useEffect(() => {
    const stored = localStorage.getItem("mos_project");
    if (stored) setId(stored);
    const ws = localStorage.getItem("mos_workspace");
    const q = ws ? `?workspace_id=${ws}` : "";
    api<any[]>(`/api/projects${q}`).then((rows) => {
      const chosen = rows.find((p) => p.id === stored) || rows[0];
      if (chosen) {
        localStorage.setItem("mos_project", chosen.id);
        setId(chosen.id);
      }
    });
  }, []);
  return id;
}
