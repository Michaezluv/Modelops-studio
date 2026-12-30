export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="card text-slate-400">{label}</div>;
}

export function Empty({ label }: { label: string }) {
  return <div className="card text-slate-400">{label}</div>;
}

export function ErrorBox({ error }: { error: string }) {
  return <div className="card border-bad/40 text-red-300">{error}</div>;
}

export function Success({ label }: { label: string }) {
  return <div className="rounded-lg border border-good/30 bg-good/10 px-3 py-2 text-sm text-green-300">{label}</div>;
}

export function Badge({ value }: { value: string }) {
  const tone =
    ["running", "passed", "succeeded", "ok", "Production"].includes(value)
      ? "bg-good/15 text-green-300"
      : ["failed", "drifted", "unhealthy", "error"].includes(value)
        ? "bg-bad/15 text-red-300"
        : "bg-warn/15 text-amber-200";
  return <span className={`rounded-full px-2 py-0.5 text-xs ${tone}`}>{value}</span>;
}
