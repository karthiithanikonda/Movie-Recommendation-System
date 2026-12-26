import dataclasses
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.catalogue import Catalogue, normalise, split_genres, split_people
from backend.config import Settings
from backend.main import create_app
from backend.recommender import Recommender

IRON_MAN = 1726
TOY_STORY = 862
GOOD = {"username": "asha", "password": "long-enough-1"}


@pytest.fixture(scope="session")
def catalogue():
    return Catalogue(Settings().movies)


@pytest.fixture(scope="session")
def recommender(catalogue):
    return Recommender(catalogue)


@pytest.fixture
def make_client(tmp_path, catalogue, recommender):
    def make(tmdb=None, **changes):
        settings = dataclasses.replace(Settings(), database=tmp_path / "test.db", **changes)
        return TestClient(create_app(settings, catalogue, recommender, tmdb))

    return make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def member(client):
    assert client.post("/api/register", json=GOOD).status_code == 201
    return client


def titles(movies):
    return [m["title"] for m in movies]


# ---------- data ----------


def test_catalogue_is_complete(catalogue):
    assert len(catalogue.movies) == len(catalogue.by_id) == 4803
    assert catalogue.years == (1916, 2017)


def test_genres_with_spaces_stay_whole():
    assert split_genres("Action Science Fiction TV Movie") == [
        "Action", "Science Fiction", "TV Movie",
    ]  # fmt: skip


def test_actor_names_are_recovered(catalogue):
    names = split_people(["Dwayne Johnson Billy Bob Thornton"], {"Billy Bob Thornton"})
    assert names == [["Dwayne Johnson", "Billy Bob Thornton"]]
    assert "Robert Downey Jr." in catalogue.by_id[IRON_MAN].cast
    assert all(len(m.cast) <= 5 for m in catalogue.movies)
    for m in catalogue.movies:
        assert "\\u" not in " ".join([*m.cast, *m.writers, m.director, m.title])


def test_normalise():
    assert normalise("WALL·E") == normalise("wall-e") == "wall e"
    assert normalise("Amélie & Æon") == "amelie and aeon"


# ---------- search ----------


@pytest.mark.parametrize(
    ("query", "title"),
    [
        ("iron man", "Iron Man"),
        ("avatr", "Avatar"),
        ("spiderman", "Spider-Man"),
        ("inceptoin", "Inception"),
        ("the dark knigt", "The Dark Knight"),
        ("amelie", "Amélie"),
    ],
)
def test_search_finds_the_movie_first(client, query, title):
    assert client.get("/api/suggest", params={"q": query}).json()["movies"][0]["title"] == title


@pytest.mark.parametrize("query", ["", "   ", "!!!", "zzzzqqqq", "3 idiots", "<script>"])
def test_search_with_no_match(client, query):
    answer = client.get("/api/suggest", params={"q": query})
    assert answer.status_code == 200
    assert "Insidious: Chapter 3" not in titles(answer.json()["movies"])


def test_search_finds_people(client):
    people = client.get("/api/suggest?q=tarantino").json()["people"]
    assert people[0]["name"] == "Quentin Tarantino"
    found = client.get("/api/movies", params={"person": "Quentin Tarantino"}).json()
    assert found["total"] == people[0]["movies"]


def test_filters_work_together(client):
    answer = client.get(
        "/api/movies?genre=Science Fiction&year_from=1990&year_to=1999&min_rating=7&sort=rating"
    ).json()
    assert 0 < answer["total"] < 100
    for m in answer["movies"]:
        assert "Science Fiction" in m["genres"]
        assert 1990 <= m["year"] <= 1999
        assert m["rating"] >= 7


def test_pages_cover_every_movie_once(client):
    first = client.get("/api/movies?genre=Western").json()
    seen = []
    for page in range(1, first["pages"] + 1):
        seen += client.get(f"/api/movies?genre=Western&page={page}").json()["movies"]
    assert len({m["id"] for m in seen}) == len(seen) == first["total"]


@pytest.mark.parametrize("query", ["page=0", "sort=wrong", "min_rating=11", "year_from=abc"])
def test_bad_filters_are_refused(client, query):
    assert client.get(f"/api/movies?{query}").status_code == 422


# ---------- recommendations ----------


def test_similar_movies_have_reasons(client):
    movies = client.get(f"/api/movies/{IRON_MAN}/similar").json()["movies"]
    assert len(movies) == 10
    assert set(titles(movies)[:2]) == {"Iron Man 2", "Iron Man 3"}
    assert "Iron Man" not in titles(movies)
    assert "Also directed by Jon Favreau" in movies[0]["reasons"]


def test_mix_uses_every_movie(client):
    movies = client.post("/api/mix", json={"movies": [IRON_MAN, TOY_STORY]}).json()["movies"]
    reasons = {m["reasons"][0] for m in movies}
    assert reasons == {"Because you like Iron Man", "Because you like Toy Story"}
    assert not {IRON_MAN, TOY_STORY} & {m["id"] for m in movies}


@pytest.mark.parametrize(("ids", "status"), [([], 422), ([1, 2, 3, 4, 5, 6], 422), ([-1], 404)])
def test_bad_mix_is_refused(client, ids, status):
    assert client.post("/api/mix", json={"movies": ids}).status_code == status


def test_every_movie_can_be_recommended_from(catalogue, recommender):
    for movie in catalogue.movies[::60]:
        found = recommender.similar(movie, 10)
        assert movie.id not in {m["id"] for m in found}


def test_recommendations_are_fast(catalogue, recommender):
    start = time.perf_counter()
    for movie in catalogue.movies[:50]:
        recommender.similar(movie, 18)
    assert (time.perf_counter() - start) / 50 < 0.1


# ---------- accounts ----------


def test_account_from_start_to_end(member):
    assert member.get("/api/meta").json()["user"] == {"username": "asha"}
    member.post("/api/logout")
    assert member.get("/api/me/library").status_code == 401
    wrong = GOOD | {"password": "not-the-password"}
    assert member.post("/api/login", json=wrong).status_code == 401
    assert member.post("/api/login", json=GOOD).status_code == 200
    assert member.delete("/api/me").status_code == 204
    assert member.post("/api/login", json=GOOD).status_code == 401


def test_logout_ends_the_session_on_the_server(member):
    token = member.cookies["session"]
    member.post("/api/logout")
    member.cookies.set("session", token)
    assert member.get("/api/me/library").status_code == 401


def test_username_is_unique_in_any_case(member):
    assert member.post("/api/register", json=GOOD | {"username": "ASHA"}).status_code == 409


@pytest.mark.parametrize(
    "change", [{"username": "ab"}, {"username": "a b c"}, {"password": "short"}]
)
def test_bad_sign_up_is_refused(client, change):
    assert client.post("/api/register", json=GOOD | change).status_code == 422


def test_password_and_token_are_not_stored_as_text(member, tmp_path):
    member.get("/api/meta")
    stored = b"".join(p.read_bytes() for p in tmp_path.glob("test.db*"))
    assert GOOD["password"].encode() not in stored
    assert member.cookies["session"].encode() not in stored


def test_password_guessing_is_slowed_down(client):
    codes = [client.post("/api/login", json=GOOD).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_other_websites_cannot_send_changes(member):
    headers = {"Origin": "https://evil.example"}
    assert member.delete("/api/me", headers=headers).status_code == 403
    assert member.get("/api/me/library").status_code == 200


# ---------- my movies ----------


def test_ratings_shape_the_suggestions(member):
    assert member.get("/api/me/library").json()["recommended"] == []
    member.put(f"/api/me/ratings/{IRON_MAN}", json={"stars": 2})
    member.put(f"/api/me/ratings/{IRON_MAN}", json={"stars": 5})
    library = member.get("/api/me/library").json()
    assert library["rated"][0]["stars"] == 5
    assert library["recommended"][0]["reasons"][0] == "Because you like Iron Man"
    assert IRON_MAN not in {m["id"] for m in library["recommended"]}
    member.put(f"/api/me/ratings/{IRON_MAN}", json={"stars": 1})
    assert member.get("/api/me/library").json()["recommended"] == []
    member.delete(f"/api/me/ratings/{IRON_MAN}")
    assert member.get("/api/me/library").json()["rated"] == []


def test_watchlist(member):
    for movie_id in (IRON_MAN, TOY_STORY, TOY_STORY):
        assert member.put(f"/api/me/watchlist/{movie_id}").status_code == 204
    assert titles(member.get("/api/me/library").json()["watchlist"]) == ["Toy Story", "Iron Man"]
    assert member.get(f"/api/movies/{IRON_MAN}").json()["mine"]["watchlist"] is True
    member.delete(f"/api/me/watchlist/{IRON_MAN}")
    assert titles(member.get("/api/me/library").json()["watchlist"]) == ["Toy Story"]


def test_accounts_are_separate(member, make_client):
    member.put(f"/api/me/watchlist/{IRON_MAN}")
    other = make_client()
    other.post("/api/register", json=GOOD | {"username": "ravi"})
    assert other.get("/api/me/library").json()["watchlist"] == []


@pytest.mark.parametrize("stars", [0, 6, "x", None])
def test_bad_stars_are_refused(member, stars):
    path = f"/api/me/ratings/{IRON_MAN}"
    assert member.put(path, json={"stars": stars}).status_code == 422


def test_saving_needs_an_account(client):
    assert client.put(f"/api/me/watchlist/{IRON_MAN}").status_code == 401


# ---------- posters ----------


def test_no_posters_without_a_key(client):
    assert client.get("/api/meta").json()["posters"] is False
    assert client.get(f"/api/posters/{IRON_MAN}").status_code == 404


def test_posters_with_a_key(make_client):
    calls = []

    def answer(request):
        calls.append(request)
        if str(TOY_STORY) in request.url.path:
            return httpx.Response(500)
        return httpx.Response(200, json={"poster_path": "/abc.jpg"})

    tmdb = httpx.Client(base_url="https://tmdb.test/3", transport=httpx.MockTransport(answer))
    client = make_client(tmdb, tmdb_key="secret-key")
    for _ in range(2):
        reply = client.get(f"/api/posters/{IRON_MAN}", follow_redirects=False)
        assert reply.headers["location"] == "https://image.tmdb.org/t/p/w342/abc.jpg"
    assert len(calls) == 1  # the second answer comes from the database
    assert client.get(f"/api/posters/{TOY_STORY}").status_code == 404
    assert "secret-key" not in client.get("/api/meta").text


# ---------- pages ----------


@pytest.mark.parametrize("path", ["/", "/browse?genre=War", f"/movie/{IRON_MAN}", "/me"])
def test_pages_open_the_app(client, path):
    page = client.get(path)
    assert page.status_code == 200
    assert "/js/app.js" in page.text
    assert "script-src 'self'" in page.headers["content-security-policy"]


def test_unknown_addresses(client):
    assert client.get("/api/nothing").status_code == 404
    assert client.get("/js/nothing.js").status_code == 404
    assert client.get("/api/movies/999999999").status_code == 404
    assert client.get("/js/..%2f..%2fbackend/main.py").status_code == 404
