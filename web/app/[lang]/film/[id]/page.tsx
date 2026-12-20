import Link from "next/link";
import { notFound } from "next/navigation";
import { FilmCard } from "@/components/FilmCard";
import { Poster } from "@/components/Poster";
import { genreLabel, isLang, t } from "@/lib/i18n";
import { getPackage } from "@/lib/package/load";
import { findFilm, similarTo } from "@/lib/search/engine";
import { dominantMoods, getMoodIndex } from "@/lib/search/moods";

const TYPES = ["flatrate", "free", "ads", "rent", "buy"] as const;

export default async function FilmPage({
  params,
}: {
  params: Promise<{ lang: string; id: string }>;
}) {
  const { lang, id } = await params;
  if (!isLang(lang)) notFound();
  const dict = t(lang);

  const pkg = await getPackage();
  const film = findFilm(pkg, Number(id));
  if (!film) notFound();

  const similar = similarTo(pkg, film.id, 12);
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
            {[
              film.year,
              film.runtime ? `${film.runtime} ${dict.minutes}` : null,
              film.rating > 0
                ? `★ ${film.rating.toFixed(1)} (${film.votes.toLocaleString(lang)} ${dict.votes})`
                : null,
            ]
              .filter(Boolean)
              .join(" · ")}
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
                  <dt className="text-muted">{lang === "es" ? "Dirección" : "Director"}</dt>
                  <dd>{film.directors.join(", ")}</dd>
                </div>
              ) : null}
              {film.cast.length > 0 ? (
                <div className="flex gap-2">
                  <dt className="text-muted">{lang === "es" ? "Reparto" : "Cast"}</dt>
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
          <h2 className="font-display text-2xl">{dict.similar}</h2>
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
