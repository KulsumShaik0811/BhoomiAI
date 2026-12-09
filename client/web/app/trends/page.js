"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import AppHeader from "../../components/AppHeader";
import ProtectedRoute from "../../components/ProtectedRoute";
import TrendChart from "../../components/TrendChart";
import { useLang } from "../../context/LanguageContext";
import { soilApi } from "../../lib/api";
import { formatDate } from "../../lib/format";
import { METRICS, groupByField, trendOf } from "../../lib/trends";

function TrendsContent() {
  const { t, info } = useLang();
  const [tests, setTests] = useState(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");

  useEffect(() => {
    let cancelled = false;
    soilApi
      .listTests(200)
      .then((rows) => !cancelled && setTests(rows))
      .catch((err) => !cancelled && setError(err.message));
    return () => {
      cancelled = true;
    };
  }, []);

  const groups = useMemo(() => (tests ? groupByField(tests) : []), [tests]);
  const group = groups.find((g) => g.key === selected) || groups[0];
  const nameOf = (g) => g.label || t("trends.unnamed");

  return (
    <>
      <AppHeader />
      <main className="container">
        <div className="step" style={{ marginTop: 8 }}>
          <h2>📈 {t("trends.title")}</h2>
        </div>
        <p className="muted">{t("trends.intro")}</p>

        {error && (
          <div role="alert" className="alert alert-error">
            {t("trends.loadError", { err: error })}
          </div>
        )}
        {!tests && !error && <div className="skeleton" style={{ height: 220 }} />}

        {tests && groups.length === 0 && (
          <div className="empty">
            🌱 {t("history.empty")} <Link href="/analyze">{t("history.start")}</Link>
          </div>
        )}

        {group && (
          <>
            <label className="trend-field">
              <span>{t("trends.field")}</span>
              <select value={group.key} onChange={(e) => setSelected(e.target.value)}>
                {groups.map((g) => (
                  <option key={g.key} value={g.key}>
                    {nameOf(g)} ({g.tests.length})
                  </option>
                ))}
              </select>
            </label>

            {group.tests.length < 2 ? (
              <div className="empty">{t("trends.empty")}</div>
            ) : (
              <>
                <p className="muted trend-span">
                  {t("trends.tests", {
                    n: group.tests.length,
                    from: formatDate(group.tests[0].created_at, info.locale),
                    to: formatDate(group.tests[group.tests.length - 1].created_at, info.locale),
                  })}
                </p>
                <div className="trend-list">
                  {METRICS.map((m) => {
                    const points = group.tests.map((x) => ({ value: Number(x[m.key]) }));
                    const result = trendOf(m.key, points.map((p) => p.value));
                    const label = t(`lab.${m.key}`);
                    const fmt = (v) => (m.key === "ph" ? v.toFixed(1) : Math.round(v * 10) / 10);
                    return (
                      <section key={m.key} className="trend-card">
                        <div className="trend-head">
                          <h3>{label}</h3>
                          <span className={`trend-chip trend-${result.status}`}>{t(`trends.${result.status}`)}</span>
                        </div>
                        <p className="trend-change">
                          {fmt(result.from)} → {fmt(result.to)} {m.unit}
                        </p>
                        <TrendChart
                          metric={m}
                          points={points}
                          label={label}
                          firstLabel={formatDate(group.tests[0].created_at, info.locale)}
                          lastLabel={formatDate(group.tests[group.tests.length - 1].created_at, info.locale)}
                        />
                      </section>
                    );
                  })}
                </div>
                <p className="muted trend-note">
                  {t("trends.bands")} {t("trends.note")}
                </p>
              </>
            )}
          </>
        )}
      </main>
    </>
  );
}

export default function TrendsPage() {
  return (
    <ProtectedRoute>
      <TrendsContent />
    </ProtectedRoute>
  );
}
