import type { AdminBarber, AdminBooking, AdminService } from "../../api/types";
import { ledgerRows } from "../../domain/ledger";
import { clock, formatTime } from "../../domain/time";
import { useLang } from "../../i18n";

interface Props {
  barbers: AdminBarber[];
  services: AdminService[];
  bookings: AdminBooking[];
  window: { from: number; to: number };
  shown: number | undefined;
  selected: string | null;
  onSelect: (id: string) => void;
}

export function Ledger({ barbers, services, bookings, window: span, shown, selected, onSelect }: Props) {
  const { t, lang } = useLang();
  const rows = (span.to - span.from) / 15;
  const hours: number[] = [];
  for (let m = span.from; m < span.to; m += 60) hours.push(m);
  const serviceName = (id: number | null) => {
    const service = services.find((s) => s.id === id);
    return service ? (lang === "tr" ? service.name_tr : service.name_en) : "";
  };

  return (
    <div className="board" style={{ "--rows": rows } as React.CSSProperties}>
      <div className="board-hours" aria-hidden="true">
        <div className="board-corner" />
        <div className="board-track">
          {hours.map((m) => (
            <span key={m} className="hour num" style={{ gridRow: `${String((m - span.from) / 15 + 1)} / span 4` }}>
              {clock(m)}
            </span>
          ))}
        </div>
      </div>
      {barbers.map((barber) => (
        <section
          key={barber.id}
          className="board-col"
          aria-labelledby={`col-${String(barber.id)}`}
          data-narrow-hidden={String(shown !== barber.id)}
        >
          <h3 id={`col-${String(barber.id)}`} className="board-name" title={barber.name}>
            {barber.name}
          </h3>
          <div className="board-track">
            {bookings
              .filter((b) => b.barber_id === barber.id)
              .map((b) => {
                const place = ledgerRows(b, span.from);
                const block = b.kind === "block";
                return (
                  <button
                    key={b.id}
                    type="button"
                    className={block ? "entry entry-block" : "entry"}
                    style={{ gridRow: `${String(place.start)} / ${String(place.end)}` }}
                    aria-pressed={selected === b.id}
                    data-size={place.end - place.start === 1 ? "short" : undefined}
                    onClick={() => {
                      onSelect(b.id);
                    }}
                  >
                    <span className="entry-line">
                      <span className="entry-time num">{formatTime(b.start, lang)}</span>{" "}
                      <span className="entry-name">{block ? t("admin.break") : b.customer_name}</span>
                    </span>
                    <span className="entry-meta">{block ? b.note : serviceName(b.service_id)}</span>
                  </button>
                );
              })}
          </div>
        </section>
      ))}
    </div>
  );
}
