import { useState } from "react";
import type { SyntheticEvent } from "react";
import { api } from "../../../api/client";
import type { AdminBarber } from "../../../api/types";
import { useLang } from "../../../i18n";
import { Feedback } from "./Feedback";
import { replaced, swap } from "./order";
import { useAction } from "./useAction";

interface Props {
  barbers: AdminBarber[];
  onChange: (next: AdminBarber[]) => void;
}

export function BarbersSection({ barbers, onChange }: Props) {
  const { t } = useLang();
  const { outcome, busy, run, refuse } = useAction();
  const [name, setName] = useState("");

  async function add(event: SyntheticEvent) {
    event.preventDefault();
    if (name.trim() === "") {
      refuse(t("settings.needName"));
      return;
    }
    const saved = await run(async () => {
      onChange([...barbers, await api.post<AdminBarber>("/api/admin/barbers", { name })]);
    });
    if (saved) setName("");
  }

  const update = (id: number, change: Partial<AdminBarber>) =>
    run(async () => {
      onChange(replaced(barbers, await api.patch<AdminBarber>(`/api/admin/barbers/${String(id)}`, change)));
    });

  const move = (from: number, to: number) =>
    run(async () => {
      onChange(await swap(barbers, from, to, "/api/admin/barbers"));
    });

  return (
    <section className="settings-block" aria-labelledby="set-barbers">
      <h2 id="set-barbers">{t("settings.barbers")}</h2>
      <ul className="rows">
        {barbers.map((barber, index) => (
          <BarberRow
            key={`${String(barber.id)}-${barber.name}`}
            barber={barber}
            first={index === 0}
            last={index === barbers.length - 1}
            busy={busy}
            onSave={(next) => void update(barber.id, { name: next })}
            onActive={(next) => void update(barber.id, { is_active: next })}
            onMove={(step) => void move(index, index + step)}
          />
        ))}
      </ul>
      <form
        className="row-add"
        noValidate
        onSubmit={(event) => {
          void add(event);
        }}
      >
        <div className="field">
          <label htmlFor="new-barber">{t("settings.newBarber")}</label>
          <input
            id="new-barber"
            maxLength={60}
            value={name}
            onChange={(e) => {
              setName(e.target.value);
            }}
          />
        </div>
        <button type="submit" className="button" disabled={busy}>
          {t("settings.addBarber")}
        </button>
      </form>
      <Feedback outcome={outcome} barbers={barbers} />
    </section>
  );
}

interface RowProps {
  barber: AdminBarber;
  first: boolean;
  last: boolean;
  busy: boolean;
  onSave: (name: string) => void;
  onActive: (active: boolean) => void;
  onMove: (step: 1 | -1) => void;
}

function BarberRow({ barber, first, last, busy, onSave, onActive, onMove }: RowProps) {
  const { t } = useLang();
  const [name, setName] = useState(barber.name);
  const vars = { name: barber.name };
  return (
    <li className="row">
      <input
        className="row-name"
        aria-label={t("settings.nameOf", vars)}
        maxLength={60}
        value={name}
        onChange={(e) => {
          setName(e.target.value);
        }}
      />
      <button
        type="button"
        className="button button-quiet"
        aria-label={t("settings.saveItem", vars)}
        disabled={busy || name.trim() === "" || name === barber.name}
        onClick={() => {
          onSave(name);
        }}
      >
        {t("settings.save")}
      </button>
      <Mover name={barber.name} first={first} last={last} busy={busy} onMove={onMove} />
      <label className="check">
        <input
          type="checkbox"
          aria-label={t("settings.takesBookings", vars)}
          checked={barber.is_active}
          disabled={busy}
          onChange={(e) => {
            onActive(e.target.checked);
          }}
        />
        <span aria-hidden="true">{t("settings.active")}</span>
      </label>
    </li>
  );
}

export function Mover(props: { name: string; first: boolean; last: boolean; busy: boolean; onMove: (step: 1 | -1) => void }) {
  const { t } = useLang();
  return (
    <span className="mover">
      <button
        type="button"
        className="icon-button"
        aria-label={t("settings.up", { name: props.name })}
        disabled={props.busy || props.first}
        onClick={() => {
          props.onMove(-1);
        }}
      >
        <span aria-hidden="true">↑</span>
      </button>
      <button
        type="button"
        className="icon-button"
        aria-label={t("settings.down", { name: props.name })}
        disabled={props.busy || props.last}
        onClick={() => {
          props.onMove(1);
        }}
      >
        <span aria-hidden="true">↓</span>
      </button>
    </span>
  );
}
