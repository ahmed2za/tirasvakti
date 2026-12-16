import { useState } from "react";
import type { SyntheticEvent } from "react";
import { api } from "../../../api/client";
import type { AdminBarber, ClosedDay } from "../../../api/types";
import { formatDate, istanbulDate } from "../../../domain/time";
import { useLang } from "../../../i18n";
import { Feedback } from "./Feedback";
import { useAction } from "./useAction";

interface Props {
  days: ClosedDay[];
  barbers: AdminBarber[];
  onChange: (next: ClosedDay[]) => void;
}

const sorted = (days: ClosedDay[]) => [...days].sort((a, b) => a.day.localeCompare(b.day));

export function ClosedDaysSection({ days, barbers, onChange }: Props) {
  const { t, lang } = useLang();
  const { outcome, busy, run, refuse } = useAction();
  const [day, setDay] = useState("");
  const [note, setNote] = useState("");
  const today = istanbulDate(new Date());
  const coming = sorted(days).filter((d) => d.day >= today);
  const label = (d: string) => formatDate(`${d}T09:00:00Z`, lang);

  async function add(event: SyntheticEvent) {
    event.preventDefault();
    if (day === "") {
      refuse(t("settings.needDate"));
      return;
    }
    const saved = await run(async () => {
      const added = await api.post<ClosedDay>("/api/admin/closed-days", {
        day,
        note: note.trim() === "" ? null : note,
      });
      onChange([...days.filter((d) => d.day !== added.day), added]);
    });
    if (saved) {
      setDay("");
      setNote("");
    }
  }

  return (
    <section className="settings-block" aria-labelledby="set-closed">
      <h2 id="set-closed">{t("settings.closed")}</h2>
      {coming.length === 0 ? (
        <p className="empty">{t("settings.noClosed")}</p>
      ) : (
        <ul className="rows">
          {coming.map((c) => (
            <li key={c.day} className="row">
              <span className="row-name">
                {label(c.day)}
                {c.note && <span className="row-note"> · {c.note}</span>}
              </span>
              <button
                type="button"
                className="button button-quiet"
                aria-label={t("settings.removeDay", { day: label(c.day) })}
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    await api.del(`/api/admin/closed-days/${c.day}`);
                    onChange(days.filter((d) => d.day !== c.day));
                  })
                }
              >
                {t("settings.remove")}
              </button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="row-add"
        noValidate
        onSubmit={(event) => {
          void add(event);
        }}
      >
        <div className="field">
          <label htmlFor="closed-day">{t("admin.date")}</label>
          <input
            id="closed-day"
            type="date"
            min={today}
            value={day}
            onChange={(e) => {
              setDay(e.target.value);
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="closed-note">{t("admin.note")}</label>
          <input
            id="closed-note"
            maxLength={80}
            value={note}
            onChange={(e) => {
              setNote(e.target.value);
            }}
          />
        </div>
        <button type="submit" className="button" disabled={busy}>
          {t("settings.closeDay")}
        </button>
      </form>
      <Feedback outcome={outcome} barbers={barbers} />
    </section>
  );
}
