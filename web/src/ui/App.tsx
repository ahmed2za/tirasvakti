import { useLang } from "../i18n";
import { useRoute } from "../router";
import type { Route } from "../router";
import { LangSwitch } from "./LangSwitch";
import { Link } from "./Link";

function NotFound() {
  const { t } = useLang();
  return (
    <section className="notice">
      <h1>{t("page.notFound")}</h1>
      <p>
        <Link to="/">{t("page.home")}</Link>
      </p>
    </section>
  );
}

function Page({ route }: { route: Route }) {
  switch (route.name) {
    case "notFound":
      return <NotFound />;
    default:
      return null;
  }
}

export function App() {
  const { t } = useLang();
  const route = useRoute();
  return (
    <>
      <a className="skip-link" href="#main">
        {t("nav.skip")}
      </a>
      <div className="shell">
        <header className="topbar">
          <Link to="/" className="wordmark">
            Randevu
          </Link>
          <LangSwitch />
        </header>
        <main id="main" tabIndex={-1}>
          <Page route={route} />
        </main>
      </div>
    </>
  );
}
