import type { Lang } from "./package/types";
import type { Constraint } from "./search/understand";

export const LANGS: Lang[] = ["es", "en"];

export function isLang(value: string): value is Lang {
  return (LANGS as string[]).includes(value);
}

export function pickLang(acceptLanguage: string | null): Lang {
  const first = (acceptLanguage ?? "").toLowerCase();
  const es = first.indexOf("es");
  const en = first.indexOf("en");
  if (es === -1) return "en";
  return en !== -1 && en < es ? "en" : "es";
}

const dictionary = {
  es: {
    tagline: "Dime qué te apetece ver.",
    sub: "Describe una película, cita las que te gustan o mezcla varias. Entiendo lo que quieres decir, no solo las palabras.",
    placeholder: "Algo como Dune con aire de Blade Runner…",
    search: "Buscar",
    tryThese: "Prueba con",
    examples: [
      "parecida a Interstellar pero más intimista",
      "algo que me haga sentir como Shutter Island",
      "thriller angustioso con giro final",
      "animación para ver en familia",
      "ciencia ficción con detectives y lluvia",
    ],
    results: "Resultados para",
    mentioned: "Partiendo de",
    noResults: "No he encontrado nada parecido. Prueba con otras palabras o cita una película.",
    keywordsNotice: "Búsqueda por palabras: la búsqueda semántica no está activa en esta versión.",
    understood: "He entendido",
    not: "sin",
    correctedTo: "Mostrando resultados para",
    feelingOf: "Buscando la sensación de",
    moodsFound: "Sensaciones",
    feelsLike: "Cómo se siente",
    filters: "Filtros",
    apply: "Aplicar",
    clear: "Quitar filtros",
    any: "Cualquiera",
    mood: "Sensación",
    genre: "Género",
    decadeFrom: "Desde",
    decadeTo: "Hasta",
    duration: "Duración",
    durations: { short: "< 95 min", medium: "95–125 min", long: "> 125 min" },
    originalLanguage: "Idioma original",
    minRating: "Nota mínima",
    platform: "Disponible en (España)",
    browseTitle: "Las mejores con estos filtros",
    similar: "Películas parecidas",
    whereToWatch: "Dónde verla en España",
    notAvailable: "No hay datos de plataformas en España.",
    flatrate: "Suscripción",
    free: "Gratis",
    ads: "Con anuncios",
    rent: "Alquiler",
    buy: "Compra",
    minutes: "min",
    votes: "votos",
    back: "Volver",
    attribution:
      "Datos e imágenes de TMDB. Este producto usa la API de TMDB pero no está avalado ni certificado por TMDB.",
    notFound: "No encuentro esa película.",
    language: "English",
  },
  en: {
    tagline: "Tell me what you feel like watching.",
    sub: "Describe a film, name the ones you love, or mix several. I understand what you mean, not just the words.",
    placeholder: "Something like Dune with Blade Runner vibes…",
    search: "Search",
    tryThese: "Try",
    examples: [
      "like Interstellar but more intimate",
      "something that feels like Shutter Island",
      "distressing thriller with a plot twist",
      "animation for the whole family",
      "sci-fi with detectives and rain",
    ],
    results: "Results for",
    mentioned: "Starting from",
    noResults: "I couldn't find anything close. Try other words or name a film.",
    keywordsNotice: "Keyword search: semantic search is not active in this build.",
    understood: "Understood as",
    not: "not",
    correctedTo: "Showing results for",
    feelingOf: "Looking for the feeling of",
    moodsFound: "Moods",
    feelsLike: "How it feels",
    filters: "Filters",
    apply: "Apply",
    clear: "Clear filters",
    any: "Any",
    mood: "Mood",
    genre: "Genre",
    decadeFrom: "From",
    decadeTo: "To",
    duration: "Length",
    durations: { short: "< 95 min", medium: "95–125 min", long: "> 125 min" },
    originalLanguage: "Original language",
    minRating: "Minimum rating",
    platform: "Streaming in Spain",
    browseTitle: "Top films for these filters",
    similar: "Similar films",
    whereToWatch: "Where to watch in Spain",
    notAvailable: "No streaming data for Spain.",
    flatrate: "Subscription",
    free: "Free",
    ads: "With ads",
    rent: "Rent",
    buy: "Buy",
    minutes: "min",
    votes: "votes",
    back: "Back",
    attribution:
      "Data and images from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.",
    notFound: "I can't find that film.",
    language: "Español",
  },
} as const;

export type Dictionary = (typeof dictionary)[Lang];

export function t(lang: Lang): Dictionary {
  return dictionary[lang];
}

const GENRES_ES: Record<string, string> = {
  Action: "Acción",
  Adventure: "Aventura",
  Animation: "Animación",
  Comedy: "Comedia",
  Crime: "Crimen",
  Documentary: "Documental",
  Drama: "Drama",
  Family: "Familia",
  Fantasy: "Fantasía",
  History: "Historia",
  Horror: "Terror",
  Music: "Música",
  Mystery: "Misterio",
  Romance: "Romance",
  "Science Fiction": "Ciencia ficción",
  "TV Movie": "Película de TV",
  Thriller: "Suspense",
  War: "Bélica",
  Western: "Western",
};

/** TMDB genres come in English; the catalogue keeps them as filter keys. */
export function genreLabel(genre: string, lang: Lang): string {
  return lang === "es" ? (GENRES_ES[genre] ?? genre) : genre;
}

export function languageLabel(code: string, lang: Lang): string {
  try {
    const name = new Intl.DisplayNames([lang], { type: "language" }).of(code);
    return name ? name.charAt(0).toUpperCase() + name.slice(1) : code;
  } catch {
    return code;
  }
}

/** One thing read from the query, in words: "Terror", "1990–1999", "sin Comedia". */
export function constraintLabel(
  { kind, value, not }: Pick<Constraint, "kind" | "value" | "not">,
  lang: Lang,
): string {
  let label = value;
  if (kind === "genre") label = genreLabel(value, lang);
  if (kind === "language") label = languageLabel(value, lang);
  if (kind === "duration") label = `${value.replace(/([<>])/, "$1 ")} min`;
  if (kind === "years") {
    const [from, to] = value.split("-");
    if (from === to) label = from;
    else if (from === "1800") label = `≤ ${to}`;
    else if (Number(to) > new Date().getFullYear()) label = `≥ ${from}`;
    else label = `${from}–${to}`;
  }
  return not ? `${dictionary[lang].not} ${label}` : label;
}
