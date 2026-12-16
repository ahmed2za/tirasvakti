import { useLang } from "../i18n";
import type { Lang } from "../i18n";

const LANGS: Lang[] = ["tr", "en"];

export function LangSwitch() {
  const { lang, setLang, t } = useLang();
  return (
    <div className="lang-switch" role="group" aria-label={t("lang.switch")}>
      {LANGS.map((code) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-pressed={lang === code}
          onClick={() => {
            setLang(code);
          }}
        >
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
