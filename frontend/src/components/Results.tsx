"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Empty } from "@/components/Status";
import {
  formatLatency,
  formatMetric,
  formatNamedMetric,
  formatPercent,
  formatTime,
  metricLabel,
} from "@/lib/format";

const SKIP_METRIC_KEYS = new Set([
  "confusion_matrix",
  "residuals_preview",
  "y_true_preview",
  "y_pred_preview",
]);

export function ChartTooltip({
  active,
  payload,
  label,
  valueLabel,
  digits = 4,
}: {
  active?: boolean;
  payload?: Array<{ value?: number; name?: string; payload?: Record<string, unknown> }>;
  label?: string;
  valueLabel?: string;
  digits?: number;
}) {
  if (!active || !payload?.length) return null;
  const row = payload[0]?.payload || {};
  const title = String(row.label || row.name || label || "");
  return (
    <div className="rounded-lg border border-line bg-panel px-3 py-2 text-sm shadow">
      {title ? <div className="font-medium text-slate-100">{title}</div> : null}
      {row.algorithm ? <div className="text-xs text-slate-400">{String(row.algorithm)}</div> : null}
      {payload.map((item, i) => (
        <div key={i} className="text-slate-200">
          {valueLabel || metricLabel(String(item.name || "value"))}: {formatMetric(item.value, digits)}
        </div>
      ))}
    </div>
  );
}

export function ExperimentMetricChart({
  rows,
  metricName,
}: {
  rows: Array<{ label: string; algorithm?: string; value: number }>;
  metricName?: string;
}) {
  const height = Math.max(240, rows.length * 52);
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 8, right: 56, left: 8, bottom: 8 }}>
          <CartesianGrid stroke="#243049" horizontal={false} />
          <XAxis
            type="number"
            stroke="#94a3b8"
            tickFormatter={(v) => formatMetric(v, 2)}
          />
          <YAxis
            type="category"
            dataKey="label"
            stroke="#94a3b8"
            width={220}
            tick={{ fontSize: 11 }}
          />
          <Tooltip content={<ChartTooltip valueLabel={metricLabel(metricName)} />} />
          <Bar dataKey="value" fill="#3b82f6" radius={[0, 4, 4, 0]}>
            <LabelList
              dataKey="value"
              position="right"
              fill="#e2e8f0"
              formatter={(v: number) => formatMetric(v, 4)}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function MetricsTable({ metrics }: { metrics?: Record<string, unknown> | null }) {
  if (!metrics) return <Empty label="No measured metrics for this run." />;
  const rows = Object.entries(metrics).filter(([key, value]) => {
    if (SKIP_METRIC_KEYS.has(key)) return false;
    return value === null || typeof value === "number" || typeof value === "string";
  });
  if (rows.length === 0) return <Empty label="No scalar metrics to display." />;
  return (
    <table className="table">
      <thead>
        <tr>
          <th>Metric</th>
          <th>Value</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([name, value]) => (
          <tr key={name}>
            <td className="capitalize">{metricLabel(name)}</td>
            <td className="font-mono">{formatNamedMetric(name, value)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ConfusionMatrixView({
  data,
}: {
  data?: { labels?: string[]; matrix?: number[][] } | null;
}) {
  if (!data?.matrix?.length || !data.labels?.length) {
    return <Empty label="Confusion matrix is not available for this run." />;
  }
  const max = Math.max(...data.matrix.flat(), 1);
  return (
    <div className="overflow-x-auto">
      <table className="table">
        <thead>
          <tr>
            <th>Actual \ Predicted</th>
            {data.labels.map((label) => (
              <th key={label}>{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.matrix.map((row, i) => (
            <tr key={data.labels![i]}>
              <th>{data.labels![i]}</th>
              {row.map((cell, j) => (
                <td
                  key={`${i}-${j}`}
                  className="text-center font-mono"
                  style={{ background: `rgba(59, 130, 246, ${0.12 + 0.7 * (cell / max)})` }}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function FeatureImportanceBars({
  rows,
}: {
  rows?: Array<{ feature: string; importance: number }> | null;
}) {
  if (!rows?.length) return <Empty label="Feature importance is not available for this run." />;
  const maxAbs = Math.max(...rows.map((r) => Math.abs(Number(r.importance) || 0)), 1e-9);
  return (
    <div className="space-y-2">
      {rows.map((row) => {
        const value = Number(row.importance) || 0;
        const width = `${(Math.abs(value) / maxAbs) * 50}%`;
        return (
          <div key={row.feature} className="grid grid-cols-[8.5rem_1fr_4.5rem] items-center gap-2 text-sm">
            <div className="truncate text-slate-300" title={row.feature}>{row.feature}</div>
            <div className="relative h-3 rounded bg-ink">
              <div className="absolute inset-y-0 left-1/2 w-px bg-line" />
              <div
                className={`absolute inset-y-0 rounded ${value < 0 ? "bg-amber-400" : "bg-good"}`}
                style={value < 0 ? { right: "50%", width } : { left: "50%", width }}
              />
            </div>
            <div className="text-right font-mono text-xs">{formatMetric(value, 4)}</div>
          </div>
        );
      })}
    </div>
  );
}

export function CrossValidationTable({ cv }: { cv?: Record<string, unknown> | null }) {
  if (!cv) return <Empty label="Cross-validation was not recorded for this run." />;
  if (cv.error) return <p className="text-sm text-amber-200">Cross-validation failed: {String(cv.error)}</p>;
  const scores = Array.isArray(cv.scores) ? (cv.scores as number[]) : [];
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-400">Scoring</div>
          <div>{metricLabel(String(cv.scoring || "score"))}</div>
        </div>
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-400">Mean</div>
          <div className="font-mono">{formatMetric(cv.mean)}</div>
        </div>
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-400">Std</div>
          <div className="font-mono">{formatMetric(cv.std)}</div>
        </div>
      </div>
      <table className="table">
        <thead>
          <tr>
            <th>Fold</th>
            <th>Score</th>
          </tr>
        </thead>
        <tbody>
          {scores.map((score, i) => (
            <tr key={i}>
              <td>{i + 1}</td>
              <td className="font-mono">{formatMetric(score)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ErrorAnalysisTable({
  analysis,
}: {
  analysis?: { n_test?: number; sample?: Array<{ y_true: unknown; y_pred: unknown }> } | null;
}) {
  if (!analysis) return <Empty label="Error analysis is not available for this run." />;
  const sample = analysis.sample || [];
  const mismatches = sample.filter((row) => String(row.y_true) !== String(row.y_pred)).length;
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-3 text-sm">
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-400">Test rows</div>
          <div>{analysis.n_test ?? "—"}</div>
        </div>
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-400">Sample shown</div>
          <div>{sample.length}</div>
        </div>
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-400">Mismatches in sample</div>
          <div>{mismatches}</div>
        </div>
      </div>
      <div className="max-h-64 overflow-auto">
        <table className="table">
          <thead>
            <tr>
              <th>#</th>
              <th>Actual</th>
              <th>Predicted</th>
              <th>Match</th>
            </tr>
          </thead>
          <tbody>
            {sample.map((row, i) => {
              const match = String(row.y_true) === String(row.y_pred);
              return (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td>{String(row.y_true)}</td>
                  <td>{String(row.y_pred)}</td>
                  <td className={match ? "text-green-300" : "text-amber-200"}>{match ? "yes" : "no"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function CountBars({
  counts,
  emptyLabel = "No distribution yet.",
}: {
  counts?: Record<string, number> | null;
  emptyLabel?: string;
}) {
  const rows = Object.entries(counts || {}).map(([label, value]) => ({ label, value: Number(value) || 0 }));
  if (rows.length === 0) return <Empty label={emptyLabel} />;
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <div className="space-y-2">
      {rows.map((row) => (
        <div key={row.label} className="grid grid-cols-[minmax(0,9rem)_1fr_3rem] items-center gap-2 text-sm">
          <div className="truncate text-slate-300" title={row.label}>{row.label}</div>
          <div className="h-3 rounded bg-ink">
            <div className="h-3 rounded bg-accent" style={{ width: `${(row.value / max) * 100}%` }} />
          </div>
          <div className="text-right font-mono">{row.value}</div>
        </div>
      ))}
    </div>
  );
}

export function PredictionResultCard({ result }: { result: any }) {
  if (!result) return <Empty label="No prediction yet." />;
  if (Array.isArray(result.results)) {
    return (
      <div className="space-y-3">
        <div className="text-sm text-slate-400">{result.count} batch predictions returned by serving</div>
        <div className="max-h-72 overflow-auto">
          <table className="table">
            <thead>
              <tr>
                <th>#</th>
                <th>Prediction</th>
                <th>Probability</th>
              </tr>
            </thead>
            <tbody>
              {result.results.map((row: any, i: number) => (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td>{String(row.prediction)}</td>
                  <td className="font-mono">{row.probability == null ? "—" : formatMetric(row.probability)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Prediction</div>
        <div className="mt-1 text-3xl font-semibold">{String(result.prediction)}</div>
      </div>
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Probability</div>
        <div className="mt-1 text-3xl font-semibold">
          {result.probability == null ? "—" : formatMetric(result.probability)}
        </div>
      </div>
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Model version</div>
        <div className="mt-1 text-lg">v{result.model_version ?? "—"}</div>
      </div>
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Latency</div>
        <div className="mt-1 text-lg">{formatLatency(result.latency_ms)}</div>
      </div>
      {result.request_id ? (
        <div className="sm:col-span-2 text-xs text-slate-400">Request {result.request_id}</div>
      ) : null}
    </div>
  );
}

export function PredictionHistoryTable({ history }: { history?: any[] | null }) {
  if (!history?.length) return <Empty label="No prediction history yet." />;
  return (
    <div className="max-h-72 overflow-auto">
      <table className="table">
        <thead>
          <tr>
            <th>Time</th>
            <th>Status</th>
            <th>Prediction</th>
            <th>Probability</th>
            <th>Latency</th>
            <th>Source</th>
          </tr>
        </thead>
        <tbody>
          {history.map((row) => (
            <tr key={row.id}>
              <td>{formatTime(row.created_at)}</td>
              <td>{row.status}</td>
              <td>{row.prediction?.prediction == null ? "—" : String(row.prediction.prediction)}</td>
              <td className="font-mono">
                {row.prediction?.probability == null ? "—" : formatMetric(row.prediction.probability)}
              </td>
              <td>{formatLatency(row.latency_ms)}</td>
              <td>{row.source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function FeatureDistributionTable({
  distributions,
}: {
  distributions?: Record<string, any> | null;
}) {
  const entries = Object.entries(distributions || {});
  if (entries.length === 0) return <Empty label="No feature distributions recorded yet." />;
  return (
    <div className="space-y-4">
      {entries.map(([name, dist]) => (
        <div key={name}>
          <div className="mb-1 text-sm font-medium">{name}</div>
          {dist?.type === "numeric" ? (
            <table className="table">
              <thead>
                <tr>
                  <th>Count</th>
                  <th>Mean</th>
                  <th>Min</th>
                  <th>Max</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>{dist.count ?? "—"}</td>
                  <td className="font-mono">{formatMetric(dist.mean, 3)}</td>
                  <td className="font-mono">{formatMetric(dist.min, 3)}</td>
                  <td className="font-mono">{formatMetric(dist.max, 3)}</td>
                </tr>
              </tbody>
            </table>
          ) : (
            <CountBars counts={dist?.counts} emptyLabel={`No values recorded for ${name}.`} />
          )}
        </div>
      ))}
    </div>
  );
}

export function DriftFeatureTable({ features }: { features?: any[] | null }) {
  if (!features?.length) return <Empty label="No feature drift results." />;
  return (
    <div className="overflow-x-auto">
      <table className="table">
        <thead>
          <tr>
            <th>Feature</th>
            <th>Type</th>
            <th>Test</th>
            <th>Statistic</th>
            <th>p-value</th>
            <th>PSI</th>
            <th>Missing ref</th>
            <th>Missing cur</th>
            <th>Drifted</th>
          </tr>
        </thead>
        <tbody>
          {features.map((row) => (
            <tr key={row.feature}>
              <td>{row.feature}</td>
              <td>{row.type}</td>
              <td>{row.test}</td>
              <td className="font-mono">
                {formatMetric(row.ks_statistic ?? row.chi2_statistic, 4)}
              </td>
              <td className="font-mono">{formatMetric(row.ks_pvalue ?? row.chi2_pvalue, 4)}</td>
              <td className="font-mono">{row.psi == null ? "—" : formatMetric(row.psi, 4)}</td>
              <td>{formatPercent(row.missing_reference)}</td>
              <td>{formatPercent(row.missing_current)}</td>
              <td className={row.drifted ? "text-red-300" : "text-green-300"}>{row.drifted ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function KeyValueTable({ data }: { data?: Record<string, unknown> | null }) {
  if (!data) return <Empty label="No values." />;
  return (
    <table className="table">
      <tbody>
        {Object.entries(data).map(([key, value]) => (
          <tr key={key}>
            <td className="capitalize text-slate-400">{metricLabel(key)}</td>
            <td className="font-mono">
              {typeof value === "number" ? formatMetric(value) : String(value ?? "—")}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function CompactMetrics({ metrics }: { metrics?: Record<string, unknown> | null }) {
  if (!metrics) return <span className="text-slate-500">—</span>;
  const keys = ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "mae", "rmse", "r2"].filter(
    (k) => metrics[k] !== undefined && metrics[k] !== null,
  );
  if (keys.length === 0) {
    return (
      <span className="text-xs text-slate-400">
        {Object.keys(metrics)
          .filter((k) => !SKIP_METRIC_KEYS.has(k))
          .slice(0, 4)
          .map((k) => `${metricLabel(k)} ${formatNamedMetric(k, metrics[k])}`)
          .join(" · ")}
      </span>
    );
  }
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
      {keys.map((k) => (
        <span key={k}>
          <span className="text-slate-400">{metricLabel(k)}</span>{" "}
          <span className="font-mono">{formatNamedMetric(k, metrics[k])}</span>
        </span>
      ))}
    </div>
  );
}

export function ComparisonMetricsTable({
  production,
  candidate,
}: {
  production?: Record<string, unknown> | null;
  candidate?: Record<string, unknown> | null;
}) {
  const keys = Array.from(
    new Set([
      ...Object.keys(production || {}),
      ...Object.keys(candidate || {}),
    ]),
  ).filter((k) => !SKIP_METRIC_KEYS.has(k));
  if (keys.length === 0) return <Empty label="No comparison metrics yet." />;
  return (
    <table className="table">
      <thead>
        <tr>
          <th>Metric</th>
          <th>Production</th>
          <th>Candidate</th>
        </tr>
      </thead>
      <tbody>
        {keys.map((key) => (
          <tr key={key}>
            <td className="capitalize">{metricLabel(key)}</td>
            <td className="font-mono">{formatNamedMetric(key, production?.[key])}</td>
            <td className="font-mono">{formatNamedMetric(key, candidate?.[key])}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function SampleRequestView({ sample }: { sample?: any }) {
  if (!sample) return <Empty label="No sample request." />;
  const features = sample.body?.features || {};
  return (
    <div className="space-y-3 text-sm">
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Method and URL</div>
        <div className="font-mono">
          {sample.method} {sample.url}
        </div>
      </div>
      <div>
        <div className="mb-1 text-xs uppercase tracking-wide text-slate-400">Headers</div>
        <table className="table">
          <tbody>
            {Object.entries(sample.headers || {}).map(([key, value]) => (
              <tr key={key}>
                <td>{key}</td>
                <td className="font-mono">{String(value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div>
        <div className="mb-1 text-xs uppercase tracking-wide text-slate-400">Feature payload</div>
        <table className="table">
          <thead>
            <tr>
              <th>Feature</th>
              <th>Example value</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(features).map(([key, value]) => (
              <tr key={key}>
                <td>{key}</td>
                <td className="font-mono">{value === null || value === undefined ? "—" : String(value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function DatasetProfileTables({ profile }: { profile: any }) {
  const distributions = profile?.distributions || {};
  const outliers = profile?.outliers || {};
  const correlations = profile?.correlations || {};
  return (
    <div className="space-y-4">
      <div>
        <div className="mb-2 text-sm text-slate-400">Distributions</div>
        <div className="overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Column</th>
                <th>Type</th>
                <th>Summary</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(distributions).map(([name, dist]: [string, any]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td>{dist.type}</td>
                  <td className="text-xs">
                    {dist.type === "numeric"
                      ? `mean ${formatMetric(dist.mean, 3)} · min ${formatMetric(dist.min, 3)} · max ${formatMetric(dist.max, 3)} · p50 ${formatMetric(dist.p50, 3)}`
                      : (dist.top || [])
                          .slice(0, 4)
                          .map((item: any) => `${item.value} (${item.count})`)
                          .join(", ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div>
        <div className="mb-2 text-sm text-slate-400">Outliers (IQR)</div>
        {Object.keys(outliers).length === 0 ? (
          <p className="text-sm text-slate-400">No numeric outlier summary.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Column</th>
                <th>Count</th>
                <th>Lower</th>
                <th>Upper</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(outliers).map(([name, row]: [string, any]) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td>{row.count}</td>
                  <td className="font-mono">{formatMetric(row.lower, 3)}</td>
                  <td className="font-mono">{formatMetric(row.upper, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      <div>
        <div className="mb-2 text-sm text-slate-400">Correlations</div>
        {!correlations.columns?.length ? (
          <p className="text-sm text-slate-400">Not enough numeric columns for a correlation matrix.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th></th>
                  {correlations.columns.map((col: string) => (
                    <th key={col}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {correlations.matrix.map((row: number[], i: number) => (
                  <tr key={correlations.columns[i]}>
                    <th>{correlations.columns[i]}</th>
                    {row.map((value, j) => (
                      <td key={`${i}-${j}`} className="font-mono">
                        {formatMetric(value, 3)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export function MeasuredPerformance({ data }: { data?: Record<string, unknown> | null }) {
  if (!data) {
    return <p className="text-sm text-slate-400">Measured performance is shown only when labels exist.</p>;
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Labeled predictions</div>
        <div className="text-2xl">{String(data.labeled_count ?? "—")}</div>
      </div>
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-400">Accuracy</div>
        <div className="text-2xl">{formatMetric(data.accuracy)}</div>
      </div>
    </div>
  );
}

export function ProxyIndicators({ data }: { data?: Record<string, unknown> | null }) {
  if (!data) return null;
  return (
    <div className="mt-3 space-y-2 text-sm">
      <p className="text-slate-400">{String(data.note || "Proxy indicators are not measured model performance.")}</p>
      <div>
        Error rate <span className="font-mono">{formatPercent(data.error_rate)}</span>
      </div>
    </div>
  );
}

