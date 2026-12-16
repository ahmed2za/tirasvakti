import { useLang } from "../i18n";
import type { MessageKey } from "../i18n/tr";

export const KNOWN = new Set<string>([
  "network",
  "daily_limit",
  "invalid_input",
  "rate_limited",
  "cancel_window_closed",
  "invalid_credentials",
  "slot_unavailable",
]);

export function errorKey(code: string): MessageKey {
  if (code === "slot_unavailable") return "time.conflict";
  return KNOWN.has(code) ? (`error.${code}` as MessageKey) : "error.generic";
}

export function Loading() {
  const { t } = useLang();
  return (
    <p className="loading" role="status">
      {t("state.loading")}
    </p>
  );
}

export function ErrorNote({ code, onRetry }: { code: string; onRetry?: () => void }) {
  const { t } = useLang();
  return (
    <div className="error-note">
      <p role="alert">{t(errorKey(code))}</p>
      {onRetry && (
        <button type="button" className="button button-quiet" onClick={onRetry}>
          {t("state.retry")}
        </button>
      )}
    </div>
  );
}
