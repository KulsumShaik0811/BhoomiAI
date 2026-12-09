// The API sends UTC times without a timezone suffix (e.g. "2026-11-27T12:38:37").
// Add the "Z" so the browser shows them in the user's local time.
export function formatDateTime(value, locale) {
  if (!value) return "";
  const hasZone = /(Z|[+-]\d\d:?\d\d)$/i.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}

// A Date from an API time (same UTC handling as formatDateTime).
export function toDate(value) {
  if (!value) return null;
  const hasZone = /(Z|[+-]\d\d:?\d\d)$/i.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(value, locale) {
  const date = toDate(value);
  return date ? date.toLocaleDateString(locale, { dateStyle: "medium" }) : "";
}
