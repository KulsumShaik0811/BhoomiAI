"use client";

import { useState } from "react";
import { useLang } from "../context/LanguageContext";
import { downloadBlob, soilApi } from "../lib/api";
import { formatDateTime } from "../lib/format";
import AnalysisCard from "./AnalysisCard";
import AuthImage from "./AuthImage";
import RecommendationCard from "./RecommendationCard";

// One saved record: the soil photo on top, the lab values below,
// and a button that opens the full analysis and recommendations inside the card.
export default function HistoryCard({ test, image }) {
  const { t, info } = useLang();
  const [open, setOpen] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [dlError, setDlError] = useState("");

  async function downloadReport() {
    setDlError("");
    setDownloading(true);
    try {
      downloadBlob(await soilApi.savedReportPdf(test.id), `bhoomiai-soil-report-${test.id}.pdf`);
    } catch (err) {
      setDlError(err.message);
    } finally {
      setDownloading(false);
    }
  }
  const title = test?.field_name || image?.field_name || (test ? t("analysis.soilTest") : t("history.soilPhoto"));
  const when = test?.created_at || image?.created_at;

  return (
    <article className="hcard">
      <div className="hcard-photo">
        {image ? (
          <AuthImage id={image.id} alt={title} />
        ) : (
          <div className="hcard-nophoto">📷 {t("history.noPhoto")}</div>
        )}
      </div>

      <div className="hcard-body">
        <div className="test-head">
          <strong>{title}</strong>
          <span className="muted">{formatDateTime(when, info.locale)}</span>
        </div>

        {test ? (
          <div className="chips">
            <span className="chip tone-green">🌿 N {test.nitrogen}</span>
            <span className="chip tone-pink">🌸 P {test.phosphorus}</span>
            <span className="chip tone-amber">🍌 K {test.potassium}</span>
            <span className="chip tone-purple">🧪 pH {test.ph}</span>
            <span className="chip tone-brown">🍂 OM {test.organic_matter}%</span>
            <span className="chip tone-blue">💧 {test.moisture}%</span>
          </div>
        ) : (
          <p className="muted" style={{ fontSize: 13, margin: "8px 0 0" }}>
            {t("history.noLab")}
          </p>
        )}

        {test && (
          <div className="action-row" style={{ marginTop: 12 }}>
            <button type="button" className="btn btn-sm" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
              {open ? t("history.hide") : `📊 ${t("history.view")}`}
            </button>
            <button type="button" className="btn btn-sm" onClick={downloadReport} disabled={downloading}>
              {downloading ? t("analyze.preparing") : `⬇️ ${t("history.report")}`}
            </button>
          </div>
        )}
        {dlError && (
          <p role="alert" className="muted" style={{ fontSize: 13, color: "var(--danger)", margin: "8px 0 0" }}>
            {t("history.reportFail", { err: dlError })}
          </p>
        )}
      </div>

      {open && test && (
        <div className="hcard-detail">
          <AnalysisCard testId={test.id} />
          <RecommendationCard testId={test.id} refreshKey={0} />
        </div>
      )}
    </article>
  );
}
