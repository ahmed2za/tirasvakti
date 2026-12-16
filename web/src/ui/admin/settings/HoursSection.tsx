import { useCallback, useState } from "react";
import type { SyntheticEvent } from "react";
import { api } from "../../../api/client";
import type { AdminBarber, DayHours } from "../../../api/types";
import { useLang } from "../../../i18n";
import { ErrorNote, Loading } from "../../states";
import { useLoad } from "../../useLoad";
import { Feedback } from "./Feedback";
import { useAction } from "./useAction";

interface Day {
  open: boolean;
  opens: string;
  closes: string;
}

// 14 December 2026 is a Monday; the backend counts weekdays from Monday = 0.
const MONDAY = Date.UTC(2026, 11, 14, 9);

function weekdayName(weekday: number, lang: string): string {
  return new Intl.DateTimeFormat(lang === "tr" ? "tr-TR" : "en-GB", {
    weekday: "long",
    timeZone: "Europe/Istanbul",
  }).format(new Date(MONDAY + weekday * 86_400_000));
}

function toDays(week: DayHours[]): Day[] {
  return Array.from({ length: 7 }, (_, weekday) => {
    const hours = week.find((d) => d.weekday === weekday);
    return hours
      ? { open: true, opens: hours.opens_at.slice(0, 5), closes: hours.closes_at.slice(0, 5) }
      : { open: false, opens: "09:00", closes: "20:00" };
  });
}

export function HoursSection({ barbers }: { barbers: AdminBarber[] }) {
  const { t } = useLang();
  const [picked, setPicked] = useState<number | null>(null);
  const barberId = barbers.some((b) => b.id === picked) ? picked : (barbers[0]?.id ?? null);
  const load = useCallback(
    () =>
      barberId === null
        ? Promise.resolve({ days: [] })
        : api.get<{ days: DayHours[] }>(`/api/admin/barbers/${String(barberId)}/hours`),
    [barberId],
  );
  const [week, retry] = useLoad(load);

  return (
    <section className="settings-block" aria-labelledby="set-hours">
      <h2 id="set-hours">{t("settings.hours")}</h2>
      {barberId === null && <p className="empty">{t("settings.noBarbers")}</p>}
      <div className="field field-inline" hidden={barberId === null}>
        <label htmlFor="hours-barber">{t("admin.barber")}</label>
        <select
          id="hours-barber"
          value={barberId ?? ""}
          onChange={(e) => {
            setPicked(Number(e.target.value));
          }}
        >
          {barbers.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
      </div>
      {week.status === "loading" && <Loading />}
      {week.status === "error" && <ErrorNote code={week.code} onRetry={retry} />}
      {week.status === "ready" && barberId !== null && (
        <WeekForm key={barberId} barberId={barberId} initial={toDays(week.data.days)} barbers={barbers} />
      )}
    </section>
  );
}

function WeekForm({ barberId, initial, barbers }: { barberId: number; initial: Day[]; barbers: AdminBarber[] }) {
  const { t, lang } = useLang();
  const { outcome, busy, run, refuse } = useAction();
  const [days, setDays] = useState(initial);

  const set = (weekday: number, change: Partial<Day>) => {
    setDays(days.map((d, i) => (i === weekday ? { ...d, ...change } : d)));
  };

  async function save(event: SyntheticEvent) {
    event.preventDefault();
    // "HH:MM" strings compare correctly as text.
    const bad = days.findIndex((d) => d.open && (d.opens === "" || d.closes === "" || d.opens >= d.closes));
    if (bad !== -1) {
      refuse(t("settings.badHours", { day: weekdayName(bad, lang) }));
      return;
    }
    const body = {
      days: days.flatMap((d, weekday) => (d.open ? [{ weekday, opens_at: d.opens, closes_at: d.closes }] : [])),
    };
    await run(async () => {
      await api.put(`/api/admin/barbers/${String(barberId)}/hours`, body);
    }, true);
  }

  return (
    <form
      className="week"
      noValidate
      onSubmit={(event) => {
        void save(event);
      }}
    >
      <p className="hint">{t("settings.hoursHint")}</p>
      {days.map((d, weekday) => {
        const day = weekdayName(weekday, lang);
        return (
          <div key={day} className="week-row">
            <label className="check week-day">
              <input
                type="checkbox"
                aria-label={t("settings.openOn", { day })}
                checked={d.open}
                onChange={(e) => {
                  set(weekday, { open: e.target.checked });
                }}
              />
              <span aria-hidden="true">{day}</span>
            </label>
            <input
              type="time"
              className="num"
              step={900}
              aria-label={t("settings.opens", { day })}
              disabled={!d.open}
              value={d.opens}
              onChange={(e) => {
                set(weekday, { opens: e.target.value });
              }}
            />
            <span aria-hidden="true">–</span>
            <input
              type="time"
              className="num"
              step={900}
              aria-label={t("settings.closes", { day })}
              disabled={!d.open}
              value={d.closes}
              onChange={(e) => {
                set(weekday, { closes: e.target.value });
              }}
            />
          </div>
        );
      })}
      <div className="row-tools">
        <button type="submit" className="button" disabled={busy}>
          {t("settings.saveHours")}
        </button>
      </div>
      <Feedback outcome={outcome} barbers={barbers} />
    </form>
  );
}
