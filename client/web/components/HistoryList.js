"use client";

import { useEffect, useState } from "react";
import { soilApi } from "../lib/api";
import { formatDateTime } from "../lib/format";
import AuthImage from "./AuthImage";

// Recent lab tests and photos. Change refreshKey to reload after saving.
export default function HistoryList({ refreshKey, onSelectTest }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    Promise.all([soilApi.listTests(10), soilApi.listImages(10)])
      .then(([tests, images]) => {
        if (cancelled) return;
        setData({ tests, images });
        setError("");
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  if (error) {
    return (
      <div role="alert" className="alert alert-error">
        Could not load history: {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="thumb-grid">
        <div className="skeleton" style={{ height: 170 }} />
        <div className="skeleton" style={{ height: 170 }} />
      </div>
    );
  }

  if (data.tests.length === 0 && data.images.length === 0) {
    return <div className="empty">🌱 Nothing saved yet. Your photos and lab values will show up here.</div>;
  }

  return (
    <div>
      {data.images.length > 0 && (
        <>
          <div className="history-title">📷 Photos</div>
          <div className="thumb-grid">
            {data.images.map((img) => (
              <div key={img.id} className="thumb-card">
                <AuthImage id={img.id} alt={img.field_name || "Soil photo"} />
                <div className="thumb-meta">
                  <strong>{img.field_name || "Soil photo"}</strong>
                  <span className="muted">{formatDateTime(img.created_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {data.tests.length > 0 && (
        <>
          <div className="history-title">🧪 Lab values</div>
          <div className="test-list">
            {data.tests.map((t) => (
              <div key={t.id} className="test-card">
                <div className="test-head">
                  <strong>{t.field_name || "Soil test"}</strong>
                  <span className="muted">{formatDateTime(t.created_at)}</span>
                </div>
                <div className="chips">
                  <span className="chip tone-green">🌿 N {t.nitrogen}</span>
                  <span className="chip tone-pink">🌸 P {t.phosphorus}</span>
                  <span className="chip tone-amber">🍌 K {t.potassium}</span>
                  <span className="chip tone-purple">🧪 pH {t.ph}</span>
                  <span className="chip tone-brown">🍂 OM {t.organic_matter}%</span>
                  <span className="chip tone-blue">💧 {t.moisture}%</span>
                </div>
                {onSelectTest && (
                  <button type="button" className="btn btn-sm" style={{ marginTop: 10 }} onClick={() => onSelectTest(t.id)}>
                    📊 View analysis
                  </button>
                )}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
