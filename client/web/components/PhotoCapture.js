"use client";

import { useEffect, useRef, useState } from "react";
import { useLang } from "../context/LanguageContext";

const MAX_MB = 8; // keep in sync with MAX_UPLOAD_MB on the server
const ALLOWED_TYPES = ["image/jpeg", "image/png"];

// Live camera in a dialog, for computers (and any browser where the phone's own camera app is not used).
function CameraDialog({ onCapture, onClose }) {
  const { t } = useLang();
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((tr) => tr.stop());
          return;
        }
        streamRef.current = stream;
        const video = videoRef.current;
        video.srcObject = stream;
        await video.play();
        setReady(true);
      } catch (err) {
        if (cancelled) return;
        const name = err?.name;
        setError(
          name === "NotAllowedError" || name === "SecurityError"
            ? t("camera.denied")
            : name === "NotFoundError" || name === "OverconstrainedError"
              ? t("camera.none")
              : t("camera.error")
        );
      }
    })();
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      cancelled = true;
      window.removeEventListener("keydown", onKey);
      streamRef.current?.getTracks().forEach((tr) => tr.stop()); // turns the camera light off
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function snap() {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    canvas.toBlob(
      (blob) => {
        if (blob) onCapture(new File([blob], `soil-${Date.now()}.jpg`, { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.92
    );
  }

  return (
    <div className="camera-overlay" role="dialog" aria-modal="true" aria-label={t("photo.take")}>
      <div className="camera-box">
        {error ? (
          <div role="alert" className="alert alert-error" style={{ margin: 0 }}>
            {error}
          </div>
        ) : (
          <>
            <video ref={videoRef} className="camera-video" playsInline muted />
            <p className="camera-hint">{ready ? t("camera.hint") : t("camera.opening")}</p>
          </>
        )}
        <div className="action-row" style={{ marginTop: 12 }}>
          {!error && (
            <button type="button" className="btn btn-primary" onClick={snap} disabled={!ready}>
              📸 {t("camera.capture")}
            </button>
          )}
          <button type="button" className="btn" onClick={onClose}>
            {t("camera.cancel")}
          </button>
        </div>
      </div>
    </div>
  );
}

// Camera and gallery pickers. On a phone, "Take photo" opens the back camera.
// Calls onChange(file) with a JPEG/PNG File, or onChange(null) when removed.
export default function PhotoCapture({ onChange }) {
  const { t } = useLang();
  const cameraRef = useRef(null);
  const galleryRef = useRef(null);
  const previewRef = useRef(null);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [cameraOpen, setCameraOpen] = useState(false);

  useEffect(
    () => () => {
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    },
    []
  );

  function setFile(file) {
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    const url = file ? URL.createObjectURL(file) : null;
    previewRef.current = url;
    setPreview(url);
    onChange(file);
  }

  // On a phone, "Take photo" opens the phone's own camera app. On a computer it opens a live camera view.
  function onTakePhoto() {
    const phone = window.matchMedia?.("(pointer: coarse)").matches;
    if (phone || !navigator.mediaDevices?.getUserMedia) cameraRef.current?.click();
    else setCameraOpen(true);
  }

  function onPick(e) {
    const file = e.target.files?.[0];
    e.target.value = ""; // lets the same photo be picked again
    accept(file);
  }

  function accept(file) {
    if (!file) return;
    if (!ALLOWED_TYPES.includes(file.type)) {
      setError(t("photo.errType"));
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(t("photo.errSize", { max: MAX_MB }));
      return;
    }
    setError("");
    setFile(file);
  }

  return (
    <div>
      <div className="photo-actions">
        <button type="button" className="btn photo-btn" onClick={onTakePhoto}>
          <span className="big" aria-hidden="true">📷</span>
          {t("photo.take")}
        </button>
        <button type="button" className="btn photo-btn" onClick={() => galleryRef.current?.click()}>
          <span className="big" aria-hidden="true">🖼️</span>
          {t("photo.choose")}
        </button>
      </div>

      {cameraOpen && (
        <CameraDialog
          onClose={() => setCameraOpen(false)}
          onCapture={(file) => {
            setCameraOpen(false);
            accept(file);
          }}
        />
      )}

      <input ref={cameraRef} type="file" accept="image/*" capture="environment" hidden onChange={onPick} />
      <input ref={galleryRef} type="file" accept="image/jpeg,image/png" hidden onChange={onPick} />

      {error && (
        <div role="alert" className="alert alert-error">
          {error}
        </div>
      )}

      {preview && (
        <div className="preview">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={preview} alt={t("photo.alt")} />
          <button type="button" className="btn btn-sm" onClick={() => setFile(null)}>
            ✕ {t("photo.remove")}
          </button>
        </div>
      )}
    </div>
  );
}
