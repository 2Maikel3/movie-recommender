import type { DataPackage, Film } from "@/lib/package/types";
import { audience } from "./audience";
import { isFiller, normalise, stem } from "./text";

/** Lookups over titles and names, built once per server instance. */
export interface Catalogue {
  /** Normalised title to film rows, most voted first. */
  titles: Map<string, number[]>;
  /** Stems of all the titles of each film. */
  titleStems: Set<string>[];
  /** Normalised full name to the person and their films. */
  people: Map<string, { name: string; films: Set<Film>; votes: number }>;
  /** Surname to the full-name key of the best known person who has it. */
  surnames: Map<string, string>;
  /** Every word of a title or name, with the votes of its best known film. */
  words: Map<string, number>;
}

const MIN_TITLE_CHARS = 2;
/** A surname alone only means someone when they are widely known. */
const MIN_SURNAME_VOTES = 20000;

export function buildCatalogue(pkg: DataPackage): Catalogue {
  const titles = new Map<string, number[]>();
  const titleStems = pkg.films.map(() => new Set<string>());
  const words = new Map<string, number>();
  const learn = (text: string, votes: number) => {
    for (const word of text.split(" ")) {
      if ((words.get(word) ?? -1) < votes) words.set(word, votes);
    }
  };

  for (const { t, i } of pkg.titleIndex) {
    learn(t, audience(pkg.films[i]));
    for (const word of t.split(" ")) if (!isFiller(word)) titleStems[i].add(stem(word));
    if (t.length < MIN_TITLE_CHARS) continue;
    const rows = titles.get(t);
    if (rows) rows.push(i);
    else titles.set(t, [i]);
  }
  for (const rows of titles.values()) {
    if (rows.length > 1) rows.sort((a, b) => audience(pkg.films[b]) - audience(pkg.films[a]));
  }

  const people: Catalogue["people"] = new Map();
  for (const film of pkg.films) {
    for (const name of new Set([...film.directors, ...film.cast])) {
      const key = normalise(name);
      if (!key) continue;
      const person = people.get(key) ?? { name, films: new Set<Film>(), votes: 0 };
      person.films.add(film);
      person.votes += audience(film);
      people.set(key, person);
      learn(key, audience(film));
    }
  }

  const surnames = new Map<string, string>();
  for (const [key, { votes }] of people) {
    const at = key.lastIndexOf(" ");
    if (at < 0 || votes < MIN_SURNAME_VOTES) continue;
    const surname = key.slice(at + 1);
    const current = surnames.get(surname);
    if (!current || people.get(current)!.votes < votes) surnames.set(surname, key);
  }

  return { titles, titleStems, people, surnames, words };
}
