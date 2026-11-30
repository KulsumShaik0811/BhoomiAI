"use client";

import { useEffect, useState } from "react";
import { useLang } from "../context/LanguageContext";
import { soilApi } from "../lib/api";
import { CROP_OPTIONS, localizeWarning } from "../lib/i18n";

const pct = (p) => `${Math.round(p * 100)}%`;

// Crop and fertilizer recommendations, shown from data already in hand.
// `loading` dims the card while a new crop choice is being fetched.
export function RecommendationView({ data, crop, onCropChange, loading = false }) {
  const { t, crop: cropLabel, soil: soilLabel } = useLang();
  const notTrained = !data.available || (!data.crops?.available && !data.fertilizer?.available);

  return (
    <section className="card" style={{ marginTop: 16, opacity: loading ? 0.6 : 1 }} aria-live="polite" aria-busy={loading}>
      <div className="step">
        <span className="step-num">🤖</span>
        <h2>{t("reco.title")}</h2>
      </div>

      {notTrained ? (
        <p className="hint" style={{ margin: 0 }}>
          {data.reason || data.crops?.reason || t("reco.notTrained")} {t("reco.stillWorks")}
        </p>
      ) : (
        <>
          <p className="hint">{t("reco.hint")}</p>

          {data.soil?.top ? (
            <div className="alert alert-success" style={{ marginTop: 0 }}>
              📷 {t("reco.soilFromPhoto", { soil: soilLabel(data.soil.top[0].soil), pct: pct(data.soil.top[0].probability) })}
              {!data.soil.recognised && t("reco.notMatched")}
            </div>
          ) : (
            <p className="muted" style={{ fontSize: 14, marginTop: 0 }}>
              {t("reco.noPhoto")}
            </p>
          )}

          {data.crops?.available && (
            <>
              <div className="history-title" style={{ marginTop: 8 }}>🌾 {t("reco.bestCrops")}</div>
              <div className="reco-list">
                {data.crops.top.map((c) => (
                  <div key={c.crop} className="reco">
                    <span className="reco-name">{cropLabel(c.crop)}</span>
                    <span className="reco-bar">
                      <span style={{ width: pct(c.probability) }} />
                    </span>
                    <span className="reco-pct">{pct(c.probability)}</span>
                  </div>
                ))}
              </div>
            </>
          )}

          <div className="history-title">🧴 {t("reco.fertilizer")}</div>
          <label className="field">
            <span className="field-label">{t("reco.whichCrop")}</span>
            <select className="input" value={crop} onChange={(e) => onCropChange(e.target.value)}>
              <option value="">{t("reco.selectCrop")}</option>
              {CROP_OPTIONS.map((c) => (
                <option key={c} value={c}>
                  {cropLabel(c)}
                </option>
              ))}
            </select>
          </label>

          {data.fertilizer?.available ? (
            <div className="reco-list">
              {data.fertilizer.top.map((f) => (
                <div key={f.fertilizer} className="reco">
                  <span className="reco-name">{f.fertilizer}</span>
                  <span className="reco-bar">
                    <span style={{ width: pct(f.probability) }} />
                  </span>
                  <span className="reco-pct">{pct(f.probability)}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted" style={{ fontSize: 14, margin: 0 }}>
              {data.fertilizer?.reason}
            </p>
          )}

          {(data.consistency || []).map((w, i) => (
            <div key={i} role="note" className="alert alert-warn">
              ⚠️ {localizeWarning(w, t)}
            </div>
          ))}

          {data.dose?.available && (
            <div className="alert alert-success">
              <strong>Indicative dose for paddy</strong> (units as in the training dataset):{" "}
              {Object.entries(data.dose.doses)
                .map(([k, v]) => `${k.replace("target_", "").toUpperCase()} ${v}`)
                .join(" · ")}
            </div>
          )}

          {[...(data.crops?.notes || []), ...(data.fertilizer?.notes || [])].map((n, i) => (
            <p key={i} className="muted" style={{ fontSize: 13, margin: "8px 0 0" }}>
              ℹ️ {n}
            </p>
          ))}
        </>
      )}

      <p className="muted" style={{ fontSize: 12, margin: "14px 0 0" }}>
        {t("reco.disclaimer")}
      </p>
    </section>
  );
}

// Loads the recommendations for one saved soil test.
// Change refreshKey after saving so a freshly uploaded photo is picked up.
export default function RecommendationCard({ testId, refreshKey }) {
  const { t } = useLang();
  const [crop, setCrop] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setError("");
    setLoading(true);
    soilApi
      .predict(testId, crop)
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [testId, crop, refreshKey]);

  if (error) {
    return (
      <div role="alert" className="alert alert-error">
        {t("reco.loadError", { err: error })}
      </div>
    );
  }
  if (!data) return <div className="skeleton" style={{ height: 160, marginTop: 16 }} />;
  return <RecommendationView data={data} crop={crop} onCropChange={setCrop} loading={loading} />;
}
