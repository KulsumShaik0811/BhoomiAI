"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import LanguageSwitcher from "../../components/LanguageSwitcher";
import { useAuth } from "../../context/AuthContext";
import { useLang } from "../../context/LanguageContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const { t } = useLang();
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(form);
      router.push("/analyze");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-lang">
        <LanguageSwitcher />
      </div>
      <div className="auth-card">
        <div className="auth-brand">
          <div className="brand-mark" aria-hidden="true">🌱</div>
          <h1>BhoomiAI</h1>
          <p>{t("auth.tagline")}</p>
        </div>

        <form className="card" onSubmit={onSubmit}>
          <h2>{t("auth.createTitle")}</h2>
          <label className="field">
            <span className="field-label">{t("auth.name")}</span>
            <input
              className="input"
              value={form.name}
              onChange={set("name")}
              required
              minLength={2}
              autoComplete="name"
              placeholder={t("auth.yourName")}
            />
          </label>
          <label className="field">
            <span className="field-label">{t("auth.email")}</span>
            <input
              className="input"
              type="email"
              value={form.email}
              onChange={set("email")}
              required
              autoComplete="email"
              placeholder="you@example.com"
            />
          </label>
          <label className="field">
            <span className="field-label">{t("auth.password")}</span>
            <input
              className="input"
              type="password"
              value={form.password}
              onChange={set("password")}
              required
              minLength={8}
              maxLength={72}
              autoComplete="new-password"
              placeholder={t("auth.min8")}
            />
          </label>
          {error && (
            <div role="alert" className="alert alert-error">
              {error}
            </div>
          )}
          <button type="submit" className="btn btn-primary btn-lg btn-block" disabled={busy}>
            {busy ? (
              <>
                <span className="spinner" /> {t("auth.creating")}
              </>
            ) : (
              t("auth.createBtn")
            )}
          </button>
        </form>

        <p className="auth-switch">
          {t("auth.already")} <Link href="/login">{t("auth.signInLink")}</Link>
        </p>
      </div>
    </div>
  );
}
