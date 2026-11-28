"use client";

import { useEffect, useState } from "react";
import { soilApi } from "../lib/api";

// Shows a soil photo from the API. The request carries the login token,
// so a plain <img src="..."> would not work.
export default function AuthImage({ id, variant = "processed", alt }) {
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let url = null;
    let cancelled = false;
    soilApi
      .imageBlob(id, variant)
      .then((blob) => {
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setSrc(url);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [id, variant]);

  if (failed) return <div className="thumb-fail">Photo unavailable</div>;
  if (!src) return <div className="skeleton" style={{ height: 120, borderRadius: 0 }} />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img className="thumb-img" src={src} alt={alt} />;
}
