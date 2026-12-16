import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import type { Dispatch, Ref, SyntheticEvent } from "react";
import { api } from "../../api/client";
import type { Availability, Barber, Created, Service, Shop } from "../../api/types";
import { bookingReducer, initialBooking } from "../../domain/booking";
import type { BookingAction, BookingState, Step } from "../../domain/booking";
import { formatPrice } from "../../domain/money";
import { addDays, dayParts, formatDate, formatTime } from "../../domain/time";
import { useLang } from "../../i18n";
import type { MessageKey } from "../../i18n/tr";
import { ErrorNote, Loading, errorKey } from "../states";
import { Summary } from "../Summary";
import { codeOf, useLoad } from "../useLoad";
import { useToday } from "../useToday";
import { Receipt } from "./Receipt";

const loadCatalog = () =>
  Promise.all([api.get<Service[]>("/api/services"), api.get<Barber[]>("/api/barbers")]);

// Each step forward adds a history entry marked with this key, so browser back walks the steps.
const KEY = "bookStep";
const ORDER: Step[] = ["service", "barber", "time", "details"];
const isStepEntry = (state: unknown) => typeof state === "object" && state !== null && KEY in state;

const STEPS: [Step, MessageKey][] = [
  ["service", "step.service"],
  ["barber", "step.barber"],
  ["time", "step.time"],
  ["details", "step.details"],
];

interface StepProps {
  state: BookingState;
  go: Dispatch<BookingAction>;
  headingRef: Ref<HTMLHeadingElement>;
}

export function BookPage({ shop }: { shop: Shop | null }) {
  const { t } = useLang();
  const [catalog, retry] = useLoad(loadCatalog);
  const today = useToday();
  const days = useMemo(() => Array.from({ length: 14 }, (_, i) => addDays(today, i)), [today]);
  const [booking, dispatch] = useReducer(bookingReducer, today, initialBooking);
  // A day that has passed since the page opened falls back to today.
  const state = days.includes(booking.day) ? booking : { ...booking, day: today };
  const headingRef = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);

  // Move focus to the new step's heading, but only after the visitor acted.
  const go = useCallback((action: BookingAction) => {
    moved.current = true;
    dispatch(action);
  }, []);
  const shown = useRef(state.step);
  useEffect(() => {
    const from = ORDER.indexOf(shown.current);
    if (from !== -1 && ORDER.indexOf(state.step) > from) {
      window.history.pushState({ [KEY]: state.step }, "", window.location.href);
    }
    shown.current = state.step;
  }, [state.step]);
  useEffect(() => {
    const onPop = (event: PopStateEvent) => {
      const step = shown.current;
      if (step !== "service" && step !== "done") {
        go({ type: "back" });
        return;
      }
      // A saved booking (or a restart) leaves step entries behind: skip them to the page's own entry.
      if (isStepEntry(event.state)) window.history.back();
      else if (step === "done") go({ type: "reset" });
    };
    window.addEventListener("popstate", onPop);
    return () => {
      window.removeEventListener("popstate", onPop);
    };
  }, [go]);

  // Also after the catalog reloads, which unmounts the heading.
  const ready = catalog.status === "ready";
  useEffect(() => {
    if (moved.current && ready) headingRef.current?.focus();
  }, [state.step, ready]);

  const head = shop && (
    <header className="book-head">
      <h1>{shop.name}</h1>
      <p>{shop.address}</p>
    </header>
  );
  if (catalog.status !== "ready") {
    return (
      <div className="book">
        {head}
        {catalog.status === "loading" ? <Loading /> : <ErrorNote code={catalog.code} onRetry={retry} />}
      </div>
    );
  }
  const [services, barbers] = catalog.data;
  const service = services.find((s) => s.id === state.serviceId);
  const props: StepProps = { state, go, headingRef };

  return (
    <div className="book">
      {head}
      {state.step !== "done" && (
        <ol className="steps" aria-label={t("step.label")}>
          {STEPS.map(([step, key]) => (
            <li key={step} aria-current={state.step === step ? "step" : undefined}>
              {t(key)}
            </li>
          ))}
        </ol>
      )}
      {state.step === "service" && <ServiceStep {...props} services={services} />}
      {state.step === "barber" && <BarberStep {...props} barbers={barbers} />}
      {state.step === "time" && service && <TimeStep {...props} days={days} />}
      {state.step === "details" && service && (
        <DetailsStep {...props} onGone={retry} service={service} barbers={barbers} />
      )}
      {state.step === "done" && state.result && service && (
        <Receipt
          result={state.result}
          service={service}
          barber={barbers.find((b) => b.id === state.result?.booking.barber_id)}
          shop={shop}
          headingRef={headingRef}
          onAgain={() => {
            go({ type: "reset" });
          }}
        />
      )}
    </div>
  );
}

function StepHeading({ headingRef, children }: { headingRef: Ref<HTMLHeadingElement>; children: string }) {
  return (
    <h2 ref={headingRef} tabIndex={-1} className="step-heading">
      {children}
    </h2>
  );
}

function BackButton({ go }: { go: Dispatch<BookingAction> }) {
  const { t } = useLang();
  return (
    <button
      type="button"
      className="text-button back"
      onClick={() => {
        // Through history when we added the entry, so browser back and this button stay in step.
        if (isStepEntry(window.history.state)) window.history.back();
        else go({ type: "back" });
      }}
    >
      {t("common.back")}
    </button>
  );
}

function ServiceStep({ state, go, headingRef, services }: StepProps & { services: Service[] }) {
  const { t, lang } = useLang();
  return (
    <section className="step">
      <StepHeading headingRef={headingRef}>{t("service.heading")}</StepHeading>
      {state.gone && (
        <p role="alert" className="alert">
          {t("service.gone")}
        </p>
      )}
      {services.length === 0 ? (
        <p className="empty">{t("service.empty")}</p>
      ) : (
        <ul className="ledger">
          {services.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                className="ledger-row"
                onClick={() => {
                  go({ type: "pickService", serviceId: s.id });
                }}
              >
                <span className="row-main">{lang === "tr" ? s.name_tr : s.name_en}</span>
                <span className="row-meta num">{t("service.duration", { min: String(s.duration_min) })}</span>
                <span className="row-end num">{formatPrice(s.price_try, lang)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function BarberStep({ go, headingRef, barbers }: StepProps & { barbers: Barber[] }) {
  const { t } = useLang();
  const pick = (barberId: number | null) => () => {
    go({ type: "pickBarber", barberId });
  };
  return (
    <section className="step">
      <StepHeading headingRef={headingRef}>{t("barber.heading")}</StepHeading>
      <ul className="ledger">
        <li>
          <button type="button" className="ledger-row" onClick={pick(null)}>
            <span className="row-main">{t("barber.any")}</span>
            <span className="row-meta">{t("barber.anyHint")}</span>
          </button>
        </li>
        {barbers.map((b) => (
          <li key={b.id}>
            <button type="button" className="ledger-row" onClick={pick(b.id)}>
              <span className="row-main">{b.name}</span>
            </button>
          </li>
        ))}
      </ul>
      <BackButton go={go} />
    </section>
  );
}

function TimeStep({ state, go, headingRef, days }: StepProps & { days: string[] }) {
  const { t, lang } = useLang();
  const { serviceId, barberId, day, refresh } = state;
  const loadSlots = useCallback(() => {
    const query = new URLSearchParams({ service_id: String(serviceId), date: day });
    if (barberId !== null) query.set("barber_id", String(barberId));
    return api.get<Availability>(`/api/availability?${query.toString()}`);
    // refresh is a dependency on purpose: a lost slot reloads the list.
  }, [serviceId, barberId, day, refresh]); // eslint-disable-line react-hooks/exhaustive-deps
  const [slots, retry] = useLoad(loadSlots);

  return (
    <section className="step">
      <StepHeading headingRef={headingRef}>{t("time.heading")}</StepHeading>
      {state.conflict && (
        <p role="alert" className="alert">
          {t("time.conflict")}
        </p>
      )}
      <div className="days" role="group" aria-label={t("time.days")}>
        {days.map((d) => {
          const parts = dayParts(d, lang);
          return (
            <button
              key={d}
              type="button"
              className="day"
              aria-pressed={d === day}
              aria-label={formatDate(`${d}T09:00:00Z`, lang)}
              onClick={() => {
                go({ type: "pickDay", day: d });
              }}
            >
              <span className="day-name">{parts.weekday}</span>
              <span className="day-number num">{parts.day}</span>
              <span className="day-month">{parts.month}</span>
            </button>
          );
        })}
      </div>
      {slots.status === "loading" && <Loading />}
      {slots.status === "error" && <ErrorNote code={slots.code} onRetry={retry} />}
      {slots.status === "ready" &&
        (slots.data.starts.length === 0 ? (
          <p className="empty">{t("time.empty")}</p>
        ) : (
          <ul className="slots" aria-label={t("time.slots")}>
            {slots.data.starts.map((start) => (
              <li key={start}>
                <button
                  type="button"
                  className="slot num"
                  onClick={() => {
                    go({ type: "pickTime", start });
                  }}
                >
                  {formatTime(start, lang)}
                </button>
              </li>
            ))}
          </ul>
        ))}
      <BackButton go={go} />
    </section>
  );
}

function DetailsStep({
  state,
  go,
  headingRef,
  service,
  barbers,
  onGone,
}: StepProps & { service: Service; barbers: Barber[]; onGone: () => void }) {
  const { t, lang } = useLang();
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const start = state.start ?? "";
  const barberName =
    state.barberId === null ? t("barber.any") : (barbers.find((b) => b.id === state.barberId)?.name ?? "");
  const missing = error === "missing";

  async function submit(event: SyntheticEvent) {
    event.preventDefault();
    if (state.name.trim() === "" || state.phone.trim() === "") {
      setError("missing");
      return;
    }
    setSending(true);
    setError(null);
    try {
      const result = await api.post<Created>("/api/bookings", {
        service_id: service.id,
        barber_id: state.barberId,
        start,
        name: state.name,
        phone: state.phone,
      });
      go({ type: "submitted", result });
    } catch (caught) {
      const code = codeOf(caught);
      if (code === "slot_unavailable") go({ type: "conflict" });
      else if (code === "not_found") {
        go({ type: "gone" });
        onGone();
      } else setError(code);
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="step">
      <StepHeading headingRef={headingRef}>{t("details.heading")}</StepHeading>
      <Summary
        rows={[
          [t("summary.service"), lang === "tr" ? service.name_tr : service.name_en],
          [t("summary.barber"), barberName],
          [t("summary.date"), formatDate(start, lang)],
          [t("summary.time"), formatTime(start, lang)],
          [t("summary.price"), formatPrice(service.price_try, lang)],
        ]}
      />
      <form
        className="form"
        noValidate
        onSubmit={(event) => {
          void submit(event);
        }}
      >
        <div className="field">
          <label htmlFor="name">{t("details.name")}</label>
          <input
            id="name"
            name="name"
            autoComplete="name"
            maxLength={60}
            value={state.name}
            aria-invalid={missing && state.name.trim() === ""}
            onChange={(e) => {
              go({ type: "edit", field: "name", value: e.target.value });
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="phone">{t("details.phone")}</label>
          <input
            id="phone"
            name="phone"
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            maxLength={20}
            aria-describedby="phone-hint"
            value={state.phone}
            aria-invalid={missing && state.phone.trim() === ""}
            onChange={(e) => {
              go({ type: "edit", field: "phone", value: e.target.value });
            }}
          />
          <p id="phone-hint" className="hint">
            {t("details.phoneHint")}
          </p>
        </div>
        {error !== null && (
          <p role="alert" className="alert">
            {missing ? t("details.missing") : error === "invalid_input" ? t("details.invalid") : t(errorKey(error))}
          </p>
        )}
        <p className="privacy">
          {t("details.privacy")}{" "}
          <a href="/kvkk" target="_blank" rel="noreferrer">
            {t("details.privacyLink")}
          </a>
        </p>
        <button type="submit" className="button button-wide" disabled={sending}>
          {sending ? t("details.sending") : t("details.submit")}
        </button>
      </form>
      <BackButton go={go} />
    </section>
  );
}
