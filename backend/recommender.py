"""Content-based recommendations: TF-IDF per field, joined with tuned weights.

The first version of this project joined all fields into one text, so every word counted
the same. Here each field gets its own TF-IDF and its own weight, names stay whole
("tom hanks" is one feature, not "tom" and "hanks"), and well-liked movies get a small lift.
The weights were chosen with scripts/evaluate.py.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .catalogue import Catalogue, Movie

WEIGHTS = {
    "title": 0.3,
    "genres": 0.3,
    "keywords": 0.2,
    "overview": 0.35,
    "tagline": 0.2,
    "cast": 0.7,
    "director": 0.35,
    "writers": 0.5,
}
QUALITY_LIFT = 0.2
PER_DIRECTOR = 3


def _names(values: list[str]) -> list[str]:
    return [v.lower() for v in values if v]


def _identity(value):
    return value


class Recommender:
    def __init__(
        self,
        catalogue: Catalogue,
        weights=None,
        quality_lift=QUALITY_LIFT,
        per_director=PER_DIRECTOR,
    ):
        self.catalogue = catalogue
        movies = catalogue.movies
        weights = weights or WEIGHTS
        parts = []
        for name, weight in weights.items():
            parts.append(self.field_matrix(name, movies) * weight)
        self.features: csr_matrix = normalize(hstack(parts, format="csr"))
        self._by_feature = self.features.T.tocsr()

        # 0 to 1: how well known and how well rated a movie is.
        votes = np.log1p([m.votes for m in movies])
        score = np.array([m.score for m in movies])
        self.quality = (votes / votes.max() + (score - score.min()) / np.ptp(score)) / 2
        self.quality_lift = quality_lift
        self.per_director = per_director

        words = TfidfVectorizer(stop_words="english")
        words.fit([m.keywords for m in movies])
        self._keyword_tokens = words.build_analyzer()
        self._keyword_rarity = dict(zip(words.get_feature_names_out(), words.idf_, strict=True))

    @staticmethod
    def field_matrix(name: str, movies: list[Movie]) -> csr_matrix:
        if name in ("genres", "cast", "director", "writers"):
            lists = [
                _names([m.director] if name == "director" else getattr(m, name)) for m in movies
            ]
            return TfidfVectorizer(analyzer=_identity).fit_transform(lists)
        texts = [getattr(m, name) for m in movies]
        minimum = 2 if name in ("overview", "title", "tagline") else 1
        return TfidfVectorizer(
            stop_words="english", min_df=minimum, sublinear_tf=True
        ).fit_transform(texts)

    def _rank(self, similarity: np.ndarray, exclude: set[int], limit: int, allowed=None):
        """The best movies in order, as (index, similarity).

        One director can fill the whole list (eight Nolan movies for "Inception"), so after
        `per_director` movies the others by that director wait until the end.
        """
        total = similarity + self.quality_lift * self.quality
        total[similarity <= 0] = -np.inf
        total[list(exclude)] = -np.inf
        if allowed is not None:
            total[~allowed] = -np.inf
        pool = min(limit * 3 + 20, len(total) - 1)
        top = np.argpartition(-total, pool)[:pool]
        top = top[np.argsort(-total[top], kind="stable")]
        first, later, seen = [], [], Counter()
        for i in top:
            if not np.isfinite(total[i]):
                break
            director = self.catalogue.movies[i].director
            seen[director] += 1
            crowded = director and seen[director] > self.per_director
            (later if crowded else first).append((int(i), float(similarity[i])))
        return (first + later)[:limit]

    def ranked(self, movie: Movie, limit: int) -> list[tuple[int, float]]:
        """The closest movies as (index, similarity)."""
        similarity = (self.features[movie.index] @ self._by_feature).toarray().ravel()
        return self._rank(similarity, {movie.index}, limit)

    def similar(self, movie: Movie, limit: int = 12) -> list[dict]:
        return [
            self._result(i, s, self.reasons(movie, self.catalogue.movies[i]))
            for i, s in self.ranked(movie, limit)
        ]

    def for_tastes(
        self,
        tastes: dict[int, float],
        exclude: set[int] = frozenset(),
        limit: int = 24,
        allowed=None,
    ) -> list[dict]:
        """Recommend from several movies. `tastes` maps a movie index to how much it was
        liked; a negative number pushes similar movies down. `allowed` is an optional
        true/false array with one entry for each movie."""
        if not tastes:
            return []
        indexes = list(tastes)
        weights = np.array([tastes[i] for i in indexes])
        each = (self.features[indexes] @ self._by_feature).toarray()
        similarity = weights @ each / np.abs(weights).sum()
        results = []
        for i, s in self._rank(similarity, set(indexes) | set(exclude), limit, allowed):
            closest = indexes[int(np.argmax(weights * each[:, i]))]
            source, target = self.catalogue.movies[closest], self.catalogue.movies[i]
            because = [f"Because you like {source.title}", *self.reasons(source, target)]
            results.append(self._result(i, s, because[:3]))
        return results

    def _result(self, index: int, similarity: float, reasons: list[str]) -> dict:
        return self.catalogue.movies[index].card() | {
            "similarity": round(min(similarity, 1.0), 3),
            "reasons": reasons,
        }

    def reasons(self, a: Movie, b: Movie) -> list[str]:
        """Plain facts that both movies share, strongest first."""
        found = []
        if a.director and a.director == b.director:
            found.append(f"Also directed by {b.director}")
        cast = [name for name in a.cast if name in b.cast]
        if cast:
            found.append("With " + " and ".join(cast[:2]))
        shared = set(self._keyword_tokens(a.keywords)) & set(self._keyword_tokens(b.keywords))
        rare = sorted(shared, key=lambda w: (-self._keyword_rarity.get(w, 0), w))
        if rare:
            found.append("Shared themes: " + ", ".join(rare[:3]))
        genres = [g for g in a.genres if g in b.genres]
        if genres:
            found.append("Both " + ", ".join(genres[:3]))
        return found[:3]
