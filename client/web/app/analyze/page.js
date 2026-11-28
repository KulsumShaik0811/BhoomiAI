"use client";

import { useState } from "react";
import AppHeader from "../../components/AppHeader";
import HistoryList from "../../components/HistoryList";
import LabValuesForm, { EMPTY_LAB_VALUES, readLabValues } from "../../components/LabValuesForm";
import PhotoCapture from "../../components/PhotoCapture";
import ProtectedRoute from "../../components/ProtectedRoute";
import { useAuth } from "../../context/AuthContext";
import { soilApi } from "../../lib/api";

function AnalyzeContent() {
  const { user } = useAuth();
  const [file, setFile] = useState(null);
  const [values, setValues] = useState(EMPTY_LAB_VALUES);
  const [fieldName, setFieldName] = useState("");
  const [photoKey, setPhotoKey] = useState(0); // changing this clears the photo picker
  const [historyKey, setHistoryKey] = useState(0);
  const [savedTestId, setSavedTestId] = useState(null); // set if lab values saved but the photo failed
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const firstName = (user?.name || "").trim().split(" ")[0];

  async function onSave() {
    setError("");
    setMessage("");

    const lab = readLabValues(values);
    if (lab.status === "invalid") return setError(lab.message);
    if (lab.status === "empty" && !file) {
      return setError("Add a soil photo, lab values, or both.");
    }

    setBusy(true);
    let testId = savedTestId;
    try {
      if (lab.status === "ready") {
        const test = await soilApi.createTest({ ...lab.body, field_name: fieldName.trim() || null });
        testId = test.id;
      }
      if (file) {
        try {
          await soilApi.uploadImage(file, { fieldName: fieldName.trim(), soilTestId: testId });
        } catch (err) {
          if (lab.status === "ready") {
            // The lab values are already saved: don't save them twice on retry.
            setSavedTestId(testId);
            setValues(EMPTY_LAB_VALUES);
            setHistoryKey((k) => k + 1);
            throw new Error(`Lab values were saved, but the photo failed: ${err.message}. Tap Save to retry the photo.`);
          }
          throw err;
        }
      }
      setMessage("Saved. Your record is now in Recent below.");
      setFile(null);
      setValues(EMPTY_LAB_VALUES);
      setFieldName("");
      setSavedTestId(null);
      setPhotoKey((k) => k + 1);
      setHistoryKey((k) => k + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <AppHeader />
      <main className="container">
        <div className="hero">
          <h1>Hello, {firstName} 👋</h1>
          <p>Add a soil photo and your lab readings to start a soil check.</p>
        </div>

        <section className="card">
          <div className="step">
            <span className="step-num">1</span>
            <h2>Soil photo</h2>
          </div>
          <p className="hint">Take a clear, well-lit photo of the soil, close up and without shadows.</p>
          <PhotoCapture
            key={photoKey}
            onChange={(f) => {
              setFile(f);
              setMessage("");
            }}
          />
        </section>

        <section className="card">
          <div className="step">
            <span className="step-num">2</span>
            <h2>Lab values</h2>
          </div>
          <p className="hint">Enter all six readings from your soil test report, or skip this step.</p>
          <LabValuesForm
            values={values}
            onChange={(v) => {
              setValues(v);
              setMessage("");
            }}
            fieldName={fieldName}
            onFieldNameChange={setFieldName}
          />
        </section>

        <div className="savebar">
          {error && (
            <div role="alert" className="alert alert-error" style={{ marginTop: 0 }}>
              {error}
            </div>
          )}
          {message && (
            <div role="status" className="alert alert-success" style={{ marginTop: 0 }}>
              ✅ {message}
            </div>
          )}
          <button type="button" className="btn btn-primary btn-lg btn-block" onClick={onSave} disabled={busy}>
            {busy ? (
              <>
                <span className="spinner" /> Saving…
              </>
            ) : (
              "💾 Save"
            )}
          </button>
          <p className="muted" style={{ fontSize: 13, textAlign: "center", margin: "8px 0 0" }}>
            Soil analysis and crop advice will appear here once the ML engine is connected.
          </p>
        </div>

        <section>
          <div className="step" style={{ marginTop: 24 }}>
            <h2>🕘 Recent</h2>
          </div>
          <HistoryList refreshKey={historyKey} />
        </section>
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
