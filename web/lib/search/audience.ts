import type { DataPackage, Film, Media } from "@/lib/package/types";

/** On TMDB a series gets about this many times fewer votes than a film as well known. */
const SERIES_VOTES = 5;
/** Series are rated higher than films across the board. */
const SERIES_RATING_GAP = 0.8;

/** Votes on the scale of films, so that fame can be compared between films and series. */
export function audience(film: Film): number {
  return film.media === "tv" ? film.votes * SERIES_VOTES : film.votes;
}

/** 0..1: known by many people and well rated. */
export function filmPrior(film: Film): number {
  // Squared: in a large catalogue obscure films would otherwise crowd out known ones.
  const known = Math.min(Math.log10(audience(film) + 1) / 4.3, 1) ** 2;
  const quality = film.media === "tv" ? film.quality - SERIES_RATING_GAP : film.quality;
  const rated = Math.min(Math.max((quality - 5) / 3.5, 0), 1);
  return 0.6 * known + 0.4 * rated;
}

const withSeries = new WeakMap<DataPackage, boolean>();

export function hasSeries(pkg: DataPackage): boolean {
  let found = withSeries.get(pkg);
  if (found === undefined) {
    found = pkg.films.some((film) => film.media === "tv");
    withSeries.set(pkg, found);
  }
  return found;
}

export function isMedia(value: string | undefined): value is Media {
  return value === "movie" || value === "tv";
}
