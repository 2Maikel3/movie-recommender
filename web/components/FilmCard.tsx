import Link from "next/link";
import { genreLabel } from "@/lib/i18n";
import type { Film, Lang } from "@/lib/package/types";
import { Poster } from "./Poster";

export function FilmCard({
  film,
  lang,
}: {
  film: Film;
  lang: Lang;
  
}) {
  const title = film.title[lang];

  return (
    <Link
      href={`/${lang}/film/${film.id}`}
      className="group block rounded-xl focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
    >
      <Poster
        path={film.poster}
        title={title}
        className="transition duration-300 group-hover:-translate-y-1 group-hover:border-accent"
      />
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
