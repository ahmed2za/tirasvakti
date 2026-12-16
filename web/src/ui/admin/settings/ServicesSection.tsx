import { useId, useState } from "react";
import type { ReactNode } from "react";
import { api } from "../../../api/client";
import type { AdminBarber, AdminService } from "../../../api/types";
import { useLang } from "../../../i18n";
import { Mover } from "./BarbersSection";
import { Feedback } from "./Feedback";
import { move, replaced } from "./order";
import { useAction } from "./useAction";

const LENGTHS = Array.from({ length: 16 }, (_, i) => (i + 1) * 15);

interface Draft {
  name_tr: string;
  name_en: string;
  duration_min: number;
  price: string;
}

const EMPTY: Draft = { name_tr: "", name_en: "", duration_min: 30, price: "" };

function toBody(d: Draft) {
  const price = Number(d.price);
  const ok = d.name_tr.trim() !== "" && d.name_en.trim() !== "" && d.price !== "" && Number.isInteger(price) && price >= 0;
  return ok ? { name_tr: d.name_tr, name_en: d.name_en, duration_min: d.duration_min, price_try: price } : null;
}

interface Props {
  services: AdminService[];
  barbers: AdminBarber[];
  onChange: (next: AdminService[]) => void;
}

export function ServicesSection({ services, barbers, onChange }: Props) {
  const { t, lang } = useLang();
  const { outcome, busy, run, refuse } = useAction();
  const [added, setAdded] = useState(0);

  const update = (id: number, change: object) =>
    run(async () => {
      onChange(replaced(services, await api.patch<AdminService>(`/api/admin/services/${String(id)}`, change)));
    });

  async function add(d: Draft) {
    const body = toBody(d);
    if (body === null) {
      refuse(t("settings.needService"));
      return;
    }
    const saved = await run(async () => {
      onChange([...services, await api.post<AdminService>("/api/admin/services", body)]);
    });
    // A new key empties the form.
    if (saved) setAdded((n) => n + 1);
  }

  return (
    <section className="settings-block" aria-labelledby="set-services">
      <h2 id="set-services">{t("settings.services")}</h2>
      {services.map((service, index) => {
        const name = lang === "tr" ? service.name_tr : service.name_en;
        return (
          <ServiceForm
            // Keyed by id so typed but unsaved edits survive other changes to this service.
            key={service.id}
            legend={name}
            initial={{
              name_tr: service.name_tr,
              name_en: service.name_en,
              duration_min: service.duration_min,
              price: String(service.price_try),
            }}
            busy={busy}
            submit={{ label: t("settings.save"), name: t("settings.saveItem", { name }), quiet: true }}
            onSubmit={(d) => {
              const body = toBody(d);
              if (body === null) refuse(t("settings.needService"));
              else void update(service.id, body);
            }}
          >
            <Mover
              name={name}
              first={index === 0}
              last={index === services.length - 1}
              busy={busy}
              onMove={(step) =>
                void run(() => move(services, index, index + step, "/api/admin/services", onChange))
              }
            />
            <label className="check">
              <input
                type="checkbox"
                aria-label={t("settings.offered", { name })}
                checked={service.is_active}
                disabled={busy}
                onChange={(e) => void update(service.id, { is_active: e.target.checked })}
              />
              <span aria-hidden="true">{t("settings.active")}</span>
            </label>
          </ServiceForm>
        );
      })}
      <ServiceForm
        key={added}
        legend={t("settings.newService")}
        initial={EMPTY}
        busy={busy}
        submit={{ label: t("settings.addService"), name: t("settings.addService"), quiet: false }}
        onSubmit={(d) => void add(d)}
      >
        <Feedback outcome={outcome} barbers={barbers} />
      </ServiceForm>
    </section>
  );
}

interface FormProps {
  legend: string;
  initial: Draft;
  busy: boolean;
  submit: { label: string; name: string; quiet: boolean };
  onSubmit: (d: Draft) => void;
  children?: ReactNode;
}

function ServiceForm({ legend, initial, busy, submit, onSubmit, children }: FormProps) {
  const { t } = useLang();
  const id = useId();
  const [d, setD] = useState(initial);
  const set = (change: Partial<Draft>) => {
    setD({ ...d, ...change });
  };
  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(d);
      }}
    >
      <fieldset className="service">
        <legend>{legend}</legend>
        <div className="service-grid">
          <div className="field">
            <label htmlFor={`${id}-tr`}>{t("settings.nameTr")}</label>
            <input
              id={`${id}-tr`}
              maxLength={60}
              value={d.name_tr}
              onChange={(e) => {
                set({ name_tr: e.target.value });
              }}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-en`}>{t("settings.nameEn")}</label>
            <input
              id={`${id}-en`}
              maxLength={60}
              value={d.name_en}
              onChange={(e) => {
                set({ name_en: e.target.value });
              }}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-len`}>{t("admin.length")}</label>
            <select
              id={`${id}-len`}
              value={d.duration_min}
              onChange={(e) => {
                set({ duration_min: Number(e.target.value) });
              }}
            >
              {LENGTHS.map((m) => (
                <option key={m} value={m}>
                  {t("service.duration", { min: String(m) })}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${id}-price`}>{t("settings.price")}</label>
            <input
              id={`${id}-price`}
              className="num"
              type="number"
              inputMode="numeric"
              min={0}
              max={1000000}
              step={1}
              value={d.price}
              onChange={(e) => {
                set({ price: e.target.value });
              }}
            />
          </div>
        </div>
        <div className="row-tools">
          <button
            type="submit"
            className={submit.quiet ? "button button-quiet" : "button"}
            aria-label={submit.name}
            disabled={busy}
          >
            {submit.label}
          </button>
          {children}
        </div>
      </fieldset>
    </form>
  );
}
