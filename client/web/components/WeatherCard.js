"use client";

import { useState } from "react";
import { useLang } from "../context/LanguageContext";
import { soilApi } from "../lib/api";

const LIMITS = { temperature: [-10, 60], humidity: [0, 100], rainfall: [0, 6000] };

// Optional local weather for the crop model. Two ways to fill it:
// 1. "Use my location": the browser asks for the location once, the server looks up recent weather and returns
//    three numbers. The coordinates are not stored anywhere.
// 2. "Enter values myself": for devices without location, or when the farmer knows the local weather.
export default function WeatherCard({ weather, onChange }) {
  const { t } = useLang();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [manual, setManual] = useState(false);
  const [form, setForm] = useState({ temperature: "", humidity: "", rainfall: "" });

  function useLocation() {
    setError("");
    if (!("geolocation" in navigator)) return setError(t("weather.unsupported"));
    setLoading(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const w = await soilApi.weather(pos.coords.latitude.toFixed(3), pos.coords.longitude.toFixed(3));
          onChange(w);
        } catch (err) {
          setError(t("weather.fail", { err: err.message }));
        } finally {
          setLoading(false);
        }
      },
      (err) => {
        setLoading(false);
        // 1 = permission denied, 2 = position unavailable (location services off), 3 = timed out
        setError(t(err.code === 1 ? "weather.denied" : err.code === 3 ? "weather.timeout" : "weather.unavailable"));
      },
      { timeout: 10000, maximumAge: 600000 }
    );
  }

  function applyManual() {
    setError("");
    const out = {};
    for (const [k, [lo, hi]] of Object.entries(LIMITS)) {
      const v = Number(form[k]);
      if (form[k] === "" || Number.isNaN(v) || v < lo || v > hi) return setError(t("weather.invalid"));
      out[k] = v;
    }
    onChange(out);
    setManual(false);
  }

  return (
    <section className="card weather-card">
      <div className="step">
        <span className="step-num" aria-hidden="true">🌦</span>
        <h2>{t("weather.title")}</h2>
      </div>
      <p className="hint">{t("weather.hint")}</p>

      {weather ? (
        <>
          <div className="weather-chips">
            <span className="chip">🌡 {t("weather.temperature")}: <strong>{weather.temperature} °C</strong></span>
            <span className="chip">💧 {t("weather.humidity")}: <strong>{weather.humidity}%</strong></span>
            <span className="chip">🌧 {t("weather.rain")}: <strong>{weather.rainfall} mm</strong></span>
          </div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange(null)}>
            {t("weather.remove")}
          </button>
        </>
      ) : manual ? (
        <>
          <div className="weather-manual">
            {[["temperature", "°C", "weather.temperature"], ["humidity", "%", "weather.humidity"], ["rainfall", "mm", "weather.rain"]].map(([k, unit, label]) => (
              <label className="field" key={k}>
                <span className="field-label">{t(label)} ({unit})</span>
                <input className="input" type="number" inputMode="decimal" step="any" value={form[k]}
                  onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))} />
              </label>
            ))}
          </div>
          <div className="action-row" style={{ marginTop: 8 }}>
            <button type="button" className="btn btn-primary btn-sm" onClick={applyManual}>{t("weather.apply")}</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setManual(false); setError(""); }}>{t("weather.cancel")}</button>
          </div>
        </>
      ) : (
        <div className="action-row">
          <button type="button" className="btn btn-sm" onClick={useLocation} disabled={loading}>
            {loading ? <><span className="spinner" /> {t("weather.loading")}</> : `📍 ${t("weather.use")}`}
          </button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setManual(true); setError(""); }}>
            ✍️ {t("weather.manual")}
          </button>
        </div>
      )}
      {error && <p role="alert" className="alert alert-error" style={{ marginTop: 10 }}>{error}</p>}
    </section>
  );
}
