import Link from "next/link";
import { notFound } from "next/navigation";
import { FilmCard, titlePath } from "@/components/FilmCard";
import { FilterPanel } from "@/components/FilterPanel";
import { MediaTabs } from "@/components/MediaTabs";
import { SearchBox } from "@/components/SearchBox";
import { constraintLabel, isLang, t } from "@/lib/i18n";
import { getPackage } from "@/lib/package/load";
import { hasSeries } from "@/lib/search/audience";
import { search } from "@/lib/search/engine";
import { filterOptions, hasFilters, parseFilters } from "@/lib/search/filters";

export default async function SearchPage({
  params,
  searchParams,
}: {
  params: Promise<{ lang: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const all = await searchParams;
  const raw = all.q;
  const query = (Array.isArray(raw) ? raw[0] : raw)?.slice(0, 300) ?? "";
  const parsed = parseFilters(all);
  const dict = t(lang);

  const pkg = await getPackage();
  const tabs = hasSeries(pkg);
  const filters = tabs ? parsed : { ...parsed, media: undefined };
  const tab = filters.media ?? "all";
  const result = await search(pkg, query, { limit: 24, filters });
  const labels = new Map((pkg.moods?.moods ?? []).map((m) => [m.id, m.label[lang]]));
  const chips = result.understood.map((c) => constraintLabel(c, lang));
  const moodNames = result.moods.map((id) => labels.get(id) ?? id);

  return (
    <div className="rise">
      <div className="mx-auto max-w-3xl pt-4">
        {tabs ? <MediaTabs lang={lang} active={tab} query={query} /> : null}
        <SearchBox lang={lang} query={query} media={filters.media}>
          <FilterPanel
            key={tab}
            lang={lang}
            query={query}
            filters={filters}
            options={filterOptions(pkg, filters.media)}
          />
        </SearchBox>
      </div>

      {query ? (
        <p className="mt-8 text-sm text-muted">
          {dict.results} <span className="text-text">“{query}”</span>
        </p>
      ) : result.mode === "browse" ? (
        <p className="mt-8 text-sm text-muted">
          {hasFilters(filters) || !tabs ? dict.browseTitle : dict.browseTabs[tab]}
        </p>
      ) : null}

      {result.corrected ? (
        <p className="mt-2 text-sm text-muted">
          {dict.correctedTo} <span className="text-text">“{result.corrected}”</span>
        </p>
      ) : null}

      {chips.length > 0 ? (
        <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-muted">
          <span>{dict.understood}:</span>
          {chips.map((label) => (
            <span key={label} className="rounded-full border border-line px-3 py-0.5 text-xs text-text">
              {label}
            </span>
          ))}
        </p>
      ) : null}

      {result.mentioned.length > 0 ? (
        <p className="mt-2 text-sm text-muted">
          {result.feeling ? dict.feelingOf : dict.mentioned}:{" "}
          {result.mentioned.map((film, index) => (
            <span key={`${film.media}-${film.id}`}>
              {index > 0 ? ", " : ""}
              <Link
                href={titlePath(film, lang)}
                className="text-accent hover:underline"
              >
                {film.title[lang]}
              </Link>
            </span>
          ))}
        </p>
      ) : null}

      {moodNames.length > 0 ? (
        <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-muted">
          {result.feeling ? null : <span>{dict.moodsFound}:</span>}
          {moodNames.map((name) => (
            <span key={name} className="rounded-full bg-accent-soft px-3 py-0.5 text-xs text-accent">
              {name}
            </span>
          ))}
        </p>
      ) : null}

      {result.mode === "keywords" ? (
        <p className="mt-2 text-xs text-muted/80">{dict.keywordsNotice}</p>
      ) : null}

      {(query || hasFilters(filters) || filters.media) && result.hits.length === 0 ? (
        <p className="mt-12 text-center text-muted">{dict.noResults}</p>
      ) : (
        <ul className="mt-8 grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {result.hits.map(({ film }) => (
            <li key={`${film.media}-${film.id}`}>
              <FilmCard film={film} lang={lang} badge={tab === "all"} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
