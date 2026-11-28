"use client";

import { useEffect, useRef, useState } from "react";

const MAX_MB = 8; // keep in sync with MAX_UPLOAD_MB on the server
const ALLOWED_TYPES = ["image/jpeg", "image/png"];

// Camera and gallery pickers. On a phone, "Take photo" opens the back camera.
// Calls onChange(file) with a JPEG/PNG File, or onChange(null) when removed.
export default function PhotoCapture({ onChange }) {
  const cameraRef = useRef(null);
  const galleryRef = useRef(null);
  const previewRef = useRef(null);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");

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

  function onPick(e) {
    const file = e.target.files?.[0];
    e.target.value = ""; // lets the same photo be picked again
    if (!file) return;
    if (!ALLOWED_TYPES.includes(file.type)) {
      setError("Please use a JPEG or PNG photo.");
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`Photo is too large (max ${MAX_MB} MB).`);
      return;
    }
    setError("");
    setFile(file);
  }

  return (
    <div>
      <div className="photo-actions">
        <button type="button" className="btn photo-btn" onClick={() => cameraRef.current?.click()}>
          <span className="big" aria-hidden="true">📷</span>
          Take photo
        </button>
        <button type="button" className="btn photo-btn" onClick={() => galleryRef.current?.click()}>
          <span className="big" aria-hidden="true">🖼️</span>
          Choose photo
        </button>
      </div>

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
          <img src={preview} alt="Selected soil photo" />
          <button type="button" className="btn btn-sm" onClick={() => setFile(null)}>
            ✕ Remove photo
          </button>
        </div>
      )}
    </div>
  );
}
