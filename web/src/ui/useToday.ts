import { useEffect, useState } from "react";
import { istanbulDate } from "../domain/time";

/** Today's date in Istanbul, kept current for pages left open past midnight. */
export function useToday(): string {
  const [today, setToday] = useState(() => istanbulDate(new Date()));
  useEffect(() => {
    const check = () => {
      setToday(istanbulDate(new Date()));
    };
    const timer = setInterval(check, 60_000);
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, []);
  return today;
}
