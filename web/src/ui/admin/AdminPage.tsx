import { useCallback, useState } from "react";
import { api } from "../../api/client";
import type { AdminBarber, AdminBooking, AdminService } from "../../api/types";
import { ledgerWindow } from "../../domain/ledger";
import { addDays, formatDate, formatTime, istanbulDate } from "../../domain/time";
import { useLang } from "../../i18n";
import { navigate } from "../../router";
import { Link } from "../Link";
import { ErrorNote, Loading } from "../states";
import { useLoad } from "../useLoad";
import { AddForm } from "./AddForm";
import { EntryPanel } from "./EntryPanel";
import { Ledger } from "./Ledger";
import { useOwnerGuard } from "./useOwnerGuard";

const loadCatalog = () =>
  Promise.all([
    api.get("/api/admin/me"),
    api.get<AdminBarber[]>("/api/admin/barbers"),
    api.get<AdminService[]>("/api/admin/services"),
  ]);

export function AdminPage() {
  const { t, lang } = useLang();
  const [day, setDay] = useState(() => istanbulDate(new Date()));
  const [refresh, setRefresh] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [shown, setShown] = useState<number | null>(null);
  const [catalog, retryCatalog] = useLoad(loadCatalog);
  const loadDay = useCallback(
    () => api.get<AdminBooking[]>(`/api/admin/bookings?date=${day}`),
    // refresh is a dependency on purpose: it reloads the day after a change.
    [day, refresh], // eslint-disable-line react-hooks/exhaustive-deps
  );
  const [bookings, retryDay] = useLoad(loadDay);
  useOwnerGuard(catalog, bookings);

  function goTo(next: string) {
    setDay(next);
    setSelected(null);
  }

  async function signOut() {
    await api.post("/api/admin/logout", {}).catch(() => undefined);
    navigate("/admin/login", { replace: true });
  }

  const toolbar = (
    <div className="admin-bar">
      <h1>{formatDate(`${day}T09:00:00Z`, lang)}</h1>
      <div className="admin-tools">
        <div className="button-row">
          <button type="button" className="button button-quiet" onClick={() => { goTo(addDays(day, -1)); }}>
            {t("admin.prev")}
          </button>
          <button type="button" className="button button-quiet" onClick={() => { goTo(istanbulDate(new Date())); }}>
            {t("admin.today")}
          </button>
          <button type="button" className="button button-quiet" onClick={() => { goTo(addDays(day, 1)); }}>
            {t("admin.next")}
          </button>
        </div>
        <div className="field field-inline">
          <label htmlFor="admin-date">{t("admin.date")}</label>
          <input
            id="admin-date"
            type="date"
            value={day}
            onChange={(e) => {
              if (e.target.value !== "") goTo(e.target.value);
            }}
          />
        </div>
        <button
          type="button"
          className="button"
          onClick={() => {
            setAdding(true);
            setSelected(null);
          }}
        >
          {t("admin.add")}
        </button>
        <Link to="/admin/settings" className="text-button">
          {t("settings.link")}
        </Link>
        <button
          type="button"
          className="text-button"
          onClick={() => {
            void signOut();
          }}
        >
          {t("admin.logout")}
        </button>
      </div>
    </div>
  );

  if (catalog.status === "loading") return <Loading />;
  if (catalog.status === "error") return <ErrorNote code={catalog.code} onRetry={retryCatalog} />;
  const [, allBarbers, services] = catalog.data;
  const dayBookings = bookings.status === "ready" ? bookings.data : [];
  const active = dayBookings.filter((b) => b.status === "active");
  const cancelled = dayBookings.filter((b) => b.status === "cancelled");
  // Inactive barbers only appear on days they still have entries.
  const barbers = allBarbers.filter((b) => b.is_active || active.some((x) => x.barber_id === b.id));
  const shownId = barbers.some((b) => b.id === shown) ? (shown ?? undefined) : barbers[0]?.id;
  // A new entry can only go to a barber who still takes bookings.
  const addFor = barbers.find((b) => b.id === shownId && b.is_active)?.id;
  const entry = dayBookings.find((b) => b.id === selected);
  const changed = () => {
    setRefresh((n) => n + 1);
  };

  return (
    <div className="admin">
      {toolbar}
      <div className="field field-inline narrow-only">
        <label htmlFor="admin-shown">{t("admin.shownBarber")}</label>
        <select
          id="admin-shown"
          value={shownId}
          onChange={(e) => {
            setShown(Number(e.target.value));
          }}
        >
          {barbers.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
      </div>
      <div className="admin-body">
        <div className="admin-main">
          {bookings.status === "loading" && <Loading />}
          {bookings.status === "error" && <ErrorNote code={bookings.code} onRetry={retryDay} />}
          {bookings.status === "ready" && active.length === 0 && <p className="empty">{t("admin.empty")}</p>}
          <Ledger
            barbers={barbers}
            services={services}
            bookings={active}
            window={ledgerWindow(active)}
            shown={shownId}
            selected={selected}
            onSelect={(id) => {
              setSelected(id);
              setAdding(false);
            }}
          />
          {cancelled.length > 0 && (
            <details className="cancelled">
              <summary>{t("admin.cancelledList", { count: String(cancelled.length) })}</summary>
              <ul>
                {cancelled.map((b) => (
                  <li key={b.id}>
                    <span className="num">{formatTime(b.start, lang)}</span>{" "}
                    {b.kind === "block" ? t("admin.break") : b.customer_name}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
        <aside className="panel">
          {adding ? (
            <AddForm
              day={day}
              barbers={barbers.filter((b) => b.is_active)}
              services={services.filter((s) => s.is_active)}
              barberId={addFor}
              onClose={() => {
                setAdding(false);
              }}
              onSaved={(saved) => {
                setAdding(false);
                setSelected(saved.id);
                changed();
              }}
            />
          ) : entry ? (
            <EntryPanel
              key={entry.id}
              entry={entry}
              barbers={allBarbers}
              services={services}
              onClose={() => {
                setSelected(null);
              }}
              onChanged={changed}
            />
          ) : (
            <p className="hint">{t("admin.panelHint")}</p>
          )}
        </aside>
      </div>
    </div>
  );
}
