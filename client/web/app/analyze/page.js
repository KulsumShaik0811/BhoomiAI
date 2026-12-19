"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AnalysisView } from "../../components/AnalysisCard";
import AnalyzingOverlay from "../../components/AnalyzingOverlay";
import AppHeader from "../../components/AppHeader";
import FertilizerPlanCard from "../../components/FertilizerPlanCard";
import InstallButton from "../../components/InstallButton";
import LabValuesForm, { EMPTY_LAB_VALUES, readLabValues } from "../../components/LabValuesForm";
import PhotoCapture from "../../components/PhotoCapture";
import WeatherCard from "../../components/WeatherCard";
import { RecommendationView } from "../../components/RecommendationCard";
import ProtectedRoute from "../../components/ProtectedRoute";
import { useAuth } from "../../context/AuthContext";
import { useLang } from "../../context/LanguageContext";
import { downloadBlob, soilApi } from "../../lib/api";
import { buildSpokenReport, hasVoice, speakLines, speechSupported, stopSpeaking } from "../../lib/speech";

function AnalyzeContent() {
  const { user } = useAuth();
  const { t, crop: cropLabel, soil: soilLabel, info } = useLang();
  const [file, setFile] = useState(null);
  const [values, setValues] = useState(EMPTY_LAB_VALUES);
  const [fieldName, setFieldName] = useState("");
  const [weather, setWeather] = useState(null); // optional { temperature, humidity, rainfall } for the crop model
  const [photoKey, setPhotoKey] = useState(0); // changing this clears the photo picker

  // result = { analysis, prediction, snapshot: { file, lab, fieldName } }: what was analysed, frozen at that moment
  const [result, setResult] = useState(null);
  const [crop, setCrop] = useState("");
  const [recoLoading, setRecoLoading] = useState(false);
  const [saveState, setSaveState] = useState("idle"); // idle | partial (values saved, photo not) | done
  const [savedTestId, setSavedTestId] = useState(null);

  const [analyzing, setAnalyzing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const requestId = useRef(0);

  const firstName = (user?.name || "").trim().split(" ")[0];

  useEffect(() => () => stopSpeaking(), []); // stop reading aloud when leaving the page

  // Any change to the inputs makes the old result stale, so it is cleared: what you save is always what you see.
  function clearResult() {
    requestId.current += 1;
    stopSpeaking();
    setSpeaking(false);
    setResult(null);
    setCrop("");
    setSaveState("idle");
    setSavedTestId(null);
    setNotice("");
  }

  function cancelAnalyze() {
    requestId.current += 1; // the answer is ignored when it arrives
    setAnalyzing(false);
  }

  async function onAnalyze() {
    setError("");
    setNotice("");
    if (!file) return setError(t("analyze.addPhoto"));
    const lab = readLabValues(values, t);
    if (lab.status === "empty") return setError(t("analyze.enterAll"));
    if (lab.status === "invalid") return setError(lab.message);

    const name = fieldName.trim();
    clearResult();
    setAnalyzing(true);
    const id = requestId.current;
    try {
      const out = await soilApi.analyze(file, lab.body, { fieldName: name, explain: false, weather });
      if (id !== requestId.current) return;
      setResult({ analysis: out.analysis, prediction: out.prediction, snapshot: { file, lab: lab.body, fieldName: name, weather } });
      setTimeout(() => document.getElementById("analysis")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    } catch (err) {
      if (id === requestId.current) setError(err.message);
    } finally {
      if (id === requestId.current) setAnalyzing(false);
    }
  }

  // A different crop only changes the fertilizer part, so only the prediction is replaced.
  async function onCropChange(next) {
    if (!result) return;
    setCrop(next);
    setRecoLoading(true);
    const id = ++requestId.current;
    try {
      const { snapshot } = result;
      const out = await soilApi.analyze(snapshot.file, snapshot.lab, {
        fieldName: snapshot.fieldName,
        crop: next,
        explain: false,
        weather: snapshot.weather,
      });
      if (id !== requestId.current) return;
      setResult((r) => (r ? { ...r, prediction: out.prediction } : r));
    } catch (err) {
      if (id === requestId.current) setError(err.message);
    } finally {
      if (id === requestId.current) setRecoLoading(false);
    }
  }

  async function onSave() {
    if (!result || saving || saveState === "done") return;
    setError("");
    setNotice("");
    setSaving(true);
    const { snapshot } = result;
    let testId = savedTestId;
    try {
      if (testId == null) {
        const test = await soilApi.createTest({ ...snapshot.lab, field_name: snapshot.fieldName || null });
        testId = test.id;
        setSavedTestId(testId); // never create the same test twice, even if the photo upload fails
      }
      try {
        await soilApi.uploadImage(snapshot.file, { fieldName: snapshot.fieldName, soilTestId: testId });
      } catch (err) {
        setSaveState("partial");
        throw new Error(t("analyze.photoFail", { err: err.message }));
      }
      setSaveState("done");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function onDownload() {
    if (!result || downloading) return;
    setError("");
    setDownloading(true);
    try {
      const { snapshot } = result;
      const blob = await soilApi.reportPdf(snapshot.file, snapshot.lab, { fieldName: snapshot.fieldName, crop, weather: snapshot.weather });
      downloadBlob(blob, "bhoomiai-soil-report.pdf");
    } catch (err) {
      setError(t("analyze.reportFail", { err: err.message }));
    } finally {
      setDownloading(false);
    }
  }

  function onListen() {
    if (!result) return;
    if (speaking) {
      stopSpeaking();
      setSpeaking(false);
      return;
    }
    if (!hasVoice(info.speech)) {
      setNotice(t("analyze.noVoice"));
      return;
    }
    setNotice("");
    const lines = buildSpokenReport(result.analysis, result.prediction, crop, { t, crop: cropLabel, soil: soilLabel });
    if (speakLines(lines, { langTag: info.speech, onEnd: () => setSpeaking(false) })) setSpeaking(true);
    else setNotice(t("analyze.noSpeech"));
  }

  return (
    <>
      <AppHeader />
      <AnalyzingOverlay open={analyzing} onCancel={cancelAnalyze} />
      <main className="container">
        <div className="hero">
          <h1>{t("analyze.hello", { name: firstName })} 👋</h1>
          <p>{t("analyze.intro")}</p>
          <InstallButton />
        </div>

        <section className="card">
          <div className="step">
            <span className="step-num">1</span>
            <h2>{t("analyze.photoTitle")}</h2>
          </div>
          <p className="hint">{t("analyze.photoHint")}</p>
          <PhotoCapture
            key={photoKey}
            onChange={(f) => {
              setFile(f);
              clearResult();
            }}
          />
        </section>

        <section className="card">
          <div className="step">
            <span className="step-num">2</span>
            <h2>{t("analyze.labTitle")}</h2>
          </div>
          <p className="hint">{t("analyze.labHint")}</p>
          <LabValuesForm
            values={values}
            onChange={(v) => {
              setValues(v);
              clearResult();
            }}
            fieldName={fieldName}
            onFieldNameChange={(n) => {
              setFieldName(n);
              clearResult();
            }}
          />
        </section>

        <WeatherCard
          weather={weather}
          onChange={(w) => {
            setWeather(w);
            clearResult();
          }}
        />

        <div className="savebar">
          {error && (
            <div role="alert" className="alert alert-error" style={{ marginTop: 0 }}>
              {error}
            </div>
          )}
          <button type="button" className="btn btn-primary btn-lg btn-block" onClick={onAnalyze} disabled={analyzing}>
            {analyzing ? (
              <>
                <span className="spinner" /> {t("analyze.analyzing")}
              </>
            ) : (
              `🔍 ${t("analyze.analyze")}`
            )}
          </button>
        </div>

        {result && (
          <div id="analysis" style={{ marginTop: 16 }}>
            <AnalysisView data={result.analysis} />
            <RecommendationView
              data={result.prediction}
              crop={crop}
              onCropChange={onCropChange}
              loading={recoLoading}
            />
            <FertilizerPlanCard lab={result.snapshot.lab} crop={crop} />

            <section className="card result-actions" style={{ marginTop: 16 }}>
              {notice && (
                <div role="status" className="alert alert-error" style={{ marginTop: 0 }}>
                  {notice}
                </div>
              )}
              {saveState === "done" && (
                <div role="status" className="alert alert-success" style={{ marginTop: 0 }}>
                  ✅ {t("analyze.savedMsg")}{" "}
                  <Link href="/history">
                    <strong>{t("analyze.openHistory")}</strong>
                  </Link>
                </div>
              )}
              <div className="action-row">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={onSave}
                  disabled={saving || saveState === "done"}
                >
                  {saving ? (
                    <>
                      <span className="spinner" /> {t("analyze.saving")}
                    </>
                  ) : saveState === "done" ? (
                    `✅ ${t("analyze.saved")}`
                  ) : saveState === "partial" ? (
                    `💾 ${t("analyze.retryPhoto")}`
                  ) : (
                    `💾 ${t("analyze.save")}`
                  )}
                </button>
                <button type="button" className="btn" onClick={onDownload} disabled={downloading}>
                  {downloading ? (
                    <>
                      <span className="spinner spinner-dark" /> {t("analyze.preparing")}
                    </>
                  ) : (
                    `⬇️ ${t("analyze.download")}`
                  )}
                </button>
                {speechSupported() && (
                  <button type="button" className="btn" onClick={onListen}>
                    {speaking ? `⏹ ${t("analyze.stop")}` : `🔊 ${t("analyze.listen")}`}
                  </button>
                )}
              </div>
              <p className="muted" style={{ fontSize: 12, margin: "10px 0 0" }}>
                {t("analyze.note")}
              </p>
            </section>
          </div>
        )}
      </main>
    </>
  );
}

export default function AnalyzePage() {
  return (
    <ProtectedRoute>
      <AnalyzeContent />
    </ProtectedRoute>
  );
}
