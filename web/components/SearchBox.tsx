import { t } from "@/lib/i18n";
import type { Lang } from "@/lib/package/types";

/** A plain GET form: works without JavaScript. */
export function SearchBox({ lang, query = "" }: { lang: Lang; query?: string }) {
  const dict = t(lang);

  return (
    <form
      action={`/${lang}/search`}
      role="search"
      className="flex w-full items-stretch gap-2 rounded-2xl border border-line bg-panel p-2 shadow-[0_0_0_1px_rgb(0_0_0/0.2),0_20px_60px_-20px_rgb(232_162_74/0.25)] focus-within:border-accent"
    >
      <label htmlFor="q" className="sr-only">
        {dict.search}
      </label>
      <input
        id="q"
        name="q"
        defaultValue={query}
        placeholder={dict.placeholder}
        autoComplete="off"
        className="min-w-0 flex-1 bg-transparent px-3 py-3 text-base text-text outline-none placeholder:text-muted/70 sm:text-lg"
      />
      <button
        type="submit"
        className="rounded-xl bg-accent px-5 text-sm font-semibold text-ink transition hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        {dict.search}
      </button>
    </form>
  );
}
