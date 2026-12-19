import Link from "next/link";
import { notFound } from "next/navigation";
import { FilmCard } from "@/components/FilmCard";
import { SearchBox } from "@/components/SearchBox";
import { isLang, t } from "@/lib/i18n";
import { getPackage } from "@/lib/package/load";
import { search } from "@/lib/search/engine";

export default async function SearchPage({
  params,
  searchParams,
}: {
  params: Promise<{ lang: string }>;
  searchParams: Promise<{ q?: string | string[] }>;
}) {
  const { lang } = await params;
  if (!isLang(lang)) notFound();
  const raw = (await searchParams).q;
  const query = (Array.isArray(raw) ? raw[0] : raw)?.slice(0, 300) ?? "";
  const dict = t(lang);

  const pkg = await getPackage();
  const result = await search(pkg, query, { lang, limit: 24 });

  return (
    <div className="rise">
      <div className="mx-auto max-w-3xl pt-4">
        <SearchBox lang={lang} query={query} />
      </div>

      {query ? (
        <p className="mt-8 text-sm text-muted">
          {dict.results} <span className="text-text">“{query}”</span>
        </p>
      ) : null}

      {result.mentioned.length > 0 ? (
        <p className="mt-2 text-sm text-muted">
          {dict.mentioned}:{" "}
          {result.mentioned.map((film, index) => (
            <span key={film.id}>
              {index > 0 ? ", " : ""}
              <Link
                href={`/${lang}/film/${film.id}`}
                className="text-accent hover:underline"
              >
                {film.title[lang]}
              </Link>
            </span>
          ))}
        </p>
      ) : null}

      {result.mode === "keywords" ? (
        <p className="mt-2 text-xs text-muted/80">{dict.keywordsNotice}</p>
      ) : null}

      {query && result.hits.length === 0 ? (
        <p className="mt-12 text-center text-muted">{dict.noResults}</p>
      ) : (
        <ul className="mt-8 grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {result.hits.map(({ film }) => (
            <li key={film.id}>
              <FilmCard film={film} lang={lang} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
