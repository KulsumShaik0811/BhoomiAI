"use client";

import { useLang } from "../context/LanguageContext";
import { LANGS } from "../lib/i18n";

export default function LanguageSwitcher() {
  const { lang, setLang, t } = useLang();
  return (
    <select className="lang-select" value={lang} onChange={(e) => setLang(e.target.value)} aria-label={t("lang.label")}>
      {LANGS.map((l) => (
        <option key={l.code} value={l.code}>
          {l.label}
        </option>
      ))}
    </select>
  );
}
