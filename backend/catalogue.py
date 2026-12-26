"""Loads the movie file and answers searches and filters."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

GENRES = [
    "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary", "Drama", "Family",
    "Fantasy", "Foreign", "History", "Horror", "Music", "Mystery", "Romance", "Science Fiction",
    "TV Movie", "Thriller", "War", "Western",
]  # fmt: skip
LANGUAGES = {
    "en": "English", "fr": "French", "es": "Spanish", "zh": "Chinese", "de": "German",
    "hi": "Hindi", "ja": "Japanese", "it": "Italian", "cn": "Cantonese", "ru": "Russian",
    "ko": "Korean", "pt": "Portuguese", "da": "Danish", "sv": "Swedish", "nl": "Dutch",
    "fa": "Persian", "th": "Thai", "he": "Hebrew", "ta": "Tamil", "cs": "Czech", "ro": "Romanian",
    "id": "Indonesian", "ar": "Arabic", "vi": "Vietnamese", "sl": "Slovenian", "ps": "Pashto",
    "no": "Norwegian", "ky": "Kyrgyz", "hu": "Hungarian", "pl": "Polish", "af": "Afrikaans",
    "nb": "Norwegian Bokmål", "tr": "Turkish", "is": "Icelandic", "xx": "No language",
    "te": "Telugu", "el": "Greek",
}  # fmt: skip
COLUMNS = [
    "id", "title", "original_title", "genres", "keywords", "overview", "tagline", "cast", "crew",
    "director", "original_language", "release_date", "runtime", "vote_average", "vote_count",
    "popularity", "budget", "revenue", "homepage",
]  # fmt: skip


@dataclass(slots=True)
class Movie:
    index: int
    id: int
    title: str
    original_title: str
    year: int | None
    release_date: str
    genres: list[str]
    keywords: str
    overview: str
    tagline: str
    cast: list[str]
    director: str
    writers: list[str]
    language: str
    runtime: int | None
    rating: float
    votes: int
    score: float
    popularity: float
    budget: int
    revenue: int
    homepage: str
    search_key: str = field(repr=False, default="")

    def card(self) -> dict:
        """The short form used in lists."""
        return {
            "id": self.id,
            "title": self.title,
            "year": self.year,
            "genres": self.genres,
            "rating": self.rating if self.votes else None,
            "votes": self.votes,
            "director": self.director,
        }

    def detail(self) -> dict:
        return self.card() | {
            "original_title": self.original_title,
            "release_date": self.release_date,
            "overview": self.overview,
            "tagline": self.tagline,
            "cast": self.cast,
            "writers": self.writers,
            "language": LANGUAGES.get(self.language, self.language),
            "runtime": self.runtime,
            "budget": self.budget or None,
            "revenue": self.revenue or None,
            "homepage": self.homepage,
        }


def normalise(text: str) -> str:
    """Lower case, no accents, no punctuation, so "WALL·E" and "wall-e" match."""
    text = text.lower().replace("æ", "ae").replace("ø", "o").replace("&", " and ")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’`]", "", text)
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def split_genres(text: str) -> list[str]:
    """The file separates genres by spaces, but some names contain a space."""
    found, words, i = [], text.split(), 0
    while i < len(words):
        pair = " ".join(words[i : i + 2])
        if pair in GENRES:
            found.append(pair)
            i += 2
        else:
            found.append(words[i])
            i += 1
    return found


def split_people(casts: list[str], known: set[str]) -> list[list[str]]:
    """Recover up to five actor names from one run of words.

    The file joins names with spaces: "Dwayne Johnson Billy Bob Thornton". A name of
    two words is most likely. A longer or shorter name wins when the same words
    appear together in other movies or in the crew lists.
    """
    seen: Counter[str] = Counter()
    for cast in casts:
        words = cast.split()
        seen.update(
            {" ".join(words[i : i + n]) for n in range(1, 5) for i in range(len(words) - n + 1)}
        )
    base = {1: -4.0, 2: 0.0, 3: -2.0, 4: -6.0}
    joiners = {"de", "del", "van", "von", "der", "la", "le", "di", "da", "bin", "el", "al"}
    suffixes = {"Jr.", "Jr", "Sr.", "II", "III", "IV"}

    def value(words: list[str]) -> float:
        name = " ".join(words)
        score = base[len(words)] + min(seen[name] - 1, 6) * 0.5 + (3.0 if name in known else 0.0)
        if words[0] in suffixes or words[-1].lower() in joiners:
            score -= 6
        if len(words) > 2 and (words[-1] in suffixes or words[1].lower() in joiners):
            score += 3
        return score

    result = []
    for cast in casts:
        words = cast.split()
        # best[(position, names used)] = (score, names)
        best: dict[tuple[int, int], tuple[float, list[str]]] = {(0, 0): (0.0, [])}
        for end in range(1, len(words) + 1):
            for size in range(1, min(4, end) + 1):
                part = words[end - size : end]
                for used in range(5):
                    before = best.get((end - size, used))
                    if before is None:
                        continue
                    score = before[0] + value(part)
                    if score > best.get((end, used + 1), (float("-inf"),))[0]:
                        best[end, used + 1] = (score, [*before[1], " ".join(part)])
        options = [best[len(words), n] for n in range(1, 6) if (len(words), n) in best]
        result.append(max(options, key=lambda o: o[0])[1] if options else [])
    return result


_TEXT = r"""(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")"""
_CREW = re.compile(rf"\{{'name': {_TEXT}, 'gender': \d+, 'department': {_TEXT}")


def _crew(text: str) -> list[tuple[str, str]]:
    """(name, department) for each crew member. Reads the pattern directly because
    parsing the full lists takes most of the start-up time."""
    return [(_unescape(a or b), c or d) for a, b, c, d in _CREW.findall(text)]


def _unescape(text: str) -> str:
    """The file holds some letters as codes: "Chlo\\u00eb" is "Chloë"."""
    return re.sub(r"\\+u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), text)


class Catalogue:
    def __init__(self, path: Path):
        table = pd.read_csv(path, usecols=COLUMNS, encoding="utf-8")
        text = table.select_dtypes(exclude="number").columns
        table[text] = table[text].fillna("")
        for name in ("cast", "director", "overview", "tagline", "title"):
            table[name] = table[name].map(_unescape)
        rows = table.to_dict("records")

        # A plain average favours movies with two votes. This weighted score, the one IMDb
        # published for its Top 250, pulls movies with few votes towards the overall average.
        voted = table[table.vote_count > 0]
        mean, minimum = voted.vote_average.mean(), table.vote_count.quantile(0.75)

        crews = [_crew(r["crew"]) for r in rows]
        known = {name for crew in crews for name, _ in crew}
        casts = split_people([r["cast"] for r in rows], known)

        self.movies: list[Movie] = []
        for i, (r, crew, cast) in enumerate(zip(rows, crews, casts, strict=True)):
            votes = int(r["vote_count"])
            runtime = r["runtime"]
            writers = [name for name, department in crew if department == "Writing"]
            self.movies.append(
                Movie(
                    index=i,
                    id=int(r["id"]),
                    title=r["title"].strip(),
                    original_title=r["original_title"],
                    year=int(r["release_date"][:4]) if r["release_date"] else None,
                    release_date=r["release_date"],
                    genres=split_genres(r["genres"]),
                    keywords=r["keywords"],
                    overview=r["overview"],
                    tagline=r["tagline"],
                    cast=cast,
                    director=r["director"],
                    writers=list(dict.fromkeys(writers))[:4],
                    language=r["original_language"],
                    runtime=int(runtime) if runtime and runtime == runtime else None,
                    rating=round(float(r["vote_average"]), 1),
                    votes=votes,
                    score=(votes * r["vote_average"] + minimum * mean) / (votes + minimum),
                    popularity=float(r["popularity"]),
                    budget=int(r["budget"]),
                    revenue=int(r["revenue"]),
                    homepage=r["homepage"] if r["homepage"].startswith("http") else "",
                    search_key=normalise(r["title"]),
                )
            )
        self.by_id = {m.id: m for m in self.movies}
        self._keys = [m.search_key for m in self.movies]
        self._compact = [k.replace(" ", "") for k in self._keys]
        self.genres = [g for g in GENRES if any(g in m.genres for m in self.movies)]
        languages = Counter(m.language for m in self.movies)
        self.languages = [
            {"code": c, "name": LANGUAGES.get(c, c)} for c, n in languages.most_common()
        ]
        years = [m.year for m in self.movies if m.year]
        self.years = (min(years), max(years))
        people: Counter[str] = Counter()
        for m in self.movies:
            people.update({*m.cast, *([m.director] if m.director else [])})
        self._people = [(normalise(p), p, n) for p, n in people.most_common()]

    def search(self, query: str, limit: int | None = None) -> list[Movie]:
        """Title search, best match first. Allows small spelling mistakes."""
        q = normalise(query)[:80]
        if not q:
            return []
        compact, ranked = q.replace(" ", ""), []
        for m, key, squeezed in zip(self.movies, self._keys, self._compact, strict=True):
            if key == q or squeezed == compact:
                tier = 0
            elif key.startswith(q) or squeezed.startswith(compact):
                tier = 1
            elif f" {q}" in key:
                tier = 2
            elif len(q) > 2 and (q in key or compact in squeezed):
                tier = 3
            else:
                continue
            ranked.append((tier, -m.popularity, m.index))
        if not ranked and len(q) > 3:
            hits = process.extract(q, self._keys, scorer=fuzz.WRatio, score_cutoff=78, limit=20)
            hits = [h for h in hits if h[1] >= hits[0][1] - 5 and fuzz.ratio(q, h[0]) >= 60]
            ranked = [
                (-round(fuzz.ratio(q, key) / 5), -self.movies[i].popularity, i)
                for key, _, i in hits
            ]
        ranked.sort()
        return [self.movies[i] for *_, i in ranked[:limit]]

    def people(self, query: str, limit: int = 3) -> list[dict]:
        q = normalise(query)
        if len(q) < 3:
            return []
        hits = [
            {"name": name, "movies": n}
            for key, name, n in self._people
            if key.startswith(q) or f" {q}" in key
        ]
        return hits[:limit]

    def filter(
        self,
        *,
        q: str = "",
        genre: str = "",
        person: str = "",
        language: str = "",
        year_from: int | None = None,
        year_to: int | None = None,
        min_rating: float = 0,
        sort: str = "popular",
    ) -> list[Movie]:
        movies = self.search(q) if q else self.movies
        name = normalise(person)
        found = [
            m
            for m in movies
            if (not genre or genre in m.genres)
            and (not language or m.language == language)
            and (year_from is None or (m.year and m.year >= year_from))
            and (year_to is None or (m.year and m.year <= year_to))
            and (not min_rating or (m.votes and m.rating >= min_rating))
            and (not name or name in (normalise(p) for p in [m.director, *m.cast]))
        ]
        orders = {
            "popular": lambda m: -m.popularity,
            "rating": lambda m: -m.score,
            "newest": lambda m: -(int(m.release_date.replace("-", "") or 0)),
            "oldest": lambda m: int(m.release_date.replace("-", "") or 99999999),
            "title": lambda m: m.search_key,
        }
        if sort in orders:
            found = sorted(found, key=orders[sort])
        return found
