import { useSyncExternalStore } from "react";

export type Route =
  | { name: "book" }
  | { name: "booking"; id: string }
  | { name: "kvkk" }
  | { name: "login" }
  | { name: "admin" }
  | { name: "settings" }
  | { name: "notFound" };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const CHANGE = "tv:navigate";

export function matchRoute(pathname: string): Route {
  const path = pathname.length > 1 ? pathname.replace(/\/$/, "") : pathname;
  if (path === "/") return { name: "book" };
  if (path === "/kvkk") return { name: "kvkk" };
  if (path === "/admin/login") return { name: "login" };
  if (path === "/admin") return { name: "admin" };
  if (path === "/admin/settings") return { name: "settings" };
  const id = /^\/r\/([^/]+)$/.exec(path)?.[1];
  if (id !== undefined && UUID.test(id)) return { name: "booking", id };
  return { name: "notFound" };
}

export function navigate(path: string, options: { replace?: boolean } = {}): void {
  if (options.replace === true) window.history.replaceState(null, "", path);
  else window.history.pushState(null, "", path);
  window.dispatchEvent(new Event(CHANGE));
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("popstate", onChange);
  window.addEventListener(CHANGE, onChange);
  return () => {
    window.removeEventListener("popstate", onChange);
    window.removeEventListener(CHANGE, onChange);
  };
}

export function useRoute(): Route {
  const pathname = useSyncExternalStore(subscribe, () => window.location.pathname);
  return matchRoute(pathname);
}
