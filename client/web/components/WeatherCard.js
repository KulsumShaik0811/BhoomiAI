"use client";

import { useState } from "react";
import { useLang } from "../context/LanguageContext";
import { soilApi } from "../lib/api";

// Optional local weather for the crop model. The browser asks for the location once, the server looks up
// recent weather and returns three numbers; the coordinates are not stored anywhere.
export default function WeatherCard({ weather, onChange }) {
  const { t } = useLang();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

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
        setError(err.code === 1 ? t("weather.denied") : t("weather.fail", { err: err.message }));
      },
      { timeout: 10000, maximumAge: 600000 }
    );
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
      ) : (
        <button type="button" className="btn btn-sm" onClick={useLocation} disabled={loading}>
          {loading ? <><span className="spinner" /> {t("weather.loading")}</> : `📍 ${t("weather.use")}`}
        </button>
      )}
      {error && <p role="alert" className="alert alert-error" style={{ marginTop: 10 }}>{error}</p>}
    </section>
  );
}
