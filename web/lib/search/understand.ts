import type { DataPackage, Film, Media, TextIndex } from "@/lib/package/types";
import { audience, hasSeries } from "./audience";
import { buildCatalogue, type Catalogue } from "./catalogue";
import { providerKey, STREAMING } from "./filters";
import { documentFrequency, getTextIndex } from "./lexical";
import { editDistance, isFiller, normalise, stem } from "./text";

/** Something the query asks for in plain words, checked against each film's data. */
export interface Constraint {
  kind: "genre" | "years" | "language" | "duration" | "provider" | "person" | "word";
  /** Genre name, language code, provider or person name; "1990-1999" for years. */
  value: string;
  /** The query asked for the opposite ("que no sea de terror"). */
  not?: boolean;
  test: (film: Film) => boolean;
}

export interface Understanding {
  /** The whole query is a film title: rows with that title, best known first. */
  exact: number[];
  /** Films used as a reference ("como Dune"). */
  seeds: number[];
  constraints: Constraint[];
  /** Remaining normalised words, in order, including fillers. */
  rest: string[];
  /** Remaining words that carry meaning. */
  content: string[];
  /** Words the query rules out ("sin violencia"); also listed as constraints. */
  avoid: string[];
  /** "las mejores…": lean harder on ratings. */
  best: boolean;
  /** The query as understood, when a typo was fixed. */
  corrected: string | null;
  /** The query asked for one kind ("series de terror"). */
  media: Media | null;
}

interface Token {
  text: string;
  /** Written with a capital letter, which often marks a name. */
  capital: boolean;
  used: boolean;
}

/** Rarer words are too likely to be typos themselves. */
const MIN_TERM_FILMS = 20;
const MAX_TITLE_TOKENS = 8;
const MAX_NAME_TOKENS = 4;
/** Plots that use a surname as an ordinary word before it stops being only a name. */
const MIN_COMMON_USES = 10;

// Each entry is a list of normalised phrases. "*" matches any ending.
const GENRES: [string, string[]][] = [
  ["Science Fiction", ["ciencia ficcion", "sci fi", "scifi", "science fiction"]],
  ["Horror", ["terror", "horror", "de miedo", "scary", "terrorific*"]],
  ["Comedy", ["comedia*", "comed*", "comic*", "funny"]],
  ["Romance", ["romantic*", "romance*", "de amor", "love story"]],
  ["Thriller", ["thriller*", "suspense", "de intriga"]],
  ["Action", ["accion", "action"]],
  ["Adventure", ["aventura*", "adventure*"]],
  ["Animation", ["animacion", "animad*", "animation", "dibujos", "anime"]],
  ["Drama", ["drama*"]],
  ["Documentary", ["documental*", "documentar*"]],
  ["Western", ["western*", "del oeste", "vaqueros", "spaghetti western"]],
  ["Mystery", ["misterio", "mystery"]],
  ["Crime", ["policiac*", "crimen", "crime", "cine negro"]],
  ["Fantasy", ["fantasia", "fantastic*", "fantasy"]],
  ["War", ["belic*", "de guerra", "war movie", "war film"]],
  ["Music", ["musical*", "de musica"]],
  ["Reality", ["reality", "realities", "reality show", "telerrealidad"]],
  ["Soap", ["telenovela*", "soap opera"]],
  ["History", ["historic*", "de epoca", "period drama"]],
  ["Family", ["en familia", "familiar", "familiares", "para ninos", "para toda la familia", "infantil*", "for kids", "for children", "con mis hijos", "con los ninos", "with my kids", "family movie", "family film", "for the family", "for the whole family"]],
];

const LANGUAGES: [string, string[]][] = [
  ["ja", ["japon", "japones*", "japanese", "anime"]],
  ["ko", ["corea", "corean*", "korean*"]],
  ["fr", ["frances*", "french"]],
  ["es", ["espanol*", "spanish", "argentin*", "mexican*", "chilen*", "colombian*"]],
  ["it", ["italian*"]],
  ["de", ["aleman*", "german"]],
  ["zh", ["chin*", "chinese"]],
  ["hi", ["bollywood", "indias", "hindi"]],
  ["ru", ["rusa", "rusas", "ruso", "russian"]],
  ["pt", ["portugues*", "brasilen*", "brazilian"]],
  ["sv", ["sueca", "suecas", "sueco", "swedish"]],
  ["da", ["danesa", "danesas", "danes", "danish"]],
  ["no", ["noruega", "noruegas", "noruego", "norwegian"]],
  ["tr", ["turca", "turcas", "turco", "turkish"]],
];

/** Words that only series answer. "Serie" alone is also part of "asesino en serie". */
const SERIES_PHRASES = ["series", "serie", "miniserie", "miniseries", "tv series", "tv show", "tv shows"];
const MOVIE_PHRASES = ["peliculas", "pelicula", "pelis", "peli", "movies", "movie", "films", "film"];
/** "asesino en serie", "asesinos en serie", "crimenes en serie". */
const SERIAL = /^(en|de)$/;

/** Which kind the query asks for, when it names just one of them. */
function findMedia(tokens: Token[]): Media | null {
  let series = false;
  let movies = false;
  tokens.forEach((token, i) => {
    if (token.used) return;
    const serial = token.text === "serie" && SERIAL.test(tokens[i - 1]?.text ?? "");
    if (SERIES_PHRASES.includes(token.text) && !serial) {
      series = true;
      token.used = true;
      // "tv show": the first word says nothing on its own.
      if (tokens[i - 1]?.text === "tv") tokens[i - 1].used = true;
    } else if (MOVIE_PHRASES.includes(token.text)) {
      movies = true;
    }
  });
  return series === movies ? null : series ? "tv" : "movie";
}

/** Films in Chinese are tagged zh or cn (Cantonese) by TMDB. */
const SAME_LANGUAGE: Record<string, string[]> = { zh: ["zh", "cn"] };

const PROVIDERS: [string, string[]][] = [
  ["Netflix", ["netflix"]],
  ["HBO Max", ["hbo max", "hbo"]],
  ["Disney Plus", ["disney plus", "en disney", "on disney"]],
  ["Amazon Prime Video", ["amazon prime video", "prime video", "amazon prime", "en prime", "en amazon", "on prime"]],
  ["Filmin", ["filmin"]],
  ["Movistar Plus+", ["movistar plus", "movistar"]],
  ["SkyShowtime", ["skyshowtime", "sky showtime"]],
  ["Apple TV", ["apple tv"]],
];

/** Who or when it is for: says nothing about the film. */
const CONTEXT = [
  "con mis padres", "con mi padre", "con mi madre", "con amigos", "con mis amigos", "con amigas",
  "con mi pareja", "con mi novia", "con mi novio", "con mi mujer", "con mi marido", "fin de semana",
  "with friends", "with my friends", "with my parents", "with my girlfriend", "with my boyfriend",
];

/** A capital letter alone makes a title only when the film is known. */
const MIN_NAMED_VOTES = 500;

const NEGATIONS = ["sin ser", "no sea", "no sean", "nada de", "sin", "not", "no", "without"];
const BEST = new Set(["mejor", "mejores", "best", "top", "imprescindibles", "greatest"]);

/** Words that announce a reference film right before it. */
const BEFORE_TITLE = new Set(
  (
    "como parecida parecidas parecido parecidos similar similares similary tipo estilo rollo like likes " +
    "vibe vibes ambientacion ambiente atmosfera aire tono onda mezcla mezclar cruce entre between mix meets " +
    "recuerde recuerda gusto gustado encanto loved liked enjoyed resembles"
  ).split(" "),
);
const LINKS = new Set("a al de del la el las los lo the of que me y e o u and or con with sentir hizo hacen hace feel feels ver visto".split(" "));
const AFTER_TITLE = new Set("pero but vibes vibe meets style".split(" "));
/** Words before a surname that is on its own: "de Tarantino", "con DiCaprio". */
const BEFORE_NAME = new Set("de con by with from director directora actor actriz starring dirigida protagonizada".split(" "));

const catalogues = new WeakMap<DataPackage, Catalogue>();

export function getCatalogue(pkg: DataPackage): Catalogue {
  let catalogue = catalogues.get(pkg);
  if (!catalogue) {
    catalogue = buildCatalogue(pkg);
    catalogues.set(pkg, catalogue);
  }
  return catalogue;
}

function tokensOf(query: string): Token[] {
  return query.split(/\s+/).flatMap((word) =>
    normalise(word)
      .split(" ")
      .filter(Boolean)
      .map((text) => ({ text, capital: /^\p{Lu}/u.test(word.replace(/^[^\p{L}\d]+/u, "")), used: false })),
  );
}

/** Fixes words that appear nowhere in the catalogue, preferring famous titles and names. */
function correct(pkg: DataPackage, catalogue: Catalogue, tokens: Token[]): boolean {
  const index = getTextIndex(pkg);
  let changed = false;

  for (const token of tokens) {
    const { text } = token;
    if (SERIES_PHRASES.includes(text)) continue;
    if (text.length < 4 || /\d/.test(text) || isFiller(text)) continue;
    if (catalogue.words.has(text) || KNOWN.some((p) => matchesWord(p, text))) continue;
    const seen = documentFrequency(index, stem(text));
    // Rare but real words stay, unless a very famous name is almost identical.
    const minVotes = seen === 0 ? 200 : 5000;
    if (seen > 3) continue;
    const limit = text.length >= 8 ? 2 : 1;

    let best: string | null = null;
    let bestDistance = limit + 1;
    let bestVotes = 0;
    for (const [word, votes] of catalogue.words) {
      if (votes < minVotes || word[0] !== text[0] || Math.abs(word.length - text.length) > limit) continue;
      const distance = editDistance(text, word, limit);
      if (distance > limit) continue;
      if (distance < bestDistance || (distance === bestDistance && votes > bestVotes)) {
        [best, bestDistance, bestVotes] = [word, distance, votes];
      }
    }
    if (!best && seen === 0) best = closestTerm(index, stem(text), limit);
    if (best) {
      token.text = best;
      changed = true;
    }
  }
  return changed;
}

/** The most used word of the plots and keywords that is almost the same ("ciberpunk"). */
function closestTerm(index: TextIndex, wanted: string, limit: number): string | null {
  let best: string | null = null;
  let bestDistance = limit + 1;
  let bestFilms = MIN_TERM_FILMS - 1;
  for (const term of index.terms.keys()) {
    if (term[0] !== wanted[0] || Math.abs(term.length - wanted.length) > limit) continue;
    const films = documentFrequency(index, term);
    if (films < MIN_TERM_FILMS) continue;
    const distance = editDistance(wanted, term, limit);
    if (distance > limit) continue;
    if (distance < bestDistance || (distance === bestDistance && films > bestFilms)) {
      [best, bestDistance, bestFilms] = [term, distance, films];
    }
  }
  return best;
}

function matchesWord(pattern: string, word: string): boolean {
  return pattern.endsWith("*") ? word.startsWith(pattern.slice(0, -1)) : word === pattern;
}

const KNOWN = [...GENRES, ...LANGUAGES, ...PROVIDERS].flatMap(([, phrases]) =>
  phrases.flatMap((phrase) => phrase.split(" ")),
);

/** Finds a phrase among unused tokens; returns its range. */
function findPhrase(tokens: Token[], phrase: string): [number, number] | null {
  const words = phrase.split(" ");
  for (let start = 0; start + words.length <= tokens.length; start++) {
    if (words.every((w, k) => !tokens[start + k].used && matchesWord(w, tokens[start + k].text))) {
      return [start, start + words.length];
    }
  }
  return null;
}

/** Takes a leading negation too, if there is one. */
function consume(tokens: Token[], [start, end]: [number, number]): boolean {
  for (let i = start; i < end; i++) tokens[i].used = true;
  let before = start - 1;
  while (before >= 0 && ["de", "un", "una", "a"].includes(tokens[before].text)) before--;
  for (const negation of NEGATIONS) {
    const words = negation.split(" ");
    const from = before - words.length + 1;
    if (from >= 0 && words.every((w, k) => tokens[from + k].text === w && !tokens[from + k].used)) {
      for (let i = from; i < start; i++) tokens[i].used = true;
      return true;
    }
  }
  return false;
}

function isReference(tokens: Token[], start: number, end: number, seedEnds: Set<number>): boolean {
  if (end < tokens.length && AFTER_TITLE.has(tokens[end].text)) return true;
  let at = start - 1;
  // Skip "a", "la", "lo que me hizo sentir"… up to the word that announces the title.
  while (at >= 0 && !BEFORE_TITLE.has(tokens[at].text) && LINKS.has(tokens[at].text)) {
    if (seedEnds.has(at)) return true;
    at--;
  }
  if (at >= 0 && (BEFORE_TITLE.has(tokens[at].text) || seedEnds.has(at + 1))) return true;
  return false;
}

function findSeeds(
  pkg: DataPackage,
  tokens: Token[],
  catalogue: Catalogue,
  within: (row: number) => boolean,
): number[] {
  const seeds: number[] = [];
  const ends = new Set<number>();
  // Left to right, so that "Dune y Blade Runner" accepts the second title after the first.
  for (let start = 0; start < tokens.length; start++) {
    for (let size = Math.min(MAX_TITLE_TOKENS, tokens.length - start); size >= 1; size--) {
      const span = tokens.slice(start, start + size);
      const phrase = span.map((t) => t.text).join(" ");
      if (span.some((t) => t.used) || span.every((t) => isFiller(t.text))) continue;
      const rows = catalogue.titles.get(phrase)?.filter(within);
      if (!rows?.length) continue;
      const named =
        start > 0 &&
        audience(pkg.films[rows[0]]) >= MIN_NAMED_VOTES &&
        span.every((t) => t.capital || isFiller(t.text));
      if (!named && !isReference(tokens, start, start + size, ends)) continue;
      // "comedia tipo drama": a genre word is only a title when written as a name.
      if (!named && size === 1 && KNOWN.some((p) => matchesWord(p, phrase))) continue;
      seeds.push(rows[0]);
      for (const t of span) t.used = true;
      ends.add(start + size);
      start += size - 1;
      break;
    }
  }
  // "Dune y Blade Runner": what comes before a title and a link is a title too.
  for (let i = 1; i < tokens.length - 1; i++) {
    if (!/^(y|e|and|or|o)$/.test(tokens[i].text) || !tokens[i + 1].used || tokens[i - 1].used) continue;
    for (let start = Math.max(0, i - MAX_TITLE_TOKENS); start < i; start++) {
      const span = tokens.slice(start, i);
      const rows = catalogue.titles.get(span.map((t) => t.text).join(" "))?.filter(within);
      if (!rows?.length || span.some((t) => t.used) || span.every((t) => isFiller(t.text))) continue;
      seeds.unshift(rows[0]);
      for (const t of span) t.used = true;
      break;
    }
  }
  return [...new Set(seeds)];
}

/** "sin violencia", "nada de sangre": words to stay away from. */
function findAvoided(tokens: Token[]): string[] {
  const avoid: string[] = [];
  for (let i = 0; i < tokens.length; i++) {
    if (tokens[i].used || !/^(sin|without|no|nada)$/.test(tokens[i].text)) continue;
    let at = i + 1;
    while (at < tokens.length && /^(de|tanta|tanto|mucha|mucho|too|much|any|sea|sean)$/.test(tokens[at].text)) at++;
    const word = tokens[at];
    // "sin saberlo", "sin parar": an action of the plot, not something to avoid.
    if (word && /[aei]r(l[aeo]s?|se)?$/.test(word.text)) continue;
    if (!word || word.used || word.text.length < 4 || isFiller(word.text)) continue;
    for (let k = i; k <= at; k++) tokens[k].used = true;
    avoid.push(word.text);
  }
  return avoid;
}

/** Plots write names with a capital letter, so a word they often write without one is not just a name. */
function isCommonWord(films: Film[], word: string): boolean {
  const pattern = new RegExp(`(?<![\\p{L}\\d])${word}(?![\\p{L}\\d])`, "u");
  let uses = 0;
  for (const { overview } of films) {
    if (Object.values(overview).some((text) => pattern.test(text)) && ++uses >= MIN_COMMON_USES) return true;
  }
  return false;
}

/** Full names ("Woody Allen") or, on a second pass, well-known surnames ("de Nolan"). */
function findPeople(
  tokens: Token[],
  catalogue: Catalogue,
  films: Film[],
  rare: ((word: string) => boolean) | null,
): Constraint[] {
  const found: Constraint[] = [];
  const add = (key: string, name: string, span: Token[]) => {
    for (const t of span) t.used = true;
    const theirs = catalogue.people.get(key)!.films;
    found.push({ kind: "person", value: name, test: (film) => theirs.has(film) });
  };

  for (let start = 0; start < tokens.length; start++) {
    for (let size = Math.min(MAX_NAME_TOKENS, tokens.length - start); size >= 1; size--) {
      const span = tokens.slice(start, start + size);
      if (span.some((t) => t.used)) continue;
      const key = span.map((t) => t.text).join(" ");
      if (size > 1) {
        const person = catalogue.people.get(key);
        if (person && !catalogue.titles.has(key)) {
          add(key, person.name, span);
          break;
        }
        continue;
      }
      if (!rare) continue;
      const surname = catalogue.surnames.get(key);
      if (!surname || isFiller(key) || !rare(key)) continue;
      const announced = start > 0 && BEFORE_NAME.has(tokens[start - 1].text);
      const alone = tokens.every((t, i) => i === start || t.used || isFiller(t.text));
      // "bandas de rock" is not about Chris Rock, but "pelis de Rock" is.
      const written = start > 0 && span[0].capital;
      if (!written && isCommonWord(films, key)) continue;
      if (announced || alone) add(surname, catalogue.people.get(surname)!.name, span);
    }
  }
  return found;
}

function findYears(tokens: Token[]): Constraint | null {
  const make = (from: number, to: number): Constraint => ({
    kind: "years",
    value: `${from}-${to}`,
    test: (film) => film.year !== null && film.year >= from && film.year <= to,
  });
  const thisYear = new Date().getFullYear();

  for (let i = 0; i < tokens.length; i++) {
    const { text, used } = tokens[i];
    if (used) continue;
    const before = tokens[i - 1]?.text ?? "";
    const take = (from: number) => {
      for (let k = from; k <= i; k++) tokens[k].used = true;
    };

    const decade = /^(19|20)?(\d0)s?$/.exec(text);
    const marked = /s$/.test(text) || ["los", "anos", "decada", "the"].includes(before);
    if (decade && marked) {
      const short = Number(decade[2]);
      const start = decade[1] ? Number(decade[1] + decade[2]) : short >= 30 ? 1900 + short : 2000 + short;
      take(marked && !/s$/.test(text) ? i - 1 : i);
      return make(start, start + 9);
    }

    if (/^(19|20)\d\d$/.test(text) && Number(text) <= thisYear + 2) {
      const year = Number(text);
      const two = `${tokens[i - 2]?.text ?? ""} ${before}`;
      if (["antes de"].includes(two) || before === "before") {
        take(before === "before" ? i - 1 : i - 2);
        return make(1800, year - 1);
      }
      if (["despues de", "partir de"].includes(two) || ["desde", "after", "since"].includes(before)) {
        take(["desde", "after", "since"].includes(before) ? i - 1 : i - 2);
        return make(before === "after" || two === "despues de" ? year + 1 : year, thisYear + 2);
      }
      if (tokens[i + 1]?.text === "en" && tokens[i + 2]?.text === "adelante") {
        tokens[i + 1].used = tokens[i + 2].used = true;
        take(i);
        return make(year, thisYear + 2);
      }
      if (["de", "del", "from", "in", "en"].includes(before) || i === tokens.length - 1) {
        take(i);
        return make(year, year);
      }
    }

    // "antigua roma", "new york": the word describes the next one, not the film.
    const next = tokens[i + 1];
    if (next && !next.used && !isFiller(next.text)) continue;
    if (/^(reciente|recientes|modernas|moderna|actuales|recent|new)$/.test(text)) {
      take(i);
      return make(thisYear - 5, thisYear + 2);
    }
    if (/^(clasica|clasicas|clasico|clasicos|antigua|antiguas|classic|classics|old)$/.test(text)) {
      take(i);
      return make(1800, 1979);
    }
  }
  return null;
}

function findDuration(tokens: Token[]): Constraint | null {
  const make = (value: string, test: (minutes: number) => boolean): Constraint => ({
    kind: "duration",
    value,
    // The runtime of a series is that of one episode.
    test: (film) => film.media !== "tv" && !!film.runtime && test(film.runtime),
  });

  for (const phrase of ["menos de", "under", "less than", "maximo"]) {
    const found = findPhrase(tokens, phrase);
    if (!found) continue;
    const [start, end] = found;
    const amount = Number(tokens[end]?.text ?? NaN) || (/^(dos|two)$/.test(tokens[end]?.text ?? "") ? 2 : NaN);
    const unit = tokens[end + 1]?.text ?? "";
    const minutes = /^h/.test(unit) ? amount * 60 : /^min/.test(unit) ? amount : NaN;
    if (!Number.isFinite(minutes)) continue;
    for (let i = start; i <= end + 1; i++) tokens[i].used = true;
    return make(`<${minutes}`, (m) => m > 40 && m < minutes);
  }
  for (const token of tokens) {
    if (token.used) continue;
    if (/^(corta|cortas|cortita|short)$/.test(token.text)) {
      token.used = true;
      return make("<95", (m) => m > 40 && m <= 95);
    }
    if (/^(larga|largas)$/.test(token.text)) {
      token.used = true;
      return make(">140", (m) => m >= 140);
    }
  }
  return null;
}

/**
 * Reads a query with rules and lookups only: no model, no network. `tab` is the kind the
 * user chose to search, if any.
 */
export function understand(pkg: DataPackage, query: string, tab: Media | null = null): Understanding {
  const catalogue = getCatalogue(pkg);
  const index = getTextIndex(pkg);
  const tokens = tokensOf(query);
  const none: Understanding = {
    exact: [],
    seeds: [],
    constraints: [],
    rest: [],
    content: [],
    avoid: [],
    best: false,
    corrected: null,
    media: null,
  };
  if (tokens.length === 0) return none;

  const fixed = correct(pkg, catalogue, tokens);
  const joined = tokens.map((t) => t.text).join(" ");
  const corrected = fixed ? joined : null;

  // Only worth reading when there are series to tell apart from films.
  const asked = hasSeries(pkg) ? findMedia(tokens.map((t) => ({ ...t }))) : null;

  // "la pelicula Matrix" is a title as well; "terror" alone is a genre, not the film.
  const trimmed = tokens.map((t) => t.text);
  while (trimmed.length > 1 && /^(pelicula|peliculas|peli|movie|film|serie|series|miniserie|ver)$/.test(trimmed[0])) trimmed.shift();
  const exact = catalogue.titles.get(joined) ?? catalogue.titles.get(trimmed.join(" ")) ?? [];
  const isGenre = [...GENRES, ...LANGUAGES].some(([, phrases]) =>
    phrases.some((phrase) => {
      const range = findPhrase(tokens, phrase);
      return range !== null && tokens.every((t, i) => (i >= range[0] && i < range[1]) || isFiller(t.text));
    }),
  );
  if (exact.length > 0 && !isGenre) return { ...none, exact, corrected, media: asked };

  // "como la serie Dark": the word names the kind of the reference, not of the results.
  const referenced = new Set<number>();
  tokens.forEach((t, i) => {
    if (i > 0 && /^(la|the)$/.test(tokens[i - 1].text) && SERIES_PHRASES.includes(t.text)) referenced.add(i);
  });
  for (const i of referenced) tokens[i].used = true;
  const media = hasSeries(pkg) ? findMedia(tokens) : null;
  for (const i of referenced) tokens[i].used = false;
  const wanted = tab ?? media;
  const kindOf = (kind: Media | null) => (row: number) => !kind || pkg.films[row].media === kind;

  const best = tokens.some((t) => BEST.has(t.text));
  for (const phrase of CONTEXT) {
    const range = findPhrase(tokens, phrase);
    if (range) consume(tokens, range);
  }
  const constraints: Constraint[] = findPeople(tokens, catalogue, pkg.films, null);
  // A reference can be of the other kind: "series como Alien".
  const seeds = findSeeds(pkg, tokens, catalogue, kindOf(null));
  // Between a film and a series with the same title, prefer the kind being looked for.
  for (let n = 0; n < seeds.length; n++) {
    const film = pkg.films[seeds[n]];
    if (!wanted || film.media === wanted) continue;
    const titles = [...new Set(Object.values(film.title).map(normalise))];
    const same = titles.flatMap((title) => catalogue.titles.get(title) ?? []).find(kindOf(wanted));
    if (same !== undefined && audience(pkg.films[same]) >= audience(film) / 10) seeds[n] = same;
  }

  for (const [name, phrases] of PROVIDERS) {
    const range = phrases.map((p) => findPhrase(tokens, p)).find((r) => r !== null);
    if (!range) continue;
    consume(tokens, range);
    constraints.push({
      kind: "provider",
      value: name,
      test: (film) =>
        film.providers_es.some((p) => STREAMING.includes(p.type) && providerKey(p.name) === name),
    });
  }

  // People before genres and languages: "Woody Allen", "Emma Stone".
  const limit = Math.max(20, pkg.films.length * 0.02);
  constraints.push(...findPeople(tokens, catalogue, pkg.films, (word) => documentFrequency(index, stem(word)) < limit));

  const read = (kind: "genre" | "language", table: [string, string[]][]) => {
    for (const [value, phrases] of table) {
      for (const phrase of phrases) {
        // "anime" is both a genre and a language, so look at used tokens as well.
        const shared = phrase === "anime" ? tokens.findIndex((t) => t.text === "anime") : -1;
        const range = shared >= 0 ? ([shared, shared + 1] as [number, number]) : findPhrase(tokens, phrase);
        if (!range) continue;
        const not = consume(tokens, range);
        const languages = SAME_LANGUAGE[value] ?? [value];
        constraints.push({
          kind,
          value,
          ...(not ? { not } : {}),
          test:
            kind === "genre"
              ? (film) => film.genres.includes(value) !== not
              : (film) => languages.includes(film.language ?? "") !== not,
        });
        break;
      }
    }
  };
  read("genre", GENRES);
  read("language", LANGUAGES);

  const years = findYears(tokens);
  if (years) constraints.push(years);
  const duration = findDuration(tokens);
  if (duration) constraints.push(duration);

  const avoid = findAvoided(tokens);
  for (const word of avoid) {
    // Checked by the engine against the index and the moods, not film by film.
    constraints.push({ kind: "word", value: word, not: true, test: () => true });
  }

  const rest = tokens.filter((t) => !t.used).map((t) => t.text);
  return {
    exact: [],
    seeds,
    constraints,
    rest,
    content: rest.filter((t) => (t.length > 1 || /\d/.test(t)) && !isFiller(t)),
    avoid,
    best,
    corrected,
    media,
  };
}
