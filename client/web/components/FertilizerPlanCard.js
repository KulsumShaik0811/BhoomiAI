"use client";

import { useEffect, useRef, useState } from "react";
import { useLang } from "../context/LanguageContext";
import { soilApi } from "../lib/api";

const FERTILIZERS = ["urea", "dap", "mop"];
const rupees = (n) => `₹${Number(n).toLocaleString("en-IN")}`;

// How much urea, DAP and MOP to buy for the chosen crop and field area, and what it costs.
// The maths is on the server (fertilizer_plan.py); this card only asks and shows the answer.
export default function FertilizerPlanCard({ lab, crop }) {
  const { t, crop: cropLabel } = useLang();
  const [area, setArea] = useState("1");
  const [prices, setPrices] = useState({ urea: "", dap: "", mop: "" }); // empty means the server's default
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const requestId = useRef(0);

  const areaNum = Number(area);
  const areaOk = area !== "" && areaNum > 0 && areaNum <= 1000;

  useEffect(() => {
    if (!crop || !areaOk) return;
    const id = ++requestId.current;
    const timer = setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const body = { ...lab, crop, area_acres: areaNum };
        for (const f of FERTILIZERS) if (prices[f] !== "" && Number(prices[f]) >= 0) body[`${f}_price`] = Number(prices[f]);
        const out = await soilApi.fertilizerPlan(body);
        if (id === requestId.current) setPlan(out);
      } catch (err) {
        if (id === requestId.current) setError(err.message);
      } finally {
        if (id === requestId.current) setLoading(false);
      }
    }, 350); // wait for typing to pause
    return () => clearTimeout(timer);
  }, [lab, crop, areaNum, areaOk, prices]);

  if (!crop) return null;

  return (
    <section className="card plan-card" style={{ marginTop: 16, opacity: loading ? 0.7 : 1 }} aria-busy={loading}>
      <div className="step">
        <span className="step-num" aria-hidden="true">🧮</span>
        <h2>{t("plan.title", { crop: cropLabel(crop) })}</h2>
      </div>

      <label className="field">
        <span className="field-label">{t("plan.area")}</span>
        <input className="input" type="number" inputMode="decimal" min="0.1" max="1000" step="any" value={area}
          onChange={(e) => setArea(e.target.value)} />
      </label>
      {!areaOk && <p className="muted" style={{ fontSize: 13 }}>{t("plan.areaInvalid")}</p>}

      {error && <div role="alert" className="alert alert-error">{error}</div>}

      {plan && !plan.available && (
        <p className="muted" style={{ margin: "8px 0 0" }}>{t(`plan.reason.${plan.reason_key}`, undefined, plan.reason)}</p>
      )}

      {plan?.available && areaOk && (
        <>
          <p className="muted plan-target">
            {t("plan.target")}: N <strong>{plan.target_per_ha.n}</strong> · P₂O₅ <strong>{plan.target_per_ha.p2o5}</strong> · K₂O{" "}
            <strong>{plan.target_per_ha.k2o}</strong> kg/ha
          </p>
          <div className="plan-table" role="table">
            <div className="plan-row plan-head" role="row">
              <span role="columnheader">{t("plan.fertilizer")}</span>
              <span role="columnheader">{t("plan.kg")}</span>
              <span role="columnheader">{t("plan.bags")}</span>
              <span role="columnheader">{t("plan.cost")}</span>
            </div>
            {FERTILIZERS.map((f) => (
              <div className="plan-row" role="row" key={f}>
                <span role="cell"><strong>{t(`plan.${f}`)}</strong></span>
                <span role="cell">{plan.total_kg[f]}</span>
                <span role="cell">{plan.bags[f]} × {plan.bag_kg[f]} kg</span>
                <span role="cell">{rupees(plan.cost[f])}</span>
              </div>
            ))}
            <div className="plan-row plan-total" role="row">
              <span role="cell">{t("plan.total")}</span>
              <span role="cell" />
              <span role="cell" />
              <span role="cell">{rupees(plan.cost.total)}</span>
            </div>
          </div>

          <p className="plan-how">
            {t("plan.how.basal")}{" "}
            {plan.schedule.urea_split ? t("plan.how.split") : t("plan.how.allBasal")}
          </p>

          <details className="plan-prices">
            <summary>{t("plan.prices")}</summary>
            <div className="plan-price-grid">
              {FERTILIZERS.map((f) => (
                <label className="field" key={f}>
                  <span className="field-label">{t(`plan.${f}`)}</span>
                  <input className="input" type="number" inputMode="decimal" min="0" step="any"
                    placeholder={String(plan.prices_per_kg[f])} value={prices[f]}
                    onChange={(e) => setPrices((p) => ({ ...p, [f]: e.target.value }))} />
                </label>
              ))}
            </div>
            <p className="muted" style={{ fontSize: 12, margin: "6px 0 0" }}>{t("plan.pricesNote")}</p>
          </details>
        </>
      )}

      <p className="muted" style={{ fontSize: 12, margin: "14px 0 0" }}>{t("plan.disclaimer")}</p>
    </section>
  );
}
