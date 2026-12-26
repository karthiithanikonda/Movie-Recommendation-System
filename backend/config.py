import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_env_file(path: Path) -> None:
    """Load KEY=value lines. Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, found, value = line.partition("=")
        if found and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(frozen=True)
class Settings:
    movies: Path = ROOT / "data" / "movies.csv"
    database: Path = ROOT / "data" / "app.db"
    frontend: Path = ROOT / "frontend"
    tmdb_key: str = ""
    secure_cookies: bool = False
    port: int = 8060

    @classmethod
    def load(cls) -> "Settings":
        read_env_file(ROOT / ".env")
        return cls(
            database=Path(os.environ.get("DATABASE_PATH") or ROOT / "data" / "app.db"),
            tmdb_key=os.environ.get("TMDB_API_KEY", ""),
            secure_cookies=os.environ.get("SECURE_COOKIES") == "1",
            port=int(os.environ.get("PORT") or 8060),
        )
