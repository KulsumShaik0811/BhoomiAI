// Cut-offs used to draw the range bars. They mirror THRESHOLDS and PH_BANDS in
// server/api/app/services/soil_analysis.py: change both together.

const OM_TO_OC = 1.724;

// [low below, high above]
export const NUTRIENT_RANGES = {
  nitrogen: [280, 560],
  phosphorus: [10, 25],
  potassium: [108, 280],
  organic_matter: [0.5 * OM_TO_OC, 0.75 * OM_TO_OC], // the app rates organic carbon; OM = OC x 1.724
};

export const PH_SCALE = { min: 4, max: 10, bands: [5.5, 6.5, 7.5, 8.5] };

const clamp01 = (n) => Math.min(1, Math.max(0, n));

// Three zones (low, medium, high) as percentages, plus where the value sits.
export function nutrientGauge(key, value) {
  const [low, high] = NUTRIENT_RANGES[key];
  const max = high * 1.5;
  const lowPct = (low / max) * 100;
  const midPct = ((high - low) / max) * 100;
  return { zones: [lowPct, midPct, 100 - lowPct - midPct], at: clamp01(value / max) * 100 };
}

// Five pH bands from strongly acidic to strongly alkaline.
export function phGauge(value) {
  const { min, max, bands } = PH_SCALE;
  const edges = [min, ...bands, max];
  const zones = edges.slice(1).map((edge, i) => ((edge - edges[i]) / (max - min)) * 100);
  return { zones, at: clamp01((value - min) / (max - min)) * 100 };
}
