import type { DataPackage, Film, Provider } from "@/lib/package/types";
import { getMoodIndex, hasMood } from "./moods";

export type Duration = "short" | "medium" | "long";

export interface Filters {
  genres: string[];
  yearFrom?: number;
  yearTo?: number;
  duration?: Duration;
  language?: string;
  minRating?: number;
  /** Streaming platform keys (see providerKey). */
  providers: string[];
  /** Mood ids from moods.json. */
  moods: string[];
}

export const EMPTY_FILTERS: Filters = { genres: [], providers: [], moods: [] };

const DURATIONS: Record<Duration, [number, number]> = {
  short: [0, 95],
  medium: [95, 125],
  long: [125, Infinity],
};

/** A rating only counts once enough people voted. */
const MIN_VOTES_FOR_RATING = 50;
export const STREAMING: Provider["type"][] = ["flatrate", "free", "ads"];
const MAX_VALUES = 20;

/** "Netflix Standard with Ads" and "Netflix" are the same platform for a viewer. */
export function providerKey(name: string): string {
  return name
    .trim()
    .replace(/\s+(standard\s+)?with ads$/i, "")
    .replace(/\s+amazon channel$/i, "")
    .replace(/\s+ficci[oó]n total$/i, "")
    .replace(/^sky showtime$/i, "SkyShowtime")
    .trim();
}

type Params = Record<string, string | string[] | undefined> | URLSearchParams;

function all(params: Params, key: string): string[] {
  const raw =
    params instanceof URLSearchParams ? params.getAll(key) : ([] as string[]).concat(params[key] ?? []);
  return raw
    .flatMap((value) => value.split(","))
    .map((value) => value.trim().slice(0, 60))
    .filter(Boolean)
    .slice(0, MAX_VALUES);
}

function int(params: Params, key: string, min: number, max: number): number | undefined {
  const value = Number.parseInt(all(params, key)[0] ?? "", 10);
  return Number.isFinite(value) && value >= min && value <= max ? value : undefined;
}

function float(params: Params, key: string, min: number, max: number): number | undefined {
  const value = Number.parseFloat(all(params, key)[0] ?? "");
  return Number.isFinite(value) && value >= min && value <= max ? value : undefined;
}

/** Reads filters from a URL: g, from, to, dur, ol, rating, p, mood. */
export function parseFilters(params: Params): Filters {
  const duration = all(params, "dur")[0];
  return {
    genres: all(params, "g"),
    yearFrom: int(params, "from", 1800, 2100),
    yearTo: int(params, "to", 1800, 2100),
    duration: duration && duration in DURATIONS ? (duration as Duration) : undefined,
    language: all(params, "ol")[0]?.toLowerCase(),
    minRating: float(params, "rating", 0, 10),
    providers: all(params, "p"),
    moods: all(params, "mood"),
  };
}

export function hasFilters(filters: Filters): boolean {
  return (
    filters.genres.length > 0 ||
    filters.yearFrom !== undefined ||
    filters.yearTo !== undefined ||
    filters.duration !== undefined ||
    filters.language !== undefined ||
    filters.minRating !== undefined ||
    filters.providers.length > 0 ||
    filters.moods.length > 0
  );
}

/** Returns a predicate over film rows, built once per request. */
export function filterPredicate(
  pkg: DataPackage,
  filters: Filters,
): (row: number) => boolean {
  if (!hasFilters(filters)) return () => true;

  const genres = new Set(filters.genres);
  const providers = new Set(filters.providers);
  const moodIndex = getMoodIndex(pkg);
  const moods = moodIndex
    ? filters.moods.map((id) => moodIndex.ids.indexOf(id)).filter((m) => m >= 0)
    : [];
  const range = filters.duration ? DURATIONS[filters.duration] : undefined;

  return (row) => {
    const film: Film = pkg.films[row];
    if (genres.size > 0 && !film.genres.some((g) => genres.has(g))) return false;
    if (filters.yearFrom !== undefined && (film.year ?? -Infinity) < filters.yearFrom) return false;
    if (filters.yearTo !== undefined && (film.year ?? Infinity) > filters.yearTo) return false;
    if (range && (!film.runtime || film.runtime < range[0] || film.runtime >= range[1])) return false;
    if (filters.language && film.language !== filters.language) return false;
    if (
      filters.minRating !== undefined &&
      (film.rating < filters.minRating || film.votes < MIN_VOTES_FOR_RATING)
    ) {
      return false;
    }
    if (
      providers.size > 0 &&
      !film.providers_es.some(
        (p) => STREAMING.includes(p.type) && providers.has(providerKey(p.name)),
      )
    ) {
      return false;
    }
    if (moodIndex && moods.some((m) => !hasMood(moodIndex, row, m))) return false;
    return true;
  };
}

export interface FilterOptions {
  genres: string[];
  languages: string[];
  providers: string[];
  moods: { id: string; label: { es: string; en: string } }[];
  decades: number[];
}

const options = new WeakMap<DataPackage, FilterOptions>();

function byFrequency(values: string[], limit: number): string[] {
  const counts = new Map<string, number>();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([value]) => value);
}

/** The values worth offering in the filter panel, most common first. */
export function filterOptions(pkg: DataPackage): FilterOptions {
  const cached = options.get(pkg);
  if (cached) return cached;

  const years = pkg.films.map((f) => f.year).filter((y): y is number => y !== null);
  const first = Math.floor(Math.min(...years) / 10) * 10;
  const last = Math.floor(Math.max(...years) / 10) * 10;
  const decades: number[] = [];
  for (let decade = last; decade >= first; decade -= 10) decades.push(decade);

  const result: FilterOptions = {
    genres: byFrequency(pkg.films.flatMap((f) => f.genres), 30),
    languages: byFrequency(
      pkg.films.map((f) => f.language).filter((l): l is string => Boolean(l)),
      16,
    ),
    providers: byFrequency(
      pkg.films.flatMap((f) => [
        ...new Set(
          f.providers_es.filter((p) => STREAMING.includes(p.type)).map((p) => providerKey(p.name)),
        ),
      ]),
      14,
    ),
    moods: (pkg.moods?.moods ?? []).map(({ id, label }) => ({ id, label })),
    decades,
  };
  options.set(pkg, result);
  return result;
}
