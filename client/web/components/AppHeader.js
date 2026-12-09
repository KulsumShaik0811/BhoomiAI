"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../context/LanguageContext";
import LanguageSwitcher from "./LanguageSwitcher";

export default function AppHeader() {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const { t } = useLang();
  const initial = (user?.name || "?").trim().charAt(0).toUpperCase();

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <span className="brand">
          <span className="brand-mark" aria-hidden="true">🌱</span>
          BhoomiAI
        </span>
        <nav className="topnav" aria-label="Main">
          <Link href="/analyze" className={pathname.startsWith("/analyze") ? "active" : ""}>{t("nav.analyze")}</Link>
          <Link href="/history" className={pathname.startsWith("/history") ? "active" : ""}>{t("nav.history")}</Link>
          <Link href="/trends" className={pathname.startsWith("/trends") ? "active" : ""}>{t("nav.trends")}</Link>
        </nav>
        <div className="topbar-user">
          <LanguageSwitcher />
          <span className="avatar" aria-hidden="true">{initial}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={logout}>
            {t("nav.logout")}
          </button>
        </div>
      </div>
    </header>
  );
}
