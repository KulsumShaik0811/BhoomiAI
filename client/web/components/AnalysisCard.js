"use client";

import { useEffect, useState } from "react";
import { useLang } from "../context/LanguageContext";
import { localizeAnalysis } from "../lib/i18n";
import { soilApi } from "../lib/api";

const ICONS = { nitrogen: "🌿", phosphorus: "🌸", potassium: "🍌", organic_matter: "🍂", ph: "🧪" };
const TONES = { nitrogen: "green", phosphorus: "pink", potassium: "amber", organic_matter: "brown", ph: "purple" };

// Colour of the level badge: good / watch / bad
function levelClass(r) {
  if (r.key === "ph") {
    if (r.level === "neutral") return "lvl-good";
    return r.level.startsWith("strongly") ? "lvl-bad" : "lvl-watch";
  }
  if (r.level === "low") return "lvl-bad";
  return "lvl-good"; // medium and high are both acceptable; the advice text explains "high"
}

function scoreClass(score) {
  if (score >= 70) return "score-good";
  if (score >= 55) return "score-fair";
  return "score-poor";
}

// The analysis itself, from data already in hand (a saved test or an unsaved analysis).
export function AnalysisView({ data: raw }) {
  const { t } = useLang();
  const data = localizeAnalysis(raw, t);
  return (
    <section className="card analysis" aria-live="polite">
      <div className="analysis-top">
        <div className={`score ${scoreClass(data.health_score)}`}>
          <span className="score-num">{data.health_score}</span>
          <span className="score-of">/100</span>
        </div>
        <div>
          <div className="analysis-title">{t("analysis.health", { label: data.health_label })}</div>
          <div className="muted" style={{ fontSize: 14 }}>
            {data.field_name || t("analysis.soilTest")}
          </div>
        </div>
      </div>

      <div className="rating-list">
        {data.ratings.map((r) => (
          <div key={r.key} className={`rating tone-${TONES[r.key]}`}>
            <span className="nutrient-icon" aria-hidden="true">
              {ICONS[r.key]}
            </span>
            <div className="rating-body">
              <div className="rating-name">
                {r.label}: <strong>{r.value}</strong> {r.unit}
              </div>
            </div>
            <span className={`badge ${levelClass(r)}`}>{r.level_label}</span>
          </div>
        ))}
      </div>

      <h3 className="actions-title">{t("analysis.whatToDo")}</h3>
      <ul className="actions">
        {data.actions.map((a, i) => (
          <li key={i}>{a}</li>
        ))}
      </ul>

      <p className="muted" style={{ fontSize: 12, margin: "12px 0 0" }}>
        {t("analysis.disclaimer")}
      </p>
    </section>
  );
}

// Loads and shows the rule-based analysis for one saved soil test.
export default function AnalysisCard({ testId }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError("");
    soilApi
      .getAnalysis(testId)
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [testId]);

  if (error) {
    return (
      <div role="alert" className="alert alert-error">
        {error}
      </div>
    );
  }
  if (!data) return <div className="skeleton" style={{ height: 220 }} />;
  return <AnalysisView data={data} />;
}
