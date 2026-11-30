"use client";

import { useLang } from "../context/LanguageContext";

// Ranges match the validation on the server (SoilTestIn in schemas.py).
export const LAB_FIELDS = [
  { key: "nitrogen", icon: "🌿", label: "Nitrogen (N)", unit: "kg/ha", tone: "green", min: 0, max: 2000 },
  { key: "phosphorus", icon: "🌸", label: "Phosphorus (P)", unit: "kg/ha", tone: "pink", min: 0, max: 2000 },
  { key: "potassium", icon: "🍌", label: "Potassium (K)", unit: "kg/ha", tone: "amber", min: 0, max: 5000 },
  { key: "ph", icon: "🧪", label: "pH", unit: "0–14", tone: "purple", min: 0, max: 14 },
  { key: "organic_matter", icon: "🍂", label: "Organic matter", unit: "%", tone: "brown", min: 0, max: 30 },
  { key: "moisture", icon: "💧", label: "Moisture", unit: "%", tone: "blue", min: 0, max: 100 },
];

export const EMPTY_LAB_VALUES = Object.fromEntries(LAB_FIELDS.map((f) => [f.key, ""]));

/**
 * Turns the form's strings into an API body.
 * status: "empty" (nothing typed), "ready" (body is valid) or "invalid" (message says why).
 */
export function readLabValues(values, t) {
  const filled = LAB_FIELDS.filter((f) => values[f.key] !== "");
  if (filled.length === 0) return { status: "empty" };
  if (filled.length < LAB_FIELDS.length) {
    return { status: "invalid", message: t ? t("analyze.enterAll") : "Fill in all six lab values." };
  }
  const body = {};
  for (const f of LAB_FIELDS) {
    const n = Number(values[f.key]);
    if (!Number.isFinite(n) || n < f.min || n > f.max) {
      const name = t ? t(`lab.${f.key}`) : f.label;
      return { status: "invalid", message: t ? t("lab.range", { label: name, min: f.min, max: f.max }) : `${name} must be between ${f.min} and ${f.max}.` };
    }
    body[f.key] = n;
  }
  return { status: "ready", body };
}

// Icon-driven inputs for the six lab readings plus an optional field name.
export default function LabValuesForm({ values, onChange, fieldName, onFieldNameChange }) {
  const { t } = useLang();
  return (
    <div>
      <label className="field">
        <span className="field-label">🌾 {t("lab.field")}</span>
        <input
          className="input"
          value={fieldName}
          onChange={(e) => onFieldNameChange(e.target.value)}
          maxLength={100}
          placeholder={t("lab.fieldPh")}
        />
      </label>

      <div className="nutrients">
        {LAB_FIELDS.map((f) => (
          <label key={f.key} className={`nutrient tone-${f.tone}`}>
            <span className="nutrient-head">
              <span className="nutrient-icon" aria-hidden="true">
                {f.icon}
              </span>
              <span className="nutrient-name">{t(`lab.${f.key}`)}</span>
            </span>
            <span className="nutrient-input">
              <input
                className="input"
                type="number"
                inputMode="decimal"
                step="any"
                min={f.min}
                max={f.max}
                placeholder="0"
                value={values[f.key]}
                onChange={(e) => onChange({ ...values, [f.key]: e.target.value })}
              />
              <span className="unit">{f.unit}</span>
            </span>
          </label>
        ))}
      </div>
    </div>
  );
}
