import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { en } from "./en";
import { tr } from "./tr";
import type { MessageKey } from "./tr";

export type Lang = "tr" | "en";
export type Translate = (key: MessageKey, vars?: Record<string, string>) => string;

const STORAGE_KEY = "tv-lang";
const MESSAGES: Record<Lang, Record<MessageKey, string>> = { tr, en };

export function initialLang(browserLang: string): Lang {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved === "tr" || saved === "en") return saved;
  return browserLang.toLowerCase().startsWith("en") ? "en" : "tr";
}

interface LangValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: Translate;
}

const LangContext = createContext<LangValue | null>(null);

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => initialLang(navigator.language));

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    localStorage.setItem(STORAGE_KEY, next);
    setLangState(next);
  }, []);

  const value = useMemo<LangValue>(() => {
    const t: Translate = (key, vars = {}) =>
      MESSAGES[lang][key].replace(/\{(\w+)\}/g, (whole, name: string) => vars[name] ?? whole);
    return { lang, setLang, t };
  }, [lang, setLang]);

  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export function useLang(): LangValue {
  const value = useContext(LangContext);
  if (value === null) throw new Error("useLang needs a LangProvider above it");
  return value;
}
