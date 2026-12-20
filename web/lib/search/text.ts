/** Lower-case, accent-free, punctuation-free. Must match normalise_title() in Python. */
export function normalise(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function tokenize(text: string): string[] {
  const normalised = normalise(text);
  return normalised ? normalised.split(" ") : [];
}

const STOPWORDS = new Set(
  (
    "a an and as at de del el en la las lo los of or para por the to un una " +
    "with y con sin que like movie movies film films pelicula peliculas " +
    "parecida parecidas similar similares quiero want something algo como " +
    "ambientacion ambientada setting from me te nos haga hagan hace hizo " +
    "make makes made"
  ).split(" "),
);

export function contentTokens(text: string): string[] {
  return tokenize(text).filter((t) => t.length > 1 && !STOPWORDS.has(t));
}
