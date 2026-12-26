"""Unusual input, checks over the whole dataset, and things that go wrong."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from backend.config import read_env_file
from backend.main import Attempts
from backend.store import hash_password, password_matches
from backend.tests.conftest import GOOD

IRON_MAN = 1726
TOY_STORY = 862


def get(client, path, **params):
    answer = client.get(path, params=params)
    assert answer.status_code == 200
    return answer.json()


# ---------- the whole dataset ----------


def test_every_movie_has_usable_facts(catalogue):
    for m in catalogue.movies:
        assert m.title and m.search_key
        assert 0 <= m.rating <= 10 and m.votes >= 0
        assert m.runtime is None or m.runtime > 0
        assert set(m.genres) <= set(catalogue.genres)
        assert m.homepage == "" or m.homepage.startswith("http")


def test_every_title_can_be_found_by_typing_it(catalogue):
    missing = [m.title for m in catalogue.movies if m not in catalogue.search(m.title)]
    assert missing == []


def test_no_actor_words_are_lost(catalogue):
    import pandas as pd

    from backend.catalogue import _unescape
    from backend.config import Settings

    raw = pd.read_csv(Settings().movies, usecols=["cast"]).cast.fillna("")
    for m, text in zip(catalogue.movies, raw, strict=True):
        assert " ".join(m.cast).split() == _unescape(text).split()


def test_every_reason_is_true(catalogue, recommender):
    for a in catalogue.movies[::40]:
        for result in recommender.similar(a, 10):
            b = catalogue.by_id[result["id"]]
            for reason in result["reasons"]:
                kind, _, rest = reason.partition(" ")
                if kind == "Also":
                    assert a.director == b.director == rest.removeprefix("directed by ")
                elif kind == "With":
                    assert all(n in a.cast and n in b.cast for n in rest.split(" and "))
                elif kind == "Both":
                    assert set(rest.split(", ")) <= set(a.genres) & set(b.genres)
                else:
                    for word in reason.removeprefix("Shared themes: ").split(", "):
                        assert word in a.keywords.lower() and word in b.keywords.lower()


def test_every_shelf_is_full(client):
    shelves = get(client, "/api/home")["shelves"]
    assert len(shelves) == 7
    assert all(len(s["movies"]) == 12 for s in shelves)


# ---------- search and filters ----------


@pytest.mark.parametrize("query", ["IRON MAN", "  iron   man ", "ironman", "Iron-Man!"])
def test_search_ignores_case_spaces_and_signs(client, query):
    assert get(client, "/api/suggest", q=query)["movies"][0]["id"] == IRON_MAN


@pytest.mark.parametrize("query", ["%", "' OR 1=1 --", "\\", "💥", "a" * 100, "日本"])
def test_strange_search_text_is_safe(client, query):
    assert client.get("/api/suggest", params={"q": query}).status_code == 200
    assert client.get("/api/movies", params={"q": query}).status_code == 200


def test_very_long_search_is_refused(client):
    assert client.get("/api/suggest", params={"q": "a" * 101}).status_code == 422


def test_person_search_ignores_case(client):
    assert get(client, "/api/movies", person="tom hanks")["total"] > 10


@pytest.mark.parametrize(
    ("sort", "key", "descending"),
    [("rating", "rating", True), ("newest", "year", True), ("oldest", "year", False)],
)
def test_sort_order(client, sort, key, descending):
    movies = get(client, "/api/movies", genre="Drama", sort=sort)["movies"]
    values = [m[key] for m in movies]
    if sort == "rating":  # sorted by the weighted score, so check only that all are good
        assert min(values) >= 7.5
    else:
        assert values == sorted(values, reverse=descending)


def test_language_filter(client, catalogue):
    answer = get(client, "/api/movies", language="hi")
    assert answer["total"] == 19
    assert all(catalogue.by_id[m["id"]].language == "hi" for m in answer["movies"])


@pytest.mark.parametrize(
    "filters",
    [{"year_from": 2010, "year_to": 2000}, {"genre": "Nothing"}, {"person": "Nobody At All"}],
)
def test_filters_without_a_match(client, filters):
    answer = get(client, "/api/movies", **filters)
    assert answer == {"total": 0, "page": 1, "pages": 1, "movies": []}


def test_page_after_the_last_is_empty(client):
    assert get(client, "/api/movies", genre="Western", page=999)["movies"] == []


# ---------- recommendations ----------


def test_suggestions_are_the_same_each_time(client):
    first = client.get(f"/api/movies/{TOY_STORY}/similar").json()
    assert client.get(f"/api/movies/{TOY_STORY}/similar").json() == first


def test_a_series_is_found(client):
    movies = client.get(f"/api/movies/{TOY_STORY}/similar?limit=2").json()["movies"]
    assert {m["title"] for m in movies} == {"Toy Story 2", "Toy Story 3"}


@pytest.mark.parametrize(("limit", "status"), [(0, 422), (1, 200), (50, 200), (51, 422)])
def test_similar_limit(client, limit, status):
    answer = client.get(f"/api/movies/{IRON_MAN}/similar?limit={limit}")
    assert answer.status_code == status
    assert status != 200 or len(answer.json()["movies"]) == limit


def test_the_same_movie_twice_counts_once(client):
    once = client.post("/api/mix", json={"movies": [IRON_MAN]}).json()
    assert client.post("/api/mix", json={"movies": [IRON_MAN, IRON_MAN]}).json() == once


def test_disliked_movies_push_similar_ones_down(catalogue, recommender):
    iron, toy = catalogue.by_id[IRON_MAN].index, catalogue.by_id[TOY_STORY].index
    liked = recommender.for_tastes({toy: 1.0}, limit=50)
    mixed = recommender.for_tastes({toy: 1.0, iron: -1.0}, limit=50)
    assert any(m["title"].startswith("Toy Story") for m in mixed)
    assert not any(m["title"].startswith("Iron Man") for m in mixed)
    assert liked != mixed


def test_a_movie_with_no_information_does_not_break(client, catalogue):
    poorest = min(
        catalogue.movies, key=lambda m: len(m.genres) + len(m.cast) + len(m.keywords + m.overview)
    )
    assert client.get(f"/api/movies/{poorest.id}").status_code == 200


def test_one_director_does_not_fill_the_list(client, catalogue):
    inception = catalogue.search("inception", 1)[0]
    movies = client.get(f"/api/movies/{inception.id}/similar?limit=10").json()["movies"]
    assert sum(m["director"] == "Christopher Nolan" for m in movies) == 3


@pytest.mark.parametrize(
    "choice",
    [
        {"genre": "Comedy"},
        {"year_from": 2010},
        {"max_runtime": 90},
        {"genre": "Animation", "year_from": 2000, "max_runtime": 100},
    ],
)
def test_suggestions_can_be_narrowed(client, catalogue, choice):
    body = {"movies": [IRON_MAN, TOY_STORY]} | choice
    movies = client.post("/api/mix", json=body).json()["movies"]
    assert len(movies) == 24
    for m in (catalogue.by_id[m["id"]] for m in movies):
        assert choice.get("genre", m.genres[0]) in m.genres
        assert m.year >= choice.get("year_from", 0)
        assert 0 < m.runtime <= choice.get("max_runtime", 999)


def test_narrowing_to_nothing_gives_an_empty_list(client):
    body = {"movies": [IRON_MAN], "genre": "Western", "max_runtime": 1}
    assert client.post("/api/mix", json=body).json() == {"movies": []}


def test_surprise_is_a_well_rated_movie(client):
    found = [client.get("/api/surprise").json() for _ in range(20)]
    assert all(m["rating"] >= 7 and m["votes"] >= 300 for m in found)
    assert len({m["id"] for m in found}) > 5


# ---------- accounts and safety ----------


def test_same_password_is_stored_differently():
    first, second = hash_password("same-password"), hash_password("same-password")
    assert first != second
    assert password_matches("same-password", first) and password_matches("same-password", second)


def test_password_with_other_letters(client):
    account = {"username": "priya", "password": "పాస్‌వర్డ్-пароль-🎬"}
    assert client.post("/api/register", json=account).status_code == 201
    assert client.post("/api/login", json=account).status_code == 200


def test_login_does_not_say_which_part_is_wrong(member):
    wrong_password = member.post("/api/login", json=GOOD | {"password": "wrong-password"})
    unknown_name = member.post("/api/login", json=GOOD | {"username": "nobody"})
    assert wrong_password.json() == unknown_name.json()


def test_cookie_is_protected(make_client):
    answer = make_client(secure_cookies=True).post("/api/register", json=GOOD)
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie


def test_old_sessions_stop_working(member, tmp_path):
    with sqlite3.connect(tmp_path / "test.db") as db:
        db.execute("UPDATE sessions SET expires = 1")
    db.close()
    assert member.get("/api/me/library").status_code == 401


def test_made_up_session_is_refused(client):
    client.cookies.set("session", "made-up")
    assert client.get("/api/me/library").status_code == 401


def test_deleting_an_account_removes_its_data(member, tmp_path):
    member.put(f"/api/me/ratings/{IRON_MAN}", json={"stars": 4})
    member.put(f"/api/me/watchlist/{IRON_MAN}")
    member.delete("/api/me")
    db = sqlite3.connect(tmp_path / "test.db")
    for table in ("users", "sessions", "ratings", "watchlist"):
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
    db.close()


def test_saved_data_survives_a_restart(member, make_client):
    member.put(f"/api/me/watchlist/{IRON_MAN}")
    after = make_client()
    after.post("/api/login", json=GOOD)
    assert after.get("/api/me/library").json()["watchlist"][0]["id"] == IRON_MAN


def test_many_changes_at_the_same_time(member, catalogue):
    ids = [m.id for m in catalogue.movies[:40]]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda i: member.put(f"/api/me/watchlist/{i}").status_code, ids))
    assert set(codes) == {204}
    assert len(member.get("/api/me/library").json()["watchlist"]) == 40


def test_wrong_tries_are_forgotten_after_a_while(monkeypatch):
    now = [0.0]
    monkeypatch.setattr("backend.main.time.monotonic", lambda: now[0])
    tries = Attempts(2, 300)
    tries.check("a")
    tries.check("a")
    tries.check("b")  # another person is not affected
    with pytest.raises(Exception, match="Too many tries"):
        tries.check("a")
    now[0] = 301
    tries.check("a")


def test_rating_an_unknown_movie(member):
    assert member.put("/api/me/ratings/999999999", json={"stars": 5}).status_code == 404


# ---------- settings and posters ----------


def test_env_file_is_read(tmp_path, monkeypatch):
    monkeypatch.delenv("TEST_KEY", raising=False)
    monkeypatch.setenv("TEST_TAKEN", "from-system")
    file = tmp_path / ".env"
    file.write_text('# note\nTEST_KEY = "abc=1"\n\nTEST_TAKEN=from-file\n', encoding="utf-8-sig")
    read_env_file(file)
    import os

    assert os.environ.pop("TEST_KEY") == "abc=1"
    assert os.environ["TEST_TAKEN"] == "from-system"


def test_poster_service_offline_then_back(make_client):
    online = []

    def answer(request):
        if not online:
            raise httpx.ConnectError("offline")
        assert request.headers["authorization"].startswith("Bearer ")
        return httpx.Response(200, json={"poster_path": "/x.jpg"})

    tmdb = httpx.Client(base_url="https://tmdb.test/3", transport=httpx.MockTransport(answer))
    client = make_client(tmdb, tmdb_key="t" * 60)
    assert client.get(f"/api/posters/{IRON_MAN}").status_code == 404
    online.append(True)
    reply = client.get(f"/api/posters/{IRON_MAN}", follow_redirects=False)
    assert reply.headers["location"].endswith("/x.jpg")


def test_bad_poster_address_is_ignored(make_client):
    def answer(_):
        return httpx.Response(200, json={"poster_path": "/../../evil?x=1"})

    tmdb = httpx.Client(base_url="https://tmdb.test/3", transport=httpx.MockTransport(answer))
    client = make_client(tmdb, tmdb_key="key")
    assert client.get(f"/api/posters/{IRON_MAN}", follow_redirects=False).status_code == 404
