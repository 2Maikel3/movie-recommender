import Link from "next/link";
import { t } from "@/lib/i18n";
import type { Lang } from "@/lib/package/types";
import type { Filters } from "@/lib/search/filters";

const TABS = ["all", "movie", "tv"] as const;

/** Search everything, only films or only series. Keeps the query when switching. */
export function MediaTabs({
  lang,
  active,
  query = "",
}: {
  lang: Lang;
  active: NonNullable<Filters["media"]>;
  query?: string;
}) {
  const dict = t(lang);

  return (
    <nav aria-label={dict.search} className="mb-3 flex justify-center gap-1">
      {TABS.map((tab) => {
        const params = new URLSearchParams();
        if (query) params.set("q", query);
        params.set("media", tab);
        // With nothing typed, "All" is the home page.
        const href = !query && tab === "all" ? `/${lang}` : `/${lang}/search?${params}`;
        return (
          <Link
            key={tab}
            href={href}
            aria-current={tab === active ? "page" : undefined}
            className="rounded-full border border-transparent px-4 py-1.5 text-sm text-muted transition hover:text-text aria-[current=page]:border-accent aria-[current=page]:bg-accent-soft aria-[current=page]:text-accent"
          >
            {dict.tabs[tab]}
          </Link>
        );
      })}
    </nav>
  );
}
