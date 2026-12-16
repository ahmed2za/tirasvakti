import { useState } from "react";
import { api } from "../../api/client";
import type { AdminBarber, AdminService, ClosedDay } from "../../api/types";
import { useLang } from "../../i18n";
import { Link } from "../Link";
import { ErrorNote, Loading } from "../states";
import { useLoad } from "../useLoad";
import { BarbersSection } from "./settings/BarbersSection";
import { ClosedDaysSection } from "./settings/ClosedDaysSection";
import { HoursSection } from "./settings/HoursSection";
import { byPosition } from "./settings/order";
import { ServicesSection } from "./settings/ServicesSection";
import { useOwnerGuard } from "./useOwnerGuard";

const loadAll = () =>
  Promise.all([
    api.get("/api/admin/me"),
    api.get<AdminBarber[]>("/api/admin/barbers"),
    api.get<AdminService[]>("/api/admin/services"),
    api.get<ClosedDay[]>("/api/admin/closed-days"),
  ]);

export function SettingsPage() {
  const { t } = useLang();
  const [loaded, retry] = useLoad(loadAll);
  useOwnerGuard(loaded);
  return (
    <div className="settings">
      <div className="admin-bar">
        <h1>{t("settings.title")}</h1>
        <Link to="/admin" className="text-button">
          {t("settings.back")}
        </Link>
      </div>
      {loaded.status === "loading" && <Loading />}
      {loaded.status === "error" && <ErrorNote code={loaded.code} onRetry={retry} />}
      {loaded.status === "ready" && (
        <Settings barbers={loaded.data[1]} services={loaded.data[2]} closed={loaded.data[3]} />
      )}
    </div>
  );
}

/** Seeds local state once; every change then replaces items with what the server sent back. */
function Settings(props: { barbers: AdminBarber[]; services: AdminService[]; closed: ClosedDay[] }) {
  const [barbers, setBarbers] = useState(() => byPosition(props.barbers));
  const [services, setServices] = useState(() => byPosition(props.services));
  const [closed, setClosed] = useState(props.closed);
  return (
    <>
      <BarbersSection barbers={barbers} onChange={setBarbers} />
      <ServicesSection services={services} barbers={barbers} onChange={setServices} />
      <HoursSection barbers={barbers} />
      <ClosedDaysSection days={closed} barbers={barbers} onChange={setClosed} />
    </>
  );
}
