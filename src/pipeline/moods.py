"""Emotional profile of each film: how tense, sad, funny, unsettling... it feels.

The plot-driven embeddings say what a film is *about*. This module adds what it
*feels like*, so a query such as "something that makes me feel like Shutter
Island" can be answered by mood rather than by plot.

Each mood gets a score per film from three free, offline signals:

1. TMDB keywords that name the mood ("suspenseful", "twist ending", ...).
2. Zero-shot similarity between the film vector and a short description of the
   mood, embedded with the SAME embedder as the catalogue (z-scored per mood so
   only the relative position in the catalogue counts).
3. A small prior from the genres (Horror leans scary, Comedy leans funny).

The vocabulary below is also exported to the package (``moods.json``) so the
web app can recognise mood words in queries without any model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from src.pipeline.embedders import Embedder, normalise_rows
from src.pipeline.films import normalise_title

MOOD_SCALE = 255


@dataclass(frozen=True)
class Mood:
    id: str
    label: dict[str, str]
    # Embedded once per build; written like a film document, in both languages.
    anchor: str
    # TMDB keyword names (lower case) that directly signal the mood.
    keywords: tuple[str, ...]
    # Normalised query terms, any language. A trailing "*" matches a prefix.
    terms: tuple[str, ...]
    genres: dict[str, float] = field(default_factory=dict)


MOODS: tuple[Mood, ...] = (
    Mood(
        "tense",
        {"es": "Tensa", "en": "Tense"},
        "Tone: tense, suspenseful, nail-biting, keeps you on the edge of your seat. Tono: tensa, llena de suspense.",
        ("suspenseful", "tense", "intense", "suspense", "nail biting", "cat and mouse", "race against time", "edge of your seat"),
        ("tensa", "tenso", "tension", "suspense", "tense", "suspenseful", "nail biting", "edge of my seat", "edge of your seat", "al borde del asiento"),
        {"Thriller": 0.6, "Horror": 0.2, "Crime": 0.2},
    ),
    Mood(
        "unsettling",
        {"es": "Inquietante", "en": "Unsettling"},
        "Tone: unsettling, eerie, ominous and creepy, leaves you uneasy. Tono: inquietante, perturbadora, siniestra.",
        ("ominous", "eerie", "creepy", "unsettling", "disturbing", "uncanny", "sinister", "foreboding"),
        ("inquietante*", "perturbador*", "escalofriante*", "siniestr*", "mal rollo", "eerie", "creepy", "unsettling", "ominous", "disturbing", "uneasy", "sinister"),
        {"Horror": 0.4, "Mystery": 0.3, "Thriller": 0.2},
    ),
    Mood(
        "paranoid",
        {"es": "Psicológica", "en": "Psychological"},
        "Tone: psychological, paranoid and mind-bending, you doubt what is real and who to trust. Tono: psicológica, paranoica, te hace dudar de la realidad.",
        ("psychological thriller", "paranoia", "mind bending", "mindfuck", "unreliable narrator", "mental illness", "insanity", "psychological", "hallucination", "delusion", "amnesia", "memory loss", "schizophrenia", "psychological drama", "psychiatric hospital", "split personality", "dissociative identity disorder", "psychosis", "madness"),
        ("psicologic*", "paranoi*", "locura", "mind bending", "mindfuck", "psychological", "paranoid", "paranoia", "trippy", "rompe la cabeza", "volarte la cabeza", "te vuele la cabeza", "mind blowing", "dudar de la realidad"),
        {"Thriller": 0.3, "Mystery": 0.3},
    ),
    Mood(
        "twist",
        {"es": "Giro final", "en": "Plot twist"},
        "A story with a shocking plot twist and surprise ending that changes everything you saw. Un giro final inesperado que lo cambia todo.",
        ("twist ending", "plot twist", "surprise ending", "shocking twist", "twist"),
        ("giro*", "final inesperado", "final sorprendente", "twist", "twists", "plot twist", "twist ending", "surprise ending"),
        {"Mystery": 0.3, "Thriller": 0.2},
    ),
    Mood(
        "mysterious",
        {"es": "Misteriosa", "en": "Mysterious"},
        "Tone: mysterious and intriguing, a puzzle full of enigmas, secrets and clues. Tono: misteriosa, intrigante, llena de enigmas.",
        ("mysterious", "whodunit", "investigation", "puzzle", "conspiracy", "secret", "enigma", "murder mystery", "detective"),
        ("misterio*", "enigma*", "intriga", "intrigante", "mysterious", "mystery", "puzzle", "intriguing", "whodunit"),
        {"Mystery": 0.8, "Crime": 0.2},
    ),
    Mood(
        "scary",
        {"es": "Terror", "en": "Scary"},
        "Tone: terrifying and scary horror that makes you afraid to turn off the lights. Tono: terrorífica, da mucho miedo.",
        ("frightened", "horrified", "terrifying", "scary", "jump scare", "supernatural horror", "haunting", "haunted house", "demon", "possession", "slasher"),
        ("miedo", "terror*", "aterrador*", "susto*", "scary", "terrifying", "frightening", "spooky", "horror", "scare", "afraid", "pasar miedo"),
        {"Horror": 1.0},
    ),
    Mood(
        "distressing",
        {"es": "Angustiosa", "en": "Distressing"},
        "Tone: distressing, harrowing and claustrophobic, it makes you anxious and short of breath. Tono: angustiosa, agobiante, claustrofóbica.",
        ("claustrophobia", "harrowing", "distressing", "anxiety", "trapped", "desperation", "survival", "claustrophobic", "anguish", "hopelessness"),
        ("angusti*", "agobi*", "claustrofobi*", "ansiedad", "asfixiante", "harrowing", "distressing", "anxious", "anxiety", "claustrophobic", "stressful", "suffocating"),
        {"Thriller": 0.2, "Horror": 0.2, "Drama": 0.1},
    ),
    Mood(
        "dark",
        {"es": "Oscura", "en": "Dark"},
        "Tone: dark, bleak, grim and gritty, a hard and pessimistic story. Tono: oscura, sombría, dura y pesimista.",
        ("bleak", "grim", "nihilism", "despair", "depressing", "gritty", "dark", "moral ambiguity", "corruption", "dystopia", "neo-noir"),
        ("oscur*", "sombri*", "cruda", "crudo", "pesimista", "deprimente", "dark", "bleak", "grim", "gritty", "depressing", "nihilistic"),
        {"Crime": 0.3, "Thriller": 0.2, "War": 0.2, "Drama": 0.1},
    ),
    Mood(
        "sad",
        {"es": "Triste", "en": "Sad"},
        "Tone: sad, heartbreaking and tear-jerking, you will cry. Tono: triste, desgarradora, para llorar.",
        ("sad", "tragedy", "tragic", "grief", "death of loved one", "tearjerker", "loss of loved one", "heartbreak", "terminal illness", "cancer", "dying"),
        ("triste*", "llorar", "lagrima*", "desgarrador*", "dramon", "sad", "heartbreaking", "tearjerker", "tear jerker", "cry", "crying", "tragic"),
        {"Drama": 0.4, "Romance": 0.1, "War": 0.2},
    ),
    Mood(
        "melancholic",
        {"es": "Melancólica", "en": "Melancholic"},
        "Tone: melancholic, wistful, nostalgic and bittersweet, quiet loneliness. Tono: melancólica, nostálgica, agridulce.",
        ("melancholy", "melancholic", "loneliness", "bittersweet", "nostalgic", "nostalgia", "regret", "solitude", "lonely"),
        ("melancoli*", "agridulce", "soledad", "nostalgi*", "melancholic", "melancholy", "bittersweet", "wistful", "lonely", "loneliness", "nostalgic"),
        {"Drama": 0.3, "Romance": 0.1},
    ),
    Mood(
        "moving",
        {"es": "Emotiva", "en": "Moving"},
        "Tone: moving, emotional and touching, it gets to your heart. Tono: emotiva, conmovedora, te toca el corazón.",
        ("emotional", "touching", "moving", "sentimental", "poignant", "tender", "family relationships"),
        ("emotiv*", "conmovedor*", "tierna", "tierno", "moving", "touching", "emotional", "poignant", "tender"),
        {"Drama": 0.4, "Family": 0.1},
    ),
    Mood(
        "heartwarming",
        {"es": "Reconfortante", "en": "Heartwarming"},
        "Tone: heartwarming, feel-good, comforting, hopeful and uplifting. Tono: reconfortante, buen rollo, te deja con una sonrisa.",
        ("heartwarming", "feel-good", "feel good", "comforting", "uplifting", "hopeful", "sweet", "joyful", "joyous", "wholesome", "friendship", "optimistic"),
        ("reconfortante*", "entranabl*", "buen rollo", "feel good", "feelgood", "optimista", "esperanzador*", "sonrisa", "heartwarming", "uplifting", "comforting", "wholesome", "cozy", "cosy", "hopeful"),
        {"Family": 0.5, "Animation": 0.3, "Comedy": 0.2, "Romance": 0.2, "Horror": -0.6},
    ),
    Mood(
        "inspiring",
        {"es": "Inspiradora", "en": "Inspiring"},
        "Tone: inspiring and motivational, a story of overcoming adversity and triumph. Tono: inspiradora, de superación.",
        ("inspirational", "inspiring", "underdog", "triumph", "overcoming adversity", "biography", "sports", "perseverance", "self-discovery"),
        ("inspirador*", "motivador*", "motivacion", "superacion", "inspiring", "inspirational", "motivational", "underdog"),
        {"Drama": 0.2, "History": 0.2, "Family": 0.1},
    ),
    Mood(
        "funny",
        {"es": "Divertida", "en": "Funny"},
        "Tone: funny and hilarious comedy that makes you laugh out loud. Tono: divertida, graciosa, te partes de risa.",
        ("hilarious", "amused", "funny", "comedic", "slapstick", "parody", "spoof", "comedy"),
        ("divertid*", "gracios*", "comedia", "reir", "risa*", "partirse", "funny", "hilarious", "laugh", "laughs", "comedy"),
        {"Comedy": 1.0, "Horror": -0.3},
    ),
    Mood(
        "darkcomedy",
        {"es": "Humor negro", "en": "Dark comedy"},
        "Tone: dark comedy with black humor, satire, irony and absurd situations. Tono: humor negro, satírica, absurda.",
        ("black comedy", "dark comedy", "satire", "absurd", "absurdism", "irony", "cynical", "farce"),
        ("humor negro", "satir*", "absurd*", "irreverente", "dark comedy", "black comedy", "satire", "absurd", "quirky", "cynical"),
        {"Comedy": 0.4, "Crime": 0.1},
    ),
    Mood(
        "romantic",
        {"es": "Romántica", "en": "Romantic"},
        "Tone: romantic love story, tender and passionate. Tono: romántica, historia de amor.",
        ("romantic", "love", "romance", "love at first sight", "falling in love", "lovers", "first love"),
        ("romantic*", "amor", "enamorar*", "romantic", "romance", "love story"),
        {"Romance": 1.0},
    ),
    Mood(
        "epic",
        {"es": "Épica", "en": "Epic"},
        "Tone: epic, grand and spectacular, an adventure on a massive scale that leaves you in awe. Tono: épica, grandiosa, espectacular.",
        ("epic", "spectacle", "space opera", "epic battle", "awestruck", "sword and sorcery", "high fantasy", "ancient world", "war epic", "kingdom"),
        ("epic*", "grandios*", "espectacular", "epic", "grand", "spectacular", "awe"),
        {"Adventure": 0.4, "Fantasy": 0.3, "War": 0.3, "History": 0.2, "Science Fiction": 0.2},
    ),
    Mood(
        "exciting",
        {"es": "Trepidante", "en": "Exciting"},
        "Tone: exciting, fast-paced and action-packed, pure adrenaline. Tono: trepidante, frenética, pura adrenalina.",
        ("exciting", "exhilarated", "excited", "car chase", "shootout", "martial arts", "fight", "chase", "explosion", "heist"),
        ("trepidante", "adrenalina", "frenetic*", "emocionante", "sin respiro", "exciting", "adrenaline", "action packed", "fast paced", "thrilling"),
        {"Action": 0.9, "Adventure": 0.3, "Thriller": 0.2},
    ),
    Mood(
        "thoughtful",
        {"es": "Reflexiva", "en": "Thought-provoking"},
        "Tone: thought-provoking, philosophical and contemplative, it makes you think long after. Tono: reflexiva, filosófica, te hace pensar.",
        ("thoughtful", "philosophical", "philosophy", "introspective", "existentialism", "contemplative", "provocative", "cautionary", "meaning of life", "artificial intelligence", "morality"),
        ("reflexiv*", "filosofic*", "profunda", "profundo", "pensar", "contemplativ*", "existencial*", "thought provoking", "philosophical", "deep", "contemplative", "cerebral", "makes you think"),
        {"Drama": 0.2, "Science Fiction": 0.2, "Documentary": 0.2},
    ),
    Mood(
        "surreal",
        {"es": "Onírica", "en": "Surreal"},
        "Tone: surreal, dreamlike, strange and hallucinatory. Tono: surrealista, onírica, extraña.",
        ("surrealism", "surreal", "dream", "dreamlike", "hallucination", "psychedelic", "weird", "absurdism", "dream world", "nightmare"),
        ("surrealis*", "oniric*", "rara", "raro", "extran*", "psicodelic*", "surreal", "dreamlike", "weird", "strange", "bizarre"),
        {"Fantasy": 0.2},
    ),
    Mood(
        "magical",
        {"es": "Mágica", "en": "Magical"},
        "Tone: magical and whimsical, full of wonder and enchantment. Tono: mágica, encantadora, llena de fantasía.",
        ("whimsical", "magic", "fairy tale", "enchanting", "wonder", "magical creature", "wizard", "witch", "fairy"),
        ("magic*", "maravill*", "encantador*", "fantasia", "whimsical", "magical", "enchanting", "wonder"),
        {"Fantasy": 0.6, "Animation": 0.4, "Family": 0.3},
    ),
    Mood(
        "violent",
        {"es": "Brutal", "en": "Brutal"},
        "Tone: brutal, violent and visceral, raw and bloody. Tono: brutal, violenta, visceral.",
        ("violence", "brutality", "gore", "revenge", "bloody", "extreme violence", "brutal", "gangster", "massacre", "torture"),
        ("violent*", "brutal", "visceral", "sangrient*", "gore", "violent", "gory", "bloody", "revenge", "venganza"),
        {"Action": 0.2, "Crime": 0.3, "Horror": 0.2, "War": 0.2},
    ),
    Mood(
        "light",
        {"es": "Ligera", "en": "Light"},
        "Tone: light, easygoing and relaxing, fun to watch without thinking too much. Tono: ligera, entretenida, para desconectar.",
        ("lighthearted", "light-hearted", "carefree", "easygoing", "playful", "cheerful", "amused"),
        ("ligera", "ligero", "desconectar", "relajante", "sin pensar", "entretenida", "light", "lighthearted", "easy watch", "relaxing", "chill", "fun"),
        {"Comedy": 0.4, "Family": 0.3, "Animation": 0.3, "Drama": -0.3, "Horror": -0.5, "War": -0.5},
    ),
    Mood(
        "atmospheric",
        {"es": "Atmosférica", "en": "Atmospheric"},
        "Tone: atmospheric, moody and stylish, immersive visuals, neon and rain. Tono: atmosférica, estética cuidada, envolvente.",
        ("neo-noir", "film noir", "noir", "atmospheric", "cyberpunk", "rain", "stylized", "dystopian future", "neon"),
        ("atmosferic*", "envolvente", "estetic*", "noir", "atmospheric", "moody", "stylish", "neon"),
        {"Science Fiction": 0.2, "Crime": 0.1, "Mystery": 0.1},
    ),
)

# Words that turn a title into a feeling reference: "make me feel like Shutter Island".
FEELING_TERMS = (
    "sentir*", "sienta", "sientas", "senti", "sensacion*", "emocion", "emociones",
    "feel", "feels", "feeling", "feelings", "felt", "vibe", "vibes", "vibra", "vibras",
    "mood", "rollo", "tono", "ambiente", "atmosfera", "energia",
)


def film_keywords(movie: dict) -> set[str]:
    return {
        str(item.get("name", "")).lower().strip()
        for item in movie.get("keywords", {}).get("keywords", [])
        if item.get("name")
    }


def keyword_hits(movies: list[dict]) -> np.ndarray:
    """``float[N, M]``: matched mood keywords per film, capped at 2 and scaled to 0..1."""

    out = np.zeros((len(movies), len(MOODS)), dtype=np.float32)
    for row, movie in enumerate(movies):
        keywords = film_keywords(movie)
        for column, mood in enumerate(MOODS):
            hits = sum(1 for k in mood.keywords if k in keywords)
            out[row, column] = min(hits, 2) / 2
    return out


def genre_prior(movies: list[dict]) -> np.ndarray:
    out = np.zeros((len(movies), len(MOODS)), dtype=np.float32)
    for row, movie in enumerate(movies):
        genres = {g.get("name") for g in movie.get("genres", [])}
        for column, mood in enumerate(MOODS):
            out[row, column] = np.clip(
                sum(weight for genre, weight in mood.genres.items() if genre in genres),
                -1.0,
                1.0,
            )
    return out


def zero_shot(vectors: np.ndarray, embedder: Embedder) -> np.ndarray:
    """Similarity of each film vector to each mood description, z-scored per mood."""

    anchors = normalise_rows(
        np.asarray(embedder.embed([mood.anchor for mood in MOODS]), dtype=np.float32)
    )
    similarity = normalise_rows(vectors.astype(np.float32)) @ anchors.T
    std = similarity.std(axis=0)
    std[std == 0] = 1.0
    return (similarity - similarity.mean(axis=0)) / std


def mood_scores(
    movies: list[dict], vectors: np.ndarray, embedder: Embedder
) -> np.ndarray:
    """``uint8[N, M]`` mood intensities, 0 (not at all) .. 255 (very)."""

    logit = (
        1.2 * zero_shot(vectors, embedder)
        + 2.5 * keyword_hits(movies)
        + 1.5 * genre_prior(movies)
        - 1.5
    )
    probability = 1.0 / (1.0 + np.exp(-logit))
    return np.clip(np.rint(probability * MOOD_SCALE), 0, MOOD_SCALE).astype(np.uint8)


def _normalise_term(term: str) -> str:
    prefix = term.endswith("*")
    text = normalise_title(term.rstrip("*"))
    return text + ("*" if prefix else "")


def mood_vocabulary() -> dict:
    """What the web app needs to read the scores and spot moods in queries."""

    return {
        "scale": MOOD_SCALE,
        "moods": [
            {
                "id": mood.id,
                "label": mood.label,
                "terms": sorted({_normalise_term(t) for t in mood.terms}),
            }
            for mood in MOODS
        ],
        "feeling_terms": sorted({_normalise_term(t) for t in FEELING_TERMS}),
    }


__all__ = ["MOODS", "MOOD_SCALE", "mood_scores", "mood_vocabulary"]
