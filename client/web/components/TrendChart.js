"use client";

import { NUTRIENT_RANGES, PH_SCALE } from "../lib/ranges";

const W = 320, H = 150, PAD = { l: 8, r: 14, t: 12, b: 22 };
const BAND = { low: "#ebb9aa", mid: "#a9d4b4", high: "#86b8a4", warn: "#f0dc9c" };

// Line chart of one reading over the saved tests (evenly spaced, oldest on the left),
// drawn over the same low / medium / high bands the range bars use.
export default function TrendChart({ metric, points, label, firstLabel, lastLabel }) {
  const key = metric.key;
  const values = points.map((p) => p.value);
  let lo, hi, bands;
  if (key === "ph") {
    const edges = [PH_SCALE.min, ...PH_SCALE.bands, PH_SCALE.max];
    const colours = [BAND.low, BAND.warn, BAND.mid, BAND.warn, BAND.low];
    lo = Math.min(PH_SCALE.min, ...values);
    hi = Math.max(PH_SCALE.max, ...values);
    bands = edges.slice(1).map((e, i) => ({ from: edges[i], to: e, c: colours[i] }));
  } else {
    const [low, high] = NUTRIENT_RANGES[key];
    lo = 0;
    hi = Math.max(high * 1.5, Math.max(...values) * 1.1);
    bands = [{ from: 0, to: low, c: BAND.low }, { from: low, to: high, c: BAND.mid }, { from: high, to: hi, c: BAND.high }];
  }
  const x = (i) => PAD.l + (values.length === 1 ? (W - PAD.l - PAD.r) / 2 : (i / (values.length - 1)) * (W - PAD.l - PAD.r));
  const y = (v) => PAD.t + (1 - (v - lo) / (hi - lo)) * (H - PAD.t - PAD.b);
  const path = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const fmt = (v) => (key === "ph" ? v.toFixed(1) : Math.round(v * 10) / 10);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="trend-svg" role="img"
      aria-label={`${label}: ${values.map(fmt).join(", ")}`}>
      {bands.map((b, i) => {
        const top = Math.max(y(Math.min(b.to, hi)), PAD.t), bottom = Math.min(y(Math.max(b.from, lo)), H - PAD.b);
        return <rect key={i} x={PAD.l} width={W - PAD.l - PAD.r} y={top} height={Math.max(0, bottom - top)} fill={b.c} opacity="0.55" />;
      })}
      <path d={path} fill="none" stroke="#1f5c3a" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
      {values.map((v, i) => (
        <circle key={i} cx={x(i)} cy={y(v)} r={i === values.length - 1 ? 5 : 3.5} fill="#fff" stroke="#1f5c3a" strokeWidth="2.2" />
      ))}
      {values.length >= 2 && (
        <text x={x(values.length - 1)} y={Math.max(PAD.t + 8, y(values[values.length - 1]) - 10)} textAnchor="end" className="trend-val">
          {fmt(values[values.length - 1])}
        </text>
      )}
      <text x={PAD.l} y={H - 6} className="trend-date">{firstLabel}</text>
      {values.length >= 2 && <text x={W - PAD.r} y={H - 6} textAnchor="end" className="trend-date">{lastLabel}</text>}
    </svg>
  );
}
