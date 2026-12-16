import { useState } from "react";
import { useFocusOnMount } from "./useFocusOnMount";
import { api } from "../../api/client";
import type { AdminBarber, AdminBooking, AdminService } from "../../api/types";
import { formatTime } from "../../domain/time";
import { useLang } from "../../i18n";
import { ErrorNote } from "../states";
import { Summary } from "../Summary";
import { codeOf } from "../useLoad";
import { toLogin } from "./useOwnerGuard";

interface Props {
  entry: AdminBooking;
  barbers: AdminBarber[];
  services: AdminService[];
  onClose: () => void;
  onChanged: () => void;
}

export function EntryPanel({ entry, barbers, services, onClose, onChanged }: Props) {
  const { t, lang } = useLang();
  const heading = useFocusOnMount<HTMLHeadingElement>();
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const block = entry.kind === "block";
  const service = services.find((s) => s.id === entry.service_id);

  async function cancel() {
    try {
      await api.post(`/api/admin/bookings/${entry.id}/cancel`, {});
      onChanged();
    } catch (caught) {
      const code = codeOf(caught);
      if (!toLogin(code)) setError(code);
    }
  }

  const rows: [string, string][] = [
    [t("admin.time"), `${formatTime(entry.start, lang)}–${formatTime(entry.end, lang)}`],
    [t("admin.barber"), barbers.find((b) => b.id === entry.barber_id)?.name ?? ""],
  ];
  if (block) {
    if (entry.note) rows.push([t("admin.note"), entry.note]);
  } else {
    rows.push(
      [t("admin.service"), service ? (lang === "tr" ? service.name_tr : service.name_en) : ""],
      [t("admin.source"), entry.source === "web" ? t("admin.web") : t("admin.owner")],
    );
  }

  return (
    <div className="panel-body">
      <h2 ref={heading} tabIndex={-1}>
        {block ? t("admin.break") : entry.customer_name}
      </h2>
      {entry.customer_phone && (
        <p>
          <a className="phone num" href={`tel:${entry.customer_phone}`}>
            {entry.customer_phone}
          </a>
        </p>
      )}
      <Summary rows={rows} />
      {entry.status === "active" &&
        (confirming ? (
          <div className="button-row">
            <button
              type="button"
              className="button button-danger"
              onClick={() => {
                void cancel();
              }}
            >
              {t("admin.confirmCancel")}
            </button>
            <button
              type="button"
              className="button button-quiet"
              onClick={() => {
                setConfirming(false);
              }}
            >
              {t("admin.keep")}
            </button>
          </div>
        ) : (
          <button
            type="button"
            className="button button-quiet"
            onClick={() => {
              setConfirming(true);
            }}
          >
            {t("admin.cancelEntry")}
          </button>
        ))}
      {error !== null && <ErrorNote code={error} />}
      <button type="button" className="text-button" onClick={onClose}>
        {t("admin.close")}
      </button>
    </div>
  );
}
