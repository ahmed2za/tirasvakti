import type { AdminBarber } from "../../../api/types";
import { formatDate, formatTime } from "../../../domain/time";
import { useLang } from "../../../i18n";
import { errorKey } from "../../states";
import type { Outcome } from "./useAction";

export function Feedback({ outcome, barbers }: { outcome: Outcome; barbers: AdminBarber[] }) {
  const { t, lang } = useLang();
  // The status region stays mounted so screen readers announce "Saved." when it appears.
  const status = (
    <p role="status" className="saved">
      {outcome === "saved" ? t("settings.saved") : ""}
    </p>
  );
  if (outcome === null || outcome === "saved") return status;
  const { code, clashes } = outcome;
  const message =
    outcome.message ??
    (code === "conflicting_bookings"
      ? t("settings.conflict")
      : code === "invalid_input"
        ? t("admin.checkFields")
        : t(errorKey(code)));
  return (
    <>
      {status}
      <div role="alert" className="alert">
        <p>{message}</p>
        {clashes.length > 0 && (
          <ul className="clashes">
            {clashes.map((c) => (
              <li key={c.id}>
                {formatDate(c.start, lang)}, <span className="num">{formatTime(c.start, lang)}</span>,{" "}
                {barbers.find((b) => b.id === c.barber_id)?.name}
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
