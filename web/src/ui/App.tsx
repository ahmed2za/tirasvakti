import { api } from "../api/client";
import type { Shop } from "../api/types";
import { useLang } from "../i18n";
import { useRoute } from "../router";
import type { Route } from "../router";
import { AdminPage } from "./admin/AdminPage";
import { LoginPage } from "./admin/LoginPage";
import { SettingsPage } from "./admin/SettingsPage";
import { BookPage } from "./book/BookPage";
import { KvkkPage } from "./KvkkPage";
import { LangSwitch } from "./LangSwitch";
import { Link } from "./Link";
import { ManagePage } from "./ManagePage";
import { ErrorNote } from "./states";
import { useLoad } from "./useLoad";

const loadShop = () => api.get<Shop>("/api/shop");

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

function Page({ route, shop }: { route: Route; shop: Shop | null }) {
  switch (route.name) {
    case "book":
      return <BookPage shop={shop} />;
    case "booking":
      return <ManagePage key={route.id} id={route.id} shop={shop} />;
    case "kvkk":
      return <KvkkPage shop={shop} />;
    case "login":
      return <LoginPage />;
    case "admin":
      return <AdminPage />;
    case "settings":
      return <SettingsPage />;
    case "notFound":
      return <NotFound />;
  }
}

export function App() {
  const { t } = useLang();
  const route = useRoute();
  const [shop, retryShop] = useLoad(loadShop);
  const shopData = shop.status === "ready" ? shop.data : null;
  return (
    <>
      <a
        className="skip-link"
        href="#main"
        onClick={(event) => {
          // Following "#main" would replace the fragment, and on /r/{id} that is the cancel token.
          event.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        {t("nav.skip")}
      </a>
      <div className="shell">
        <header className="topbar">
          <Link to="/" className="wordmark">
            {shopData?.name ?? "Randevu"}
          </Link>
          <LangSwitch />
        </header>
        {shopData?.demo && (
          <p role="note" className="demo-note">
            {t("demo.note")}{" "}
            {route.name === "login" ? (
              <strong>{t("demo.login")}</strong>
            ) : (
              <Link to="/admin/login">{t("demo.try")}</Link>
            )}
          </p>
        )}
        <main id="main" tabIndex={-1}>
          {/* Only the notice cannot do without the shop; other pages report their own errors. */}
          {route.name === "kvkk" && shop.status === "error" ? (
            <ErrorNote code={shop.code} onRetry={retryShop} />
          ) : (
            <Page route={route} shop={shopData} />
          )}
        </main>
      </div>
    </>
  );
}
