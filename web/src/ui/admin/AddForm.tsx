import { useState } from "react";
import { useFocusOnMount } from "./useFocusOnMount";
import type { SyntheticEvent } from "react";
import { api } from "../../api/client";
import type { AdminBarber, AdminBooking, AdminService } from "../../api/types";
import { clock, istanbulIso } from "../../domain/time";
import { useLang } from "../../i18n";
import { errorKey } from "../states";
import { codeOf } from "../useLoad";
import { toLogin } from "./useOwnerGuard";

const TIMES = Array.from({ length: (24 - 6) * 4 }, (_, i) => 6 * 60 + i * 15);
const LENGTHS = [15, 30, 45, 60, 90, 120, 180, 240, 480, 720];

interface Props {
  day: string;
  barbers: AdminBarber[];
  services: AdminService[];
  barberId: number | undefined;
  onClose: () => void;
  onSaved: (entry: AdminBooking) => void;
}

export function AddForm({ day, barbers, services, barberId, onClose, onSaved }: Props) {
  const { t, lang } = useLang();
  const heading = useFocusOnMount<HTMLHeadingElement>();
  const [kind, setKind] = useState<"customer" | "block">("customer");
  const [barber, setBarber] = useState(String(barberId ?? barbers[0]?.id ?? ""));
  const [time, setTime] = useState(9 * 60);
  const [serviceId, setServiceId] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [minutes, setMinutes] = useState(30);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(event: SyntheticEvent) {
    event.preventDefault();
    const customer = kind === "customer";
    if (barber === "" || (customer && (serviceId === "" || name.trim() === "" || phone.trim() === ""))) {
      setError("check");
      return;
    }
    const base = { barber_id: Number(barber), start: istanbulIso(day, time), kind };
    const body = customer
      ? { ...base, service_id: Number(serviceId), name, phone }
      : { ...base, minutes, note: note.trim() === "" ? null : note };
    setSaving(true);
    setError(null);
    try {
      onSaved(await api.post<AdminBooking>("/api/admin/bookings", body));
    } catch (caught) {
      const code = codeOf(caught);
      if (!toLogin(code)) setError(code);
      setSaving(false);
    }
  }

  const message =
    error === "check"
      ? t("admin.missing")
      : error === "invalid_input"
        ? t("admin.checkFields")
      : error === "slot_unavailable"
        ? t("admin.slotTaken")
        : error !== null
          ? t(errorKey(error))
          : null;

  return (
    <form
      className="panel-body form"
      noValidate
      onSubmit={(event) => {
        void save(event);
      }}
    >
      <h2 ref={heading} tabIndex={-1}>
        {t("admin.add")}
      </h2>
      <fieldset className="choice">
        <legend>{t("admin.kind")}</legend>
        {(["customer", "block"] as const).map((value) => (
          <label key={value}>
            <input
              type="radio"
              name="kind"
              value={value}
              checked={kind === value}
              onChange={() => {
                setKind(value);
              }}
            />
            {value === "customer" ? t("admin.kindCustomer") : t("admin.kindBlock")}
          </label>
        ))}
      </fieldset>
      <div className="field">
        <label htmlFor="add-barber">{t("admin.barber")}</label>
        <select
          id="add-barber"
          value={barber}
          onChange={(e) => {
            setBarber(e.target.value);
          }}
        >
          {barbers.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="add-time">{t("admin.time")}</label>
        <select
          id="add-time"
          className="num"
          value={time}
          onChange={(e) => {
            setTime(Number(e.target.value));
          }}
        >
          {TIMES.map((m) => (
            <option key={m} value={m}>
              {clock(m)}
            </option>
          ))}
        </select>
      </div>
      {kind === "customer" ? (
        <>
          <div className="field">
            <label htmlFor="add-service">{t("admin.service")}</label>
            <select
              id="add-service"
              value={serviceId}
              onChange={(e) => {
                setServiceId(e.target.value);
              }}
            >
              <option value="">{t("admin.choose")}</option>
              {services.map((s) => (
                <option key={s.id} value={s.id}>
                  {lang === "tr" ? s.name_tr : s.name_en}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="add-name">{t("admin.name")}</label>
            <input
              id="add-name"
              maxLength={60}
              value={name}
              onChange={(e) => {
                setName(e.target.value);
              }}
            />
          </div>
          <div className="field">
            <label htmlFor="add-phone">{t("admin.phone")}</label>
            <input
              id="add-phone"
              type="tel"
              inputMode="tel"
              maxLength={20}
              value={phone}
              onChange={(e) => {
                setPhone(e.target.value);
              }}
            />
          </div>
        </>
      ) : (
        <>
          <div className="field">
            <label htmlFor="add-length">{t("admin.length")}</label>
            <select
              id="add-length"
              value={minutes}
              onChange={(e) => {
                setMinutes(Number(e.target.value));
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
            <label htmlFor="add-note">{t("admin.note")}</label>
            <input
              id="add-note"
              maxLength={80}
              value={note}
              onChange={(e) => {
                setNote(e.target.value);
              }}
            />
          </div>
        </>
      )}
      {message !== null && (
        <p role="alert" className="alert">
          {message}
        </p>
      )}
      <div className="button-row">
        <button type="submit" className="button" disabled={saving}>
          {saving ? t("admin.saving") : t("admin.save")}
        </button>
        <button type="button" className="button button-quiet" onClick={onClose}>
          {t("admin.close")}
        </button>
      </div>
    </form>
  );
}
