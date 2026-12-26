"""Accounts, ratings and watchlists in SQLite."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SESSION_SECONDS = 30 * 24 * 3600
POSTER_SECONDS = 30 * 24 * 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password TEXT NOT NULL,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL,
    stars INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5),
    changed INTEGER NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);
CREATE TABLE IF NOT EXISTS watchlist (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL,
    added INTEGER NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);
CREATE TABLE IF NOT EXISTS posters (
    movie_id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    fetched INTEGER NOT NULL
);
"""


class NameTaken(Exception):
    pass


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5, maxmem=2**26)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt, expected = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), expected)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)
            db.execute("DELETE FROM sessions WHERE expires < ?", (int(time.time()),))
        # Checked when the name is unknown, so both cases take the same time.
        self._nobody = hash_password(secrets.token_hex(8))

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def create_user(self, username: str, password: str) -> int:
        try:
            with self._open() as db:
                return db.execute(
                    "INSERT INTO users (username, password, created) VALUES (?, ?, ?)",
                    (username, hash_password(password), int(time.time())),
                ).lastrowid
        except sqlite3.IntegrityError as error:
            raise NameTaken from error

    def check_login(self, username: str, password: str) -> int | None:
        with self._open() as db:
            row = db.execute(
                "SELECT id, password FROM users WHERE username = ?", (username,)
            ).fetchone()
        correct = password_matches(password, row["password"] if row else self._nobody)
        return row["id"] if row and correct else None

    def delete_user(self, user_id: int) -> None:
        with self._open() as db:
            db.execute("DELETE FROM users WHERE id = ?", (user_id,))

    def start_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        with self._open() as db:
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, ?)",
                (_token_hash(token), user_id, int(time.time()) + SESSION_SECONDS),
            )
        return token

    def session_user(self, token: str) -> dict | None:
        with self._open() as db:
            row = db.execute(
                "SELECT users.id, username FROM sessions JOIN users ON users.id = user_id"
                " WHERE token = ? AND expires > ?",
                (_token_hash(token), int(time.time())),
            ).fetchone()
        return dict(row) if row else None

    def end_session(self, token: str) -> None:
        with self._open() as db:
            db.execute("DELETE FROM sessions WHERE token = ?", (_token_hash(token),))

    def ratings(self, user_id: int) -> dict[int, int]:
        """Movie id to stars, newest first."""
        with self._open() as db:
            rows = db.execute(
                "SELECT movie_id, stars FROM ratings WHERE user_id = ?"
                " ORDER BY changed DESC, rowid DESC",
                (user_id,),
            )
            return {r["movie_id"]: r["stars"] for r in rows}

    def rate(self, user_id: int, movie_id: int, stars: int) -> None:
        with self._open() as db:
            db.execute(
                "INSERT INTO ratings VALUES (?, ?, ?, ?) ON CONFLICT DO UPDATE"
                " SET stars = excluded.stars, changed = excluded.changed",
                (user_id, movie_id, stars, int(time.time())),
            )

    def unrate(self, user_id: int, movie_id: int) -> None:
        with self._open() as db:
            db.execute(
                "DELETE FROM ratings WHERE user_id = ? AND movie_id = ?", (user_id, movie_id)
            )

    def watchlist(self, user_id: int) -> list[int]:
        with self._open() as db:
            rows = db.execute(
                "SELECT movie_id FROM watchlist WHERE user_id = ? ORDER BY added DESC, rowid DESC",
                (user_id,),
            )
            return [r["movie_id"] for r in rows]

    def watch_later(self, user_id: int, movie_id: int) -> None:
        with self._open() as db:
            db.execute(
                "INSERT OR IGNORE INTO watchlist VALUES (?, ?, ?)",
                (user_id, movie_id, int(time.time())),
            )

    def unwatch(self, user_id: int, movie_id: int) -> None:
        with self._open() as db:
            db.execute(
                "DELETE FROM watchlist WHERE user_id = ? AND movie_id = ?", (user_id, movie_id)
            )

    def poster(self, movie_id: int) -> str | None:
        """The saved poster path. "" means TMDB has none, None means not asked yet."""
        with self._open() as db:
            row = db.execute(
                "SELECT path FROM posters WHERE movie_id = ? AND fetched > ?",
                (movie_id, int(time.time()) - POSTER_SECONDS),
            ).fetchone()
        return row["path"] if row else None

    def save_poster(self, movie_id: int, path: str) -> None:
        with self._open() as db:
            db.execute(
                "INSERT OR REPLACE INTO posters VALUES (?, ?, ?)",
                (movie_id, path, int(time.time())),
            )
