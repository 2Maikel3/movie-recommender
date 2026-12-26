import Link from "next/link";
import { notFound } from "next/navigation";
import { FilmCard } from "@/components/FilmCard";
import { Poster } from "@/components/Poster";
import { genreLabel, t } from "@/lib/i18n";
import { getPackage } from "@/lib/package/load";
import type { Film, Lang, Media } from "@/lib/package/types";
import { findFilm, similarTo } from "@/lib/search/engine";
import { dominantMoods, getMoodIndex } from "@/lib/search/moods";

const TYPES = ["flatrate", "free", "ads", "rent", "buy"] as const;

function count(n: number, [one, many]: readonly [string, string] | readonly string[]): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** Year, length and rating. A series shows the years it ran and its seasons. */
function facts(film: Film, lang: Lang): string[] {
  const dict = t(lang);
  const series = film.media === "tv";
  const years =
    series && film.year && film.ended && film.last_year && film.last_year !== film.year
      ? `${film.year}–${film.last_year}`
      : series && film.year && !film.ended
        ? `${film.year}–`
        : film.year;
  return [
    years ? String(years) : null,
    series && film.seasons ? count(film.seasons, dict.season) : null,
    series && film.episodes ? count(film.episodes, dict.episode) : null,
    series ? (film.ended ? dict.ended : dict.ongoing) : null,
    !series && film.runtime ? `${film.runtime} ${dict.minutes}` : null,
    film.rating > 0
      ? `★ ${film.rating.toFixed(1)} (${film.votes.toLocaleString(lang)} ${dict.votes})`
      : null,
  ].filter((fact) => fact !== null);
}

/** The page of one film or one series. */
export async function TitlePage({ lang, id, media }: { lang: Lang; id: number; media: Media }) {
  const dict = t(lang);

  const pkg = await getPackage();
  const film = findFilm(pkg, id, media);
  if (!film) notFound();

  const similar = similarTo(pkg, film.id, 12, media);
  const moodIndex = getMoodIndex(pkg);
  const row = pkg.films.indexOf(film);
  const moods =
    moodIndex && pkg.moods ? dominantMoods(moodIndex, [row]).map((m) => pkg.moods!.moods[m]) : [];
  const title = film.title[lang];

  return (
    <article className="rise">
      <Link
        href={`/${lang}`}
        className="text-sm text-muted hover:text-accent"
      >
        ← {dict.back}
      </Link>

      <div className="mt-6 grid gap-8 md:grid-cols-[280px_1fr]">
        <Poster path={film.poster} title={title} className="w-56 md:w-full" />

        <div>
          <h1 className="font-display text-4xl leading-tight sm:text-5xl">
            {title}
          </h1>
          {film.title.original !== title ? (
            <p className="mt-1 text-muted">{film.title.original}</p>
          ) : null}

          <p className="mt-4 text-sm text-muted">
            {facts(film, lang).join(" · ")}
          </p>

          <ul className="mt-4 flex flex-wrap gap-2">
            {film.genres.map((genre) => (
              <li
                key={genre}
                className="rounded-full border border-line px-3 py-1 text-xs text-muted"
              >
                {genreLabel(genre, lang)}
              </li>
            ))}
          </ul>

          {moods.length > 0 ? (
            <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
              <span className="text-muted">{dict.feelsLike}:</span>
              {moods.map((mood) => (
                <Link
                  key={mood.id}
                  href={`/${lang}/search?mood=${mood.id}`}
                  className="rounded-full bg-accent-soft px-3 py-1 text-accent transition hover:brightness-125"
                >
                  {mood.label[lang]}
                </Link>
              ))}
            </div>
          ) : null}

          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-text/90">
            {film.overview[lang]}
          </p>

          {film.directors.length > 0 || film.cast.length > 0 ? (
            <dl className="mt-6 grid max-w-2xl gap-1 text-sm">
              {film.directors.length > 0 ? (
                <div className="flex gap-2">
                  <dt className="text-muted">{media === "tv" ? dict.createdBy : dict.directedBy}</dt>
                  <dd>{film.directors.join(", ")}</dd>
                </div>
              ) : null}
              {film.cast.length > 0 ? (
                <div className="flex gap-2">
                  <dt className="text-muted">{dict.castLabel}</dt>
                  <dd>{film.cast.join(", ")}</dd>
                </div>
              ) : null}
            </dl>
          ) : null}

          <section className="mt-8">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-accent">
              {dict.whereToWatch}
            </h2>
            {film.providers_es.length === 0 ? (
              <p className="mt-2 text-sm text-muted">{dict.notAvailable}</p>
            ) : (
              <div className="mt-3 grid gap-2 text-sm">
                {TYPES.map((type) => {
                  const offers = film.providers_es.filter((p) => p.type === type);
                  if (offers.length === 0) return null;
                  return (
                    <p key={type}>
                      <span className="inline-block w-28 text-muted">{dict[type]}</span>
                      {offers.map((o) => o.name).join(", ")}
                    </p>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      </div>

      {similar.length > 0 ? (
        <section className="mt-16">
          <h2 className="font-display text-2xl">{media === "tv" ? dict.similarSeries : dict.similar}</h2>
          <ul className="mt-6 grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
            {similar.map(({ film: other }) => (
              <li key={other.id}>
                <FilmCard film={other} lang={lang} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </article>
  );
}
