"""The web server: JSON API under /api, and the front end for every other address."""

import random
import re
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .catalogue import Catalogue, Movie
from .config import Settings
from .recommender import Recommender
from .store import SESSION_SECONDS, NameTaken, Store

COOKIE = "session"
PAGE_SIZE = 24
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: https://image.tmdb.org; "
        "style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


class Account(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def simple_name(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
            raise ValueError("Use only letters, numbers, dots, dashes and underscores")
        return value


class Login(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=128)


class Stars(BaseModel):
    stars: int = Field(ge=1, le=5)


class Mix(BaseModel):
    movies: list[int] = Field(min_length=1, max_length=5)
    genre: str = ""
    year_from: int | None = Field(None, ge=1900, le=2100)
    max_runtime: int | None = Field(None, ge=1, le=1000)


class Attempts:
    """Counts recent tries, to slow down password guessing."""

    def __init__(self, most: int, seconds: int):
        self.most, self.seconds = most, seconds
        self._tries: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._tries) > 10_000:
                self._tries.clear()
            tries = self._tries[key]
            while tries and tries[0] < now - self.seconds:
                tries.popleft()
            if len(tries) >= self.most:
                raise HTTPException(429, "Too many tries. Wait a few minutes and try again.")
            tries.append(now)

    def clear(self, key: str) -> None:
        with self._lock:
            self._tries.pop(key, None)


def create_app(
    settings: Settings | None = None,
    catalogue: Catalogue | None = None,
    recommender: Recommender | None = None,
    tmdb: httpx.Client | None = None,
) -> FastAPI:
    settings = settings or Settings.load()
    catalogue = catalogue or Catalogue(settings.movies)
    recommender = recommender or Recommender(catalogue)
    store = Store(settings.database)
    tmdb = tmdb or httpx.Client(base_url="https://api.themoviedb.org/3", timeout=8)
    logins, signups = Attempts(8, 300), Attempts(10, 3600)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        tmdb.close()

    app = FastAPI(title="Movie Recommendation System", version="2.0", lifespan=lifespan)
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        origin = request.headers.get("origin")
        changes = request.method not in ("GET", "HEAD", "OPTIONS")
        if changes and origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Request from another website refused"}, 403)
        response = await call_next(request)
        if request.url.path not in ("/docs", "/openapi.json"):
            response.headers.update(HEADERS)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        else:
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    # ---------- helpers ----------

    def movie(movie_id: int) -> Movie:
        found = catalogue.by_id.get(movie_id)
        if not found:
            raise HTTPException(404, "Movie not found")
        return found

    def maybe_user(request: Request) -> dict | None:
        token = request.cookies.get(COOKIE)
        return store.session_user(token) if token else None

    def user(current: Annotated[dict | None, Depends(maybe_user)]) -> dict:
        if not current:
            raise HTTPException(401, "Log in first")
        return current

    AnyMovie = Annotated[Movie, Depends(movie)]
    User = Annotated[dict, Depends(user)]

    def log_in(response: Response, user_id: int, username: str) -> dict:
        response.set_cookie(
            COOKIE,
            store.start_session(user_id),
            max_age=SESSION_SECONDS,
            httponly=True,
            samesite="lax",
            secure=settings.secure_cookies,
        )
        return {"username": username}

    def cards(ids) -> list[dict]:
        return [catalogue.by_id[i].card() for i in ids if i in catalogue.by_id]

    # ---------- movies ----------

    @app.get("/api/health")
    def health():
        return {"status": "ok", "movies": len(catalogue.movies)}

    @app.get("/api/meta")
    def meta(current: Annotated[dict | None, Depends(maybe_user)]):
        """What the front end needs once, when it starts."""
        return {
            "movies": len(catalogue.movies),
            "genres": catalogue.genres,
            "languages": catalogue.languages,
            "years": catalogue.years,
            "posters": bool(settings.tmdb_key),
            "user": {"username": current["username"]} if current else None,
        }

    popular = sorted(catalogue.movies, key=lambda m: -m.popularity)
    best = sorted(catalogue.movies, key=lambda m: -m.score)

    def shelf(title: str, link: str | None, movies) -> dict:
        return {"title": title, "link": link, "movies": [m.card() for m in movies][:12]}

    foreign = [m for m in best if m.language not in ("en", "xx")]
    shelves = [
        shelf("Popular", "/browse?sort=popular", popular),
        shelf("Highest rated", "/browse?sort=rating", best),
        # The language filter takes one language, so this shelf has no "See all" page.
        shelf("Not in English", None, foreign),
    ]
    for name in ("Animation", "Thriller", "Romance", "Documentary"):
        link = f"/browse?genre={name}&sort=rating"
        shelves.append(shelf(name, link, [m for m in best if name in m.genres]))

    @app.get("/api/home")
    def home():
        return {"shelves": shelves}

    @app.get("/api/suggest")
    def suggest(q: Annotated[str, Query(max_length=100)] = ""):
        """Quick results while someone types."""
        movies = catalogue.search(q, 7)
        return {"movies": [m.card() for m in movies], "people": catalogue.people(q)}

    @app.get("/api/movies")
    def movies(
        q: Annotated[str, Query(max_length=100)] = "",
        genre: str = "",
        person: Annotated[str, Query(max_length=100)] = "",
        language: str = "",
        year_from: Annotated[int | None, Query(ge=1900, le=2100)] = None,
        year_to: Annotated[int | None, Query(ge=1900, le=2100)] = None,
        min_rating: Annotated[float, Query(ge=0, le=10)] = 0,
        sort: Literal["match", "popular", "rating", "newest", "oldest", "title"] = "popular",
        page: Annotated[int, Query(ge=1, le=1000)] = 1,
    ):
        found = catalogue.filter(
            q=q,
            genre=genre,
            person=person,
            language=language,
            year_from=year_from,
            year_to=year_to,
            min_rating=min_rating,
            sort=sort,
        )
        start = (page - 1) * PAGE_SIZE
        return {
            "total": len(found),
            "page": page,
            "pages": max(1, -(-len(found) // PAGE_SIZE)),
            "movies": [m.card() for m in found[start : start + PAGE_SIZE]],
        }

    @app.get("/api/movies/{movie_id}")
    def movie_page(found: AnyMovie, current: Annotated[dict | None, Depends(maybe_user)]):
        mine = None
        if current:
            mine = {
                "stars": store.ratings(current["id"]).get(found.id),
                "watchlist": found.id in store.watchlist(current["id"]),
            }
        return {"movie": found.detail(), "similar": recommender.similar(found, 18), "mine": mine}

    @app.get("/api/movies/{movie_id}/similar")
    def similar(found: AnyMovie, limit: Annotated[int, Query(ge=1, le=50)] = 10):
        return {"movies": recommender.similar(found, limit)}

    @app.post("/api/mix")
    def mix(body: Mix):
        """Recommendations from one to five movies together, narrowed if asked."""
        tastes = {movie(i).index: 1.0 for i in body.movies}
        allowed = None
        if body.genre or body.year_from or body.max_runtime:
            allowed = np.array(
                [
                    (not body.genre or body.genre in m.genres)
                    and (not body.year_from or (m.year or 0) >= body.year_from)
                    and (not body.max_runtime or 0 < (m.runtime or 0) <= body.max_runtime)
                    for m in catalogue.movies
                ]
            )
        return {"movies": recommender.for_tastes(tastes, allowed=allowed)}

    surprises = [m for m in catalogue.movies if m.votes >= 300 and m.rating >= 7]

    @app.get("/api/surprise")
    def surprise():
        """One random movie that many people rated well."""
        return random.choice(surprises).card()

    @app.get("/api/posters/{movie_id}")
    def poster(found: AnyMovie):
        path = store.poster(found.id) if settings.tmdb_key else ""
        if path is None:
            path = fetch_poster(found.id)
        if not path:
            raise HTTPException(404, "No poster")
        response = RedirectResponse(f"https://image.tmdb.org/t/p/w342{path}")
        response.headers["Cache-Control"] = "private, max-age=86400"
        return response

    def fetch_poster(movie_id: int) -> str:
        """Ask TMDB. A failure is not saved, so a later visit tries again."""
        key = settings.tmdb_key
        # The long "read access token" goes in a header, the short key in the address.
        login = (
            {"headers": {"Authorization": f"Bearer {key}"}}
            if len(key) > 40
            else {"params": {"api_key": key}}
        )
        try:
            answer = tmdb.get(f"/movie/{movie_id}", **login)
            if answer.status_code != 404:
                answer.raise_for_status()
            path = answer.json().get("poster_path") or ""
        except (httpx.HTTPError, ValueError):
            return ""
        if path and not re.fullmatch(r"/[\w.-]+", path):
            return ""
        store.save_poster(movie_id, path)
        return path

    # ---------- accounts ----------

    @app.post("/api/register", status_code=201)
    def register(body: Account, request: Request, response: Response):
        signups.check(request.client.host if request.client else "")
        try:
            user_id = store.create_user(body.username, body.password)
        except NameTaken:
            raise HTTPException(409, "That username is taken. Try another one.") from None
        return log_in(response, user_id, body.username)

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        key = f"{request.client.host if request.client else ''}/{body.username.lower()}"
        logins.check(key)
        user_id = store.check_login(body.username, body.password)
        if not user_id:
            raise HTTPException(401, "The username or password is wrong.")
        logins.clear(key)
        return log_in(response, user_id, body.username)

    @app.post("/api/logout", status_code=204)
    def logout(request: Request, response: Response):
        if token := request.cookies.get(COOKIE):
            store.end_session(token)
        response.delete_cookie(COOKIE)

    @app.delete("/api/me", status_code=204)
    def delete_account(me: User, response: Response):
        store.delete_user(me["id"])
        response.delete_cookie(COOKIE)

    # ---------- my movies ----------

    @app.get("/api/me/library")
    def library(me: User):
        rated = store.ratings(me["id"])
        tastes = {
            catalogue.by_id[i].index: {1: -1.0, 2: -0.5, 3: 0.2, 4: 0.7, 5: 1.0}[stars]
            for i, stars in rated.items()
            if i in catalogue.by_id
        }
        liked = any(weight > 0 for weight in tastes.values())
        return {
            "watchlist": cards(store.watchlist(me["id"])),
            "rated": [c | {"stars": rated[c["id"]]} for c in cards(rated)],
            "recommended": recommender.for_tastes(tastes, limit=18) if liked else [],
        }

    @app.put("/api/me/ratings/{movie_id}", status_code=204)
    def rate(found: AnyMovie, body: Stars, me: User):
        store.rate(me["id"], found.id, body.stars)

    @app.delete("/api/me/ratings/{movie_id}", status_code=204)
    def unrate(found: AnyMovie, me: User):
        store.unrate(me["id"], found.id)

    @app.put("/api/me/watchlist/{movie_id}", status_code=204)
    def watch_later(found: AnyMovie, me: User):
        store.watch_later(me["id"], found.id)

    @app.delete("/api/me/watchlist/{movie_id}", status_code=204)
    def unwatch(found: AnyMovie, me: User):
        store.unwatch(me["id"], found.id)

    # ---------- front end ----------

    @app.get("/api/{path:path}", include_in_schema=False)
    def unknown_api(path: str):
        raise HTTPException(404, "Not found")

    for folder in ("css", "js", "fonts"):
        app.mount(f"/{folder}", StaticFiles(directory=settings.frontend / folder), folder)

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(settings.frontend / "favicon.svg")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        """Every page address opens the same file. The browser code picks the view."""
        return FileResponse(settings.frontend / "index.html")

    return app
