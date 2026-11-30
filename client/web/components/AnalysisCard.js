"use client";

import { useEffect, useState } from "react";
import { useLang } from "../context/LanguageContext";
import { localizeAnalysis } from "../lib/i18n";
import { nutrientGauge, phGauge } from "../lib/ranges";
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

// Score as a ring that fills once when the result appears.
function ScoreRing({ score }) {
  const r = 42;
  const circumference = 2 * Math.PI * r;
  return (
    <div className={`ring ${scoreClass(score)}`} role="img" aria-label={`${score} / 100`}>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle className="ring-track" cx="50" cy="50" r={r} />
        <circle
          className="ring-fill"
          cx="50"
          cy="50"
          r={r}
          strokeDasharray={circumference}
          style={{ "--c": circumference, "--to": circumference * (1 - score / 100) }}
        />
      </svg>
      <div className="ring-text">
        <span className="score-num">{score}</span>
        <span className="score-of">/100</span>
      </div>
    </div>
  );
}

// Where the value sits between the low, medium and high cut-offs (or the pH bands).
function Gauge({ rating }) {
  const g = rating.key === "ph" ? phGauge(rating.value) : nutrientGauge(rating.key, rating.value);
  const classes = rating.key === "ph" ? ["bad", "watch", "good", "watch", "bad"] : ["bad", "good", "high"];
  return (
    <div className="gauge" aria-hidden="true">
      {g.zones.map((w, i) => (
        <span key={i} className={`zone zone-${classes[i]}`} style={{ width: `${w}%` }} />
      ))}
      <span className="gauge-pin" style={{ left: `${g.at}%` }} />
    </div>
  );
}

// The analysis itself, from data already in hand (a saved test or an unsaved analysis).
export function AnalysisView({ data: raw }) {
  const { t } = useLang();
  const data = localizeAnalysis(raw, t);
  return (
    <section className="card analysis" aria-live="polite">
      <div className="analysis-top">
        <ScoreRing score={data.health_score} />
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
              <Gauge rating={r} />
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
