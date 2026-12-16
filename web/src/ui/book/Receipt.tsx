import { useRef, useState } from "react";
import type { Ref } from "react";
import type { Barber, Created, Service, Shop } from "../../api/types";
import { toIcs } from "../../domain/ics";
import { formatPrice } from "../../domain/money";
import { formatDate, formatTime } from "../../domain/time";
import { useLang } from "../../i18n";
import { Summary } from "../Summary";

interface Props {
  result: Created;
  service: Service;
  barber: Barber | undefined;
  shop: Shop | null;
  headingRef: Ref<HTMLHeadingElement>;
  onAgain: () => void;
}

export function Receipt({ result, service, barber, shop, headingRef, onAgain }: Props) {
  const { t, lang } = useLang();
  const [copied, setCopied] = useState<"no" | "yes" | "failed">("no");
  const url = useRef<HTMLParagraphElement>(null);
  const { booking, cancel_token: token } = result;
  // The token stays in the fragment, so it never reaches a server log.
  const link = `${window.location.origin}/r/${booking.id}#${token}`;
  const serviceName = lang === "tr" ? service.name_tr : service.name_en;
  const ics = toIcs({
    id: booking.id,
    start: booking.start,
    end: booking.end,
    title: shop ? `${serviceName}, ${shop.name}` : serviceName,
    location: shop?.address ?? "",
    description: `${t("summary.barber")}: ${barber?.name ?? ""}\n${link}`,
    stamp: new Date(),
  });

  function saveCalendar() {
    const href = URL.createObjectURL(new Blob([ics], { type: "text/calendar;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = href;
    anchor.download = "randevu.ics";
    anchor.click();
    // The download may read the URL after click() returns.
    setTimeout(() => {
      URL.revokeObjectURL(href);
    }, 1000);
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setCopied("yes");
    } catch {
      // Permission denied or no clipboard (some in-app browsers): select it for a manual copy.
      const range = document.createRange();
      if (url.current) range.selectNodeContents(url.current);
      window.getSelection()?.removeAllRanges();
      window.getSelection()?.addRange(range);
      setCopied("failed");
    }
  }

  return (
    <section className="receipt" aria-labelledby="receipt-title">
      <div className="receipt-slip-shadow">
        <div className="receipt-slip">
        <h2 id="receipt-title" ref={headingRef} tabIndex={-1}>
          {t("receipt.title")}
        </h2>
        <Summary
          rows={[
            [t("summary.date"), formatDate(booking.start, lang)],
            [t("summary.time"), formatTime(booking.start, lang)],
            [t("summary.barber"), barber?.name ?? ""],
            [t("summary.service"), serviceName],
            [t("summary.price"), formatPrice(service.price_try, lang)],
          ]}
        />
        {shop && (
          <p className="receipt-shop">
            {shop.name}
            <br />
            {shop.address}
          </p>
        )}
        </div>
      </div>
      <div className="receipt-actions">
        <button type="button" className="button" onClick={saveCalendar}>
          {t("receipt.calendar")}
        </button>
      </div>
      <div className="cancel-link">
        <h3>{t("receipt.cancelLink")}</h3>
        <p className="cancel-url" ref={url}>
          {link}
        </p>
        <button
          type="button"
          className="button button-quiet"
          onClick={() => {
            void copy();
          }}
        >
          {copied === "yes" ? t("receipt.copied") : t("receipt.copy")}
        </button>
        <p role="status" className="hint live">
          {copied === "failed" ? t("receipt.copyFailed") : ""}
        </p>
        <p className="hint">{t("receipt.keep")}</p>
      </div>
      <button type="button" className="text-button" onClick={onAgain}>
        {t("receipt.again")}
      </button>
    </section>
  );
}
