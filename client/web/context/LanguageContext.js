"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { LANGS, cropName, soilName, translate } from "../lib/i18n";

const LanguageContext = createContext(null);
const STORAGE_KEY = "bhoomi_lang";

export function LanguageProvider({ children }) {
  const [lang, setLangState] = useState("en");

  // Read the saved choice after the first render, so the server and browser HTML match.
  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved && LANGS.some((l) => l.code === saved)) setLangState(saved);
    } catch {
      /* storage blocked: stay on English */
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((code) => {
    setLangState(code);
    try {
      localStorage.setItem(STORAGE_KEY, code);
    } catch {
      /* ignore */
    }
  }, []);

  const value = useMemo(
    () => ({
      lang,
      setLang,
      info: LANGS.find((l) => l.code === lang) || LANGS[0],
      t: (key, vars, fallback) => translate(lang, key, vars, fallback),
      crop: (name) => cropName(lang, name),
      soil: (name) => soilName(lang, name),
    }),
    [lang, setLang]
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLang() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLang must be used inside LanguageProvider");
  return ctx;
}
