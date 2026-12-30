"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { api, setTokens } from "@/lib/api";
import { ErrorBox } from "@/components/Status";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("demo@modelops.local");
  const [password, setPassword] = useState("DemoPass123!");
  const [error, setError] = useState("");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [org, setOrg] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const path = mode === "login" ? "/api/auth/login" : "/api/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : { email, password, full_name: fullName, organisation_name: org };
      const tokens = await api<{ access_token: string; refresh_token: string }>(path, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setTokens(tokens.access_token, tokens.refresh_token);
      router.replace("/");
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={onSubmit} className="card w-full max-w-md space-y-4">
        <div>
          <div className="text-xs uppercase tracking-[0.2em] text-slate-400">ModelOps Studio</div>
          <h1 className="mt-1 text-2xl font-semibold">{mode === "login" ? "Sign in" : "Create account"}</h1>
          <p className="mt-1 text-sm text-slate-400">Enterprise Machine Learning Operations Platform</p>
        </div>
        {error && <ErrorBox error={error} />}
        {mode === "register" && (
          <>
            <input className="input" placeholder="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            <input className="input" placeholder="Organisation" value={org} onChange={(e) => setOrg(e.target.value)} />
          </>
        )}
        <input className="input" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <input className="input" type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <button className="btn w-full" type="submit">
          {mode === "login" ? "Log in" : "Register"}
        </button>
        <button type="button" className="text-sm text-slate-400" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Need an account? Register" : "Have an account? Sign in"}
        </button>
      </form>
    </div>
  );
}
