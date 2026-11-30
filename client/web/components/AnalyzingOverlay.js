"use client";

import { useEffect, useRef, useState } from "react";
import { useLang } from "../context/LanguageContext";

const TIP_COUNT = 6;

// Shown while an analysis runs: a seedling grows through the three soils the app recognises, and a farming tip
// changes every few seconds. The bar is indeterminate on purpose: the server does not report real progress.
export default function AnalyzingOverlay({ open, onCancel }) {
  const { t } = useLang();
  const [tip, setTip] = useState(0);
  const cancelRef = useRef(onCancel);
  cancelRef.current = onCancel; // the latest handler, without restarting the tip timer on every render

  useEffect(() => {
    if (!open) return undefined;
    setTip(Math.floor(Math.random() * TIP_COUNT));
    const timer = setInterval(() => setTip((n) => (n + 1) % TIP_COUNT), 5500);
    const onKey = (e) => e.key === "Escape" && cancelRef.current();
    window.addEventListener("keydown", onKey);
    return () => {
      clearInterval(timer);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!open) return null;

  return (
    <div className="analyzing" role="status" aria-live="polite">
      <div className="analyzing-box">
        <svg className="scene" viewBox="0 0 240 190" aria-hidden="true">
          <defs>
            <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#dff0e4" />
              <stop offset="1" stopColor="#f4f8ef" />
            </linearGradient>
            <clipPath id="frame">
              <rect width="240" height="190" rx="22" />
            </clipPath>
          </defs>
          <g clipPath="url(#frame)">
            <rect width="240" height="190" fill="url(#sky)" />

            <g className="sun" transform="translate(196 38)">
              <g className="sun-rays">
                {Array.from({ length: 8 }, (_, i) => (
                  <rect key={i} x="-2" y="-27" width="4" height="9" rx="2" fill="#e0a526" transform={`rotate(${i * 45})`} />
                ))}
              </g>
              <circle r="14" fill="#f2b632" />
            </g>

            <g className="cloud" fill="#fff">
              <ellipse cx="58" cy="40" rx="24" ry="11" />
              <ellipse cx="44" cy="44" rx="16" ry="9" />
              <ellipse cx="72" cy="45" rx="17" ry="9" />
            </g>
            <g className="rain" stroke="#7fb4d6" strokeWidth="2.5" strokeLinecap="round">
              <line className="drop d1" x1="48" y1="62" x2="48" y2="68" />
              <line className="drop d2" x1="60" y1="62" x2="60" y2="68" />
              <line className="drop d3" x1="72" y1="62" x2="72" y2="68" />
            </g>

            {/* the three soils: black, red, alluvial */}
            <rect y="112" width="240" height="30" fill="#3b2f29" />
            <rect y="142" width="240" height="26" fill="#b5523a" />
            <rect y="168" width="240" height="22" fill="#d6b883" />
            <circle cx="40" cy="155" r="3" fill="#9a4430" />
            <circle cx="170" cy="152" r="2.5" fill="#9a4430" />
            <circle cx="90" cy="180" r="3" fill="#bf9f6c" />
            <circle cx="200" cy="178" r="2.5" fill="#bf9f6c" />
            <path d="M0 112 Q60 104 120 112 T240 112" fill="#4a3a32" />

            {/* seedling */}
            <g className="seedling" transform="translate(120 112)">
              <path className="stem" d="M0 0 C-2 -18 2 -34 0 -52" fill="none" stroke="#3d8f55" strokeWidth="4" strokeLinecap="round" />
              <g className="leaf leaf-l" transform="translate(0 -40)">
                <path d="M0 0 C-10 -14 -28 -12 -32 -4 C-24 6 -8 6 0 0Z" fill="#4fae6b" />
              </g>
              <g className="leaf leaf-r" transform="translate(0 -52)">
                <path d="M0 0 C10 -16 28 -16 34 -6 C26 6 8 6 0 0Z" fill="#62c07f" />
              </g>
            </g>
          </g>
        </svg>

        <h2 className="analyzing-title">{t("loading.title")}</h2>
        <div className="analyzing-bar" aria-hidden="true">
          <span />
        </div>
        <p className="analyzing-sub">{t("loading.sub")}</p>

        <div className="tipcard">
          <div className="tipcard-label">{t("loading.tipLabel")}</div>
          <p key={tip} className="tipcard-text">
            {t(`tip.${tip + 1}`)}
          </p>
        </div>

        <button type="button" className="btn btn-sm" onClick={onCancel}>
          {t("loading.cancel")}
        </button>
      </div>
    </div>
  );
}
