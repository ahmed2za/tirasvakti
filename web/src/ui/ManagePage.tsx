import { useCallback, useState } from "react";
import { ApiError, api } from "../api/client";
import type { Barber, PublicBooking, Service, Shop } from "../api/types";
import { telHref } from "../domain/money";
import { formatDate, formatTime } from "../domain/time";
import { useLang } from "../i18n";
import { Link } from "./Link";
import { ErrorNote, Loading } from "./states";
import { Summary } from "./Summary";
import { codeOf, useLoad } from "./useLoad";

// The backend reads at most 200 characters (TokenIn); anything else cannot be a real link.
const TOKEN_MAX = 200;

function readToken(fragment: string): string | null {
  try {
    const token = decodeURIComponent(fragment);
    return token === "" || token.length > TOKEN_MAX ? null : token;
  } catch {
    return null;
  }
}

interface Envelope {
  booking: PublicBooking;
}

export function ManagePage({ id, shop }: { id: string; shop: Shop | null }) {
  const { t, lang } = useLang();
  // The token lives after "#": browsers never send it, and we only send it in a POST body.
  const [token] = useState(() => readToken(window.location.hash.slice(1)));
  const load = useCallback(
    () =>
      token === null
        ? Promise.reject(new ApiError(404, "not_found"))
        : Promise.all([
            api.post<Envelope>(`/api/bookings/${id}/view`, { token }),
            api.get<Service[]>("/api/services"),
            api.get<Barber[]>("/api/barbers"),
          ]),
    [id, token],
  );
  const [loaded, retry] = useLoad(load);
  const [updated, setUpdated] = useState<PublicBooking | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (loaded.status === "loading") return <Loading />;
  if (loaded.status === "error") {
    // The backend answers 422 to a token it cannot read; for the customer that is the same wrong link.
    if (loaded.code !== "not_found" && loaded.code !== "invalid_input") return <ErrorNote code={loaded.code} onRetry={retry} />;
    return (
      <section className="notice">
        <h1>{t("manage.notFound")}</h1>
        <p>{t("manage.notFoundHint")}</p>
        <p>
          <Link to="/">{t("page.home")}</Link>
        </p>
      </section>
    );
  }
  const [{ booking: original }, services, barbers] = loaded.data;
  const booking = updated ?? original;
  const service = services.find((s) => s.id === booking.service_id);

  async function cancel() {
    setError(null);
    try {
      const { booking: cancelled } = await api.post<Envelope>(`/api/bookings/${id}/cancel`, { token });
      setUpdated(cancelled);
    } catch (caught) {
      setError(codeOf(caught));
    }
    setConfirming(false);
  }

  return (
    <section className="manage">
      <h1>{t("manage.title")}</h1>
      <Summary
        rows={[
          [t("summary.date"), formatDate(booking.start, lang)],
          [t("summary.time"), formatTime(booking.start, lang)],
          [t("summary.barber"), barbers.find((b) => b.id === booking.barber_id)?.name ?? ""],
          [t("summary.service"), service ? (lang === "tr" ? service.name_tr : service.name_en) : ""],
        ]}
      />
      {booking.status === "cancelled" ? (
        <p className="stamp" role="status">
          {t("manage.cancelled")}
        </p>
      ) : confirming ? (
        <div className="confirm">
          <p>{t("manage.confirmText")}</p>
          <div className="button-row">
            <button
              type="button"
              className="button button-danger"
              onClick={() => {
                void cancel();
              }}
            >
              {t("manage.confirm")}
            </button>
            <button
              type="button"
              className="button button-quiet"
              onClick={() => {
                setConfirming(false);
              }}
            >
              {t("manage.keep")}
            </button>
          </div>
        </div>
      ) : error === "cancel_window_closed" ? null : (
        <button
          type="button"
          className="button button-quiet"
          onClick={() => {
            setConfirming(true);
          }}
        >
          {t("manage.cancel")}
        </button>
      )}
      {error !== null && <ErrorNote code={error} />}
      {error === "cancel_window_closed" && shop && (
        <p>
          <a href={telHref(shop.phone)}>{t("manage.call", { phone: shop.phone })}</a>
        </p>
      )}
    </section>
  );
}
