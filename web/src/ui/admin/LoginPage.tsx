import { useState } from "react";
import type { SyntheticEvent } from "react";
import { api } from "../../api/client";
import { useLang } from "../../i18n";
import { navigate } from "../../router";
import { errorKey } from "../states";
import { codeOf } from "../useLoad";

export function LoginPage() {
  const { t } = useLang();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: SyntheticEvent) {
    event.preventDefault();
    setSending(true);
    setError(null);
    try {
      await api.post("/api/admin/login", { email, password });
      navigate("/admin", { replace: true });
    } catch (caught) {
      setError(codeOf(caught));
      setSending(false);
    }
  }

  return (
    <section className="login">
      <h1>{t("login.title")}</h1>
      <form
        className="form"
        onSubmit={(event) => {
          void submit(event);
        }}
      >
        <div className="field">
          <label htmlFor="email">{t("login.email")}</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="password">{t("login.password")}</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
            }}
          />
        </div>
        {error !== null && (
          <p role="alert" className="alert">
            {t(errorKey(error))}
          </p>
        )}
        <button type="submit" className="button button-wide" disabled={sending}>
          {t("login.submit")}
        </button>
      </form>
    </section>
  );
}
