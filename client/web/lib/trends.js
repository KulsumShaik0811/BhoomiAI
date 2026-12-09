// Soil trends: group saved tests by field and say whether each reading is improving.
// Pure functions, so they are easy to test: see scripts-free check in the project README.
import { NUTRIENT_RANGES } from "./ranges";

export const METRICS = [
  { key: "nitrogen", unit: "kg/ha" },
  { key: "phosphorus", unit: "kg/ha" },
  { key: "potassium", unit: "kg/ha" },
  { key: "organic_matter", unit: "%" },
  { key: "ph", unit: "" },
];

const STEADY_BELOW = 0.03; // a change in "goodness" smaller than this counts as steady

export const fieldKey = (name) => (name || "").trim().toLowerCase();

// Tests grouped by field name (same name, ignoring case and spaces), oldest first inside each group.
// Groups are ordered by their most recent test. `label` is null for tests saved without a field name.
export function groupByField(tests) {
  const groups = new Map();
  for (const test of tests) {
    const key = fieldKey(test.field_name);
    if (!groups.has(key)) groups.set(key, { key, label: (test.field_name || "").trim() || null, tests: [] });
    groups.get(key).tests.push(test);
  }
  const list = [...groups.values()];
  for (const g of list) g.tests.sort((a, b) => (a.created_at < b.created_at ? -1 : a.created_at > b.created_at ? 1 : a.id - b.id));
  list.sort((a, b) => {
    const la = a.tests[a.tests.length - 1], lb = b.tests[b.tests.length - 1];
    return la.created_at < lb.created_at ? 1 : -1;
  });
  return list;
}

// 0 (poor) to 1 (good). Nutrients: below the "low" cut-off is poor, the medium range is fair to good,
// and anything above "high" counts as fully good. pH: best inside 6.5 to 7.5, worse the further outside.
export function goodness(key, value) {
  if (key === "ph") {
    const d = Math.max(0, 6.5 - value, value - 7.5);
    return 1 - Math.min(1, d / 2.5);
  }
  const [low, high] = NUTRIENT_RANGES[key];
  if (value < low) return 0.5 * (value / low);
  if (value >= high) return 1;
  return 0.5 + 0.5 * ((value - low) / (high - low));
}

// Compares the first and the last saved test.
export function trendOf(key, values) {
  if (values.length < 2) return { status: "notEnough", from: values[0], to: values[0] };
  const from = values[0], to = values[values.length - 1];
  const delta = goodness(key, to) - goodness(key, from);
  const status = delta > STEADY_BELOW ? "improving" : delta < -STEADY_BELOW ? "declining" : "steady";
  return { status, from, to };
}
