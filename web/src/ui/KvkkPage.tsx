import type { Shop } from "../api/types";
import { telHref } from "../domain/money";
import { useLang } from "../i18n";
import { Loading } from "./states";

export function KvkkPage({ shop }: { shop: Shop | null }) {
  const { t } = useLang();
  if (shop === null) return <Loading />;
  return (
    <article className="prose">
      <h1>{t("kvkk.title")}</h1>
      <p>{t("kvkk.what", { shop: shop.name, address: shop.address })}</p>
      <p>{t("kvkk.basis")}</p>
      <p>{t("kvkk.keep")}</p>
      <p>{t("kvkk.noAccount")}</p>
      <p>
        {t("kvkk.rights")} <a href={telHref(shop.phone)}>{shop.phone}</a>
      </p>
    </article>
  );
}
