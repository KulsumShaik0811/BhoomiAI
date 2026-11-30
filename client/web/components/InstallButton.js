"use client";

import { useEffect, useState } from "react";
import { useLang } from "../context/LanguageContext";

// Shows "Install app" only when the browser says the app can be installed (Chrome and Edge, over https).
export default function InstallButton() {
  const { t } = useLang();
  const [promptEvent, setPromptEvent] = useState(null);

  useEffect(() => {
    const onPrompt = (e) => {
      e.preventDefault();
      setPromptEvent(e);
    };
    const onInstalled = () => setPromptEvent(null);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  if (!promptEvent) return null;

  async function install() {
    promptEvent.prompt();
    await promptEvent.userChoice;
    setPromptEvent(null); // the browser only allows one prompt per event
  }

  return (
    <button type="button" className="btn btn-sm" onClick={install} style={{ marginTop: 10 }}>
      📲 {t("pwa.install")}
    </button>
  );
}
