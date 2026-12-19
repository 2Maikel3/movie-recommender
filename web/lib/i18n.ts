import type { Lang } from "./package/types";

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
      "thriller coreano de venganza",
      "animación para ver en familia",
      "ciencia ficción con detectives y lluvia",
    ],
    results: "Resultados para",
    mentioned: "Partiendo de",
    noResults: "No he encontrado nada parecido. Prueba con otras palabras o cita una película.",
    keywordsNotice: "Búsqueda por palabras: la búsqueda semántica no está activa en esta versión.",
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
      "Korean revenge thriller",
      "animation for the whole family",
      "sci-fi with detectives and rain",
    ],
    results: "Results for",
    mentioned: "Starting from",
    noResults: "I couldn't find anything close. Try other words or name a film.",
    keywordsNotice: "Keyword search: semantic search is not active in this build.",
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
