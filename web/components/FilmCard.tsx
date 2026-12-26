import Link from "next/link";
import { genreLabel, t } from "@/lib/i18n";
import type { Film, Lang } from "@/lib/package/types";
import { Poster } from "./Poster";

export function titlePath(film: Film, lang: Lang): string {
  return `/${lang}/${film.media === "tv" ? "series" : "film"}/${film.id}`;
}

export function FilmCard({
  film,
  lang,
  badge = false,
}: {
  film: Film;
  lang: Lang;
  /** Say "Series" on the poster, for lists that mix both kinds. */
  badge?: boolean;
}) {
  const title = film.title[lang];

  return (
    <Link
      href={titlePath(film, lang)}
      className="group block rounded-xl focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
    >
      <div className="relative transition duration-300 group-hover:-translate-y-1">
        <Poster path={film.poster} title={title} className="group-hover:border-accent" />
        {badge && film.media === "tv" ? (
          <span className="absolute left-2 top-2 rounded-full bg-accent px-2 py-0.5 text-[11px] font-semibold text-ink">
            {t(lang).seriesBadge}
          </span>
        ) : null}
      </div>
      <h3 className="mt-3 text-sm font-medium leading-snug text-text group-hover:text-accent">
        {title}
      </h3>
      <p className="mt-0.5 text-xs text-muted">
        {[film.year, film.genres.slice(0, 2).map((g) => genreLabel(g, lang)).join(", ")].filter(Boolean).join(" · ")}
        {film.rating > 0 ? ` · ★ ${film.rating.toFixed(1)}` : ""}
      </p>
    </Link>
  );
}
