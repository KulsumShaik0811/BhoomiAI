// The API sends UTC times without a timezone suffix (e.g. "2026-11-27T12:38:37").
// Add the "Z" so the browser shows them in the user's local time.
export function formatDateTime(value, locale) {
  if (!value) return "";
  const hasZone = /(Z|[+-]\d\d:?\d\d)$/i.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}
