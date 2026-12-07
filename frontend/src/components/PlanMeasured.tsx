import { useEffect, useState } from "react";
import { api, plans } from "../api";
import type { Config, HardwareProfile, Measurement, ModelProfile, OptimisationResult, ProjectSpec } from "../types";
import { fmt } from "./common";

/** Predicted vs measured, plan by plan: the analysed setup of today and every saved plan, each as its
 * predicted range (low..high) with the central value, and any real measurement of the same model,
 * hardware, precision and batch on top. Nothing here is estimated twice: the ranges are the engine's,
 * the measured points are the stored measurements, and a plan without one says so. */

interface Band { value: number; low: number; high: number; unit: string; provenance: string }

interface Row {
  key: string;
  label: string;
  version?: number;
  original: boolean;
  modelId: string;
  deviceId: string;
  config: Config;
  metrics: Record<string, Band>;
}

// What the engine predicts, and the field of a stored measurement that measures the same thing.
const METRICS: { key: string; alt?: string; title: string; measured: keyof Measurement }[] = [
  { key: "batch_time", alt: "latency", title: "Time per batch", measured: "latency_ms_mean" },
  { key: "power_avg", title: "Average power", measured: "power_w_avg" },
  { key: "temperature", title: "Peak temperature", measured: "temperature_c_max" },
];

const PLAN_COLOURS = ["var(--lvl-model)", "var(--lvl-hw)", "var(--lvl-design)", "var(--info)", "var(--warn)"];
const colourOf = (r: Row, i: number) => (r.original ? "var(--accent-strong)" : PLAN_COLOURS[(i - 1) % PLAN_COLOURS.length]);

function bandOf(metrics: Record<string, Band> | undefined, m: (typeof METRICS)[number]): Band | null {
  return metrics?.[m.key] ?? (m.alt ? metrics?.[m.alt] : undefined) ?? null;
}

/** A measurement counts for a setup only when it ran the same model, hardware, precision and batch, and
 * whatever power mode, cooling and input size it recorded are the setup's too. A measurement that did not
 * record them still counts, as the verify step treats it. */
function sameSetup(x: Measurement, row: Row): boolean {
  const c = row.config;
  return x.model_id === row.modelId && x.device_id === row.deviceId && x.precision === c.precision && x.batch === c.batch
    && (!x.power_mode_id || x.power_mode_id === c.power_mode_id)
    && (!x.cooling_id || x.cooling_id === c.cooling_id)
    && (x.resolution_scale == null || Math.abs(x.resolution_scale - c.resolution_scale) < 1e-6);
}

function measuredFor(row: Row, all: Measurement[], field: keyof Measurement): number[] {
  return all
    .filter((x) => sameSetup(x, row))
    .map((x) => x[field])
    .filter((v): v is number => typeof v === "number" && v > 0);
}

const W = 760;
const LABEL_W = 220;
const ROW_H = 40;
const TOP = 10;
const AXIS_H = 30;

function ticksFor(lo: number, hi: number, log: boolean): number[] {
  if (log) {
    const out: number[] = [];
    for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++)
      for (const m of [1, 2, 5]) if (m * 10 ** e >= lo && m * 10 ** e <= hi) out.push(m * 10 ** e);
    return out;
  }
  const step = 10 ** Math.floor(Math.log10((hi - lo) / 4 || 1));
  const nice = [1, 2, 5, 10].map((k) => k * step).find((s) => (hi - lo) / s <= 6) ?? step * 10;
  const out: number[] = [];
  for (let v = Math.ceil(lo / nice) * nice; v <= hi; v += nice) out.push(Number(v.toPrecision(6)));
  return out;
}

function MetricChart({ rows, metric, measurements }: { rows: Row[]; metric: (typeof METRICS)[number]; measurements: Measurement[] }) {
  const shown = rows.map((r, i) => ({ r, i, b: bandOf(r.metrics, metric), meas: measuredFor(r, measurements, metric.measured) })).filter((x) => x.b);
  if (!shown.length) return null;
  const unit = shown[0].b!.unit;
  const values = shown.flatMap((x) => [x.b!.low, x.b!.high, x.b!.value, ...x.meas]).filter((v) => v > 0);
  let lo = Math.min(...values);
  let hi = Math.max(...values);
  const log = hi / lo > 15;
  if (log) {
    lo /= 1.4;
    hi *= 1.4;
  } else {
    const pad = (hi - lo) * 0.12 || hi * 0.1;
    lo = Math.max(0, lo - pad);
    hi += pad;
  }
  const x = (v: number) =>
    LABEL_W + (log ? (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)) : (v - lo) / (hi - lo)) * (W - LABEL_W - 16);
  const H = TOP + shown.length * ROW_H + AXIS_H;
  const ticks = ticksFor(lo, hi, log);
  const desc = shown
    .map(({ r, b, meas }) => `${r.label}: predicted ${fmt(b!.value)} ${unit} (${fmt(b!.low)} to ${fmt(b!.high)})${meas.length ? `, measured ${meas.map(fmt).join(", ")} ${unit}` : ", not measured"}`)
    .join("; ");

  return (
    <figure className="pm-chart">
      <figcaption>
        <strong>{metric.title}</strong> <span className="muted">{unit}{log ? ", log scale" : ""}</span>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={`${metric.title}. ${desc}`}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={TOP - 4} y2={H - AXIS_H + 4} className="grid" />
            <text x={x(t)} y={H - 10} textAnchor="middle" className="axis">{fmt(t)}</text>
          </g>
        ))}
        {shown.map(({ r, i, b, meas }, n) => {
          const y = TOP + n * ROW_H + ROW_H / 2;
          const c = colourOf(r, i);
          const inside = meas.map((m) => m >= b!.low && m <= b!.high);
          return (
            <g key={r.key}>
              {n % 2 === 0 && <rect x={0} y={y - ROW_H / 2} width={W} height={ROW_H} className="pm-stripe" />}
              <text x={8} y={y - 2} className="pm-label">{r.label.length > 30 ? `${r.label.slice(0, 29)}…` : r.label}</text>
              <text x={8} y={y + 13} className="axis">{r.original ? "today, analysed" : `saved plan v${r.version}`}</text>
              <rect x={x(b!.low)} y={y - 7} width={Math.max(2, x(b!.high) - x(b!.low))} height={14} rx={7} style={{ fill: c, opacity: 0.22 }} />
              <line x1={x(b!.value)} x2={x(b!.value)} y1={y - 10} y2={y + 10} style={{ stroke: c, strokeWidth: 3 }} />
              {meas.map((m, k) => (
                <path key={k} d={`M ${x(m)} ${y - 8} L ${x(m) + 8} ${y} L ${x(m)} ${y + 8} L ${x(m) - 8} ${y} Z`}
                  className={inside[k] ? "pm-meas" : "pm-meas pm-out"} />
              ))}
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

export default function PlanMeasured({ projectId, res, spec, devices, models }: {
  projectId: number;
  res: OptimisationResult | null;
  spec: ProjectSpec;
  devices: HardwareProfile[];
  models: ModelProfile[];
}) {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [measurements, setMeasurements] = useState<Measurement[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const out: Row[] = [];
        if (res) {
          out.push({ key: "original", label: "Original setup", original: true, modelId: spec.model_id, deviceId: spec.device_id,
            config: res.baseline.config, metrics: res.baseline.metrics as Record<string, Band> }); // fmt: skip
        }
        const list = await plans.list(projectId);
        const full = await Promise.all(list.map((p) => plans.get(projectId, p.id)));
        for (const p of full) {
          if (!p.analysis) continue;
          out.push({ key: `plan-${p.id}`, label: p.name, version: p.version, original: false,
            modelId: p.analysis.applied.model_id, deviceId: p.analysis.applied.device_id,
            config: p.analysis.plan.config, metrics: p.analysis.plan.metrics }); // fmt: skip
        }
        const verify = await api.verify();
        if (!live) return;
        setRows(out);
        setMeasurements(verify.rows.map((r) => r.measurement));
      } catch (e) {
        if (live) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      live = false;
    };
  }, [projectId, res, spec.model_id, spec.device_id]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!rows) return <div className="panel skeleton" aria-busy="true"><div className="sk-line w60" /><div className="sk-line w90" /></div>;
  if (!rows.length)
    return (
      <section className="panel empty-state">
        <h2>Nothing to compare yet</h2>
        <p>Run the analysis and save a plan; each one then appears here with its predicted range.</p>
      </section>
    );

  const nameOf = (r: Row) =>
    `${models.find((m) => m.id === r.modelId)?.name ?? r.modelId} on ${devices.find((d) => d.id === r.deviceId)?.name ?? r.deviceId}, ${r.config.precision}, batch ${r.config.batch}`;
  const measuredCount = rows.filter((r) => METRICS.some((m) => measuredFor(r, measurements, m.measured).length)).length;

  return (
    <section className="panel pm">
      <h2>Your plans, predicted and measured</h2>
      <p>
        Each bar is a <strong>predicted range</strong> (the engine's low to high), the line inside it is the predicted value, and a
        diamond is a <strong>real measurement</strong> of the same model, hardware and settings.
        {measuredCount === 0
          ? " None of these setups has been measured yet, so only predictions are shown."
          : ` ${measuredCount} of ${rows.length} ${rows.length === 1 ? "setup has" : "setups have"} real measurements.`}
      </p>
      <ul className="pm-legend" aria-hidden="true">
        {rows.map((r, i) => (
          <li key={r.key}><span className="pm-swatch" style={{ background: colourOf(r, i) }} />{r.label}{r.version ? ` v${r.version}` : ""}</li>
        ))}
        <li><span className="pm-diamond" />measured, inside the range</li>
        <li><span className="pm-diamond pm-out" />measured, outside it</li>
      </ul>
      <div className="pm-grid">
        {METRICS.map((m) => <MetricChart key={m.key} rows={rows} metric={m} measurements={measurements} />)}
      </div>
      <details className="pm-table">
        <summary>Every number, as a table</summary>
        <div className="table-wrap">
          <table className="tbl">
            <thead>
              <tr><th>Setup</th>{METRICS.map((m) => <th key={m.key} className="num">{m.title}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.key}>
                  <td><strong>{r.label}</strong>{r.version ? <span className="muted"> v{r.version}</span> : null}<small className="block muted">{nameOf(r)}</small></td>
                  {METRICS.map((m) => {
                    const b = bandOf(r.metrics, m);
                    const meas = measuredFor(r, measurements, m.measured);
                    return (
                      <td key={m.key} className="num">
                        {b ? <>{fmt(b.value)} {b.unit} <small className="block muted">predicted, {fmt(b.low)}–{fmt(b.high)}</small></> : "–"}
                        <small className="block">{meas.length ? `measured ${meas.map(fmt).join(", ")}` : <span className="muted">not measured</span>}</small>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
