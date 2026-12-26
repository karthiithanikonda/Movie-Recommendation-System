"""Measure recommendation quality against real people's ratings.

Uses MovieLens ml-latest-small (F. Maxwell Harper and Joseph A. Konstan, 2015, "The MovieLens
Datasets: History and Context"). It is for non-commercial use and is not in this repository:
download it from https://grouplens.org/datasets/movielens/latest/ and pass its folder.

    python scripts/evaluate.py path/to/ml-latest-small

The question asked: a person liked movie A (4 stars or more). Of the ten movies we recommend
from A alone, how many did the same person also like? People rate few of the movies they would
enjoy, so the true numbers are higher. Use the numbers to compare methods, not as accuracy.

Half of the people were used to choose the weights (--split tune). The table in the README
comes from the other half (--split test).
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.catalogue import Catalogue  # noqa: E402
from backend.recommender import Recommender  # noqa: E402

TOP = 10


def load_likes(folder: Path, catalogue: Catalogue, split: str) -> list[list[int]]:
    ratings = pd.read_csv(folder / "ratings.csv")
    links = pd.read_csv(folder / "links.csv").dropna(subset=["tmdbId"])
    tmdb = dict(zip(links.movieId, links.tmdbId.astype(int), strict=True))
    index = {m.id: m.index for m in catalogue.movies}
    ratings["index"] = ratings.movieId.map(tmdb).map(index)
    liked = ratings[(ratings.rating >= 4) & ratings["index"].notna()]
    groups = {u: sorted(set(g["index"].astype(int))) for u, g in liked.groupby("userId")}
    half = 0 if split == "tune" else 1
    return [likes for user, likes in groups.items() if len(likes) >= 5 and user % 2 == half]


def pairs(users: list[list[int]], per_user: int = 10):
    """The same random starting movies for every method."""
    random = np.random.default_rng(7)
    for likes in users:
        for seed in random.choice(likes, min(per_user, len(likes)), replace=False):
            yield int(seed), set(likes) - {int(seed)}


def measure(users, recommend) -> dict:
    cache, hits, found, movies = {}, [], [], set()
    for seed, relevant in pairs(users):
        if seed not in cache:
            cache[seed] = recommend(seed)
        n = len(relevant.intersection(cache[seed]))
        hits.append(n / TOP)
        found.append(n > 0)
        movies.update(cache[seed])
    return {"precision": np.mean(hits), "hit": np.mean(found), "different": len(movies)}


def original_method(path: Path):
    """The method in the notebook: one TF-IDF over all fields joined together."""
    data = pd.read_csv(path)
    columns = ["genres", "keywords", "tagline", "cast", "director"]
    text = data[columns].fillna("").agg(" ".join, axis=1)
    x = TfidfVectorizer().fit_transform(text)

    def recommend(seed: int):
        scores = (x[seed] @ x.T).toarray().ravel()
        scores[seed] = -1
        return np.argsort(-scores, kind="stable")[:TOP].tolist()

    return recommend


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--split", choices=["tune", "test"], default="test")
    args = parser.parse_args()

    path = ROOT / "data" / "movies.csv"
    catalogue = Catalogue(path)
    users = load_likes(args.folder, catalogue, args.split)
    app = Recommender(catalogue)
    no_lift = Recommender(catalogue, quality_lift=0)
    popular = sorted(catalogue.movies, key=lambda m: -m.votes)[: TOP + 1]

    def with_engine(engine):
        return lambda seed: [i for i, _ in engine.ranked(catalogue.movies[seed], TOP)]

    methods = {
        "Notebook (first version)": original_method(path),
        "App, similarity only": with_engine(no_lift),
        "App": with_engine(app),
        "Most-voted movies for everyone": lambda s: [m.index for m in popular if m.index != s][
            :TOP
        ],
    }
    print(f"{len(users)} people, {sum(1 for _ in pairs(users))} starting movies")
    print("| Method | Liked per 10 shown | At least one liked | Different movies shown |")
    print("| --- | --- | --- | --- |")
    for name, recommend in methods.items():
        r = measure(users, recommend)
        print(f"| {name} | {r['precision'] * TOP:.2f} | {r['hit']:.1%} | {r['different']:,} |")


if __name__ == "__main__":
    main()
