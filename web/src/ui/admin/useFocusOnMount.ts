import { useEffect, useRef } from "react";

/** Panels open only on a tap, so moving focus there also brings them into view on a phone. */
export function useFocusOnMount<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    ref.current?.focus();
  }, []);
  return ref;
}
