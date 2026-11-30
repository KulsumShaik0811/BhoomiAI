"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import AppHeader from "../../components/AppHeader";
import HistoryCard from "../../components/HistoryCard";
import ProtectedRoute from "../../components/ProtectedRoute";
import { useLang } from "../../context/LanguageContext";
import { soilApi } from "../../lib/api";

function HistoryContent() {
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    Promise.all([soilApi.listTests(200), soilApi.listImages(200)])
      .then(([tests, images]) => {
        if (!cancelled) setData({ tests, images });
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // One card per saved test (with its photo, if it has one),
  // plus a photo-only card for any photo saved without lab values.
  const cards = useMemo(() => {
    if (!data) return [];
    const photoByTest = new Map();
    for (const img of data.images) {
      if (img.soil_test_id != null && !photoByTest.has(img.soil_test_id)) photoByTest.set(img.soil_test_id, img);
    }
    const items = data.tests.map((t) => ({
      key: `t${t.id}`,
      test: t,
      image: photoByTest.get(t.id) || null,
      at: t.created_at,
    }));
    for (const img of data.images) {
      if (img.soil_test_id == null) items.push({ key: `i${img.id}`, test: null, image: img, at: img.created_at });
    }
    return items.sort((a, b) => (a.at < b.at ? 1 : -1));
  }, [data]);

  return (
    <>
      <AppHeader />
      <main className="container">
        <div className="step" style={{ marginTop: 8 }}>
          <h2>🕘 {t("history.title")}</h2>
        </div>

        {error && (
          <div role="alert" className="alert alert-error">
            {t("history.loadError", { err: error })}
          </div>
        )}

        {!data && !error && (
          <div className="hlist">
            <div className="skeleton" style={{ height: 260 }} />
            <div className="skeleton" style={{ height: 260 }} />
          </div>
        )}

        {data && cards.length === 0 && (
          <div className="empty">
            🌱 {t("history.empty")}{" "}
            <Link href="/analyze">
              {t("history.start")}
            </Link>
          </div>
        )}

        <div className="hlist">
          {cards.map((c) => (
            <HistoryCard key={c.key} test={c.test} image={c.image} />
          ))}
        </div>
      </main>
    </>
  );
}

export default function HistoryPage() {
  return (
    <ProtectedRoute>
      <HistoryContent />
    </ProtectedRoute>
  );
}
