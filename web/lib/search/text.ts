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

/** Light Spanish/English stemmer. Must match stem() in src/pipeline/textindex.py. */
export function stem(token: string): string {
  if (/^\d+$/.test(token)) return token;
  if (token.length > 4 && token.endsWith("es")) token = token.slice(0, -2);
  else if (token.length > 3 && token.endsWith("s")) token = token.slice(0, -1);
  if (token.length > 4 && /[aeo]$/.test(token)) token = token.slice(0, -1);
  return token;
}

/** Words that carry no search meaning: grammar plus the usual ways of asking for a film. */
const FILLERS = new Set(
  (
    "a al an and are as at be by con como cuando de del e el en es esta for from he her his in is it " +
    "la las le les lo los mas me mi my no nos o of on or para pero por que se sea si sin sobre su sus " +
    "te the their them they this that to tu u un una uno unos unas was who when where which with y " +
    "yo muy tan mucho mucha algo alguna algun alguno algunas algunos otra otro do " +
    "movie movies film films flick pelicula peliculas peli pelis cine titulo " +
    "quiero quisiera quiera busco buscar buscando recomienda recomiendame recomendacion recomendaciones " +
    "dame dime apetece apeteceria gustaria gusta gusto ver vea veo mirar want watch looking find show give " +
    "recommend suggest something about some any i we you please porfa favor hoy noche tonight " +
    "sea sean trate trata tratan va vaya van tenga tengan tiene tienen hay haya donde cual cuyo " +
    "parecida parecidas parecido parecidos similar similares similary like tipo estilo rollo onda " +
    "ambientacion ambientada ambientado ambientadas setting set vibe vibes aire haga hagan hace hizo " +
    "make makes made best top better great good mejor mejores buena buenas bueno buenos " +
    "but more less than what how have has all really kind sort full cosa cosas " +
    "actor actriz actores director directora actress domingo sabado sunday saturday weekend " +
    "protagonizada protagonizadas dirigida dirigidas starring directed"
  ).split(" "),
);

export function isFiller(token: string): boolean {
  return FILLERS.has(token);
}

export function contentTokens(text: string): string[] {
  return tokenize(text).filter((t) => (t.length > 1 || /\d/.test(t)) && !FILLERS.has(t));
}

/** Edit distance counting a swap of neighbours as one, or limit + 1 when above the limit. */
export function editDistance(a: string, b: string, limit: number): number {
  if (Math.abs(a.length - b.length) > limit) return limit + 1;
  let before: number[] = [];
  let previous = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const current = [i];
    let best = i;
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let value = Math.min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        value = Math.min(value, before[j - 2] + 1);
      }
      current.push(value);
      best = Math.min(best, value);
    }
    if (best > limit) return limit + 1;
    before = previous;
    previous = current;
  }
  return previous[b.length];
}
