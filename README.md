# Movie Recommendation System

A web app that suggests movies. Pick up to five movies you love, and it finds similar ones among 4,803 movies and says why each one fits.

![Suggestions for Inception, The Matrix and Interstellar](docs/suggestions.png)

## What it does

- **Suggestions from one to five movies**, each with reasons such as "Also directed by Christopher Nolan"
- **Narrow the suggestions** by genre, year and length, and copy a link to share the list
- **Surprise me** opens a random well-rated movie, and each movie has a trailer link
- **Search** for movies and people. Small spelling mistakes are fine: "inceptoin" finds Inception
- **Browse** by genre, decade, rating and language
- **Movie pages** with the story, cast, director, budget and similar movies
- **Accounts** with a watchlist, star ratings and suggestions based on your ratings
- Works on phones, with the keyboard, and in light and dark mode

![A movie page](docs/movie.png)

## Run it

You need [Python 3.11 or newer](https://www.python.org/downloads/).

**Windows:** download the repository and double-click `Start_App.bat`. The first start installs the packages and takes a few minutes.

**Mac or Linux:**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m backend --open
```

**Docker:**

```bash
docker build -t movies .
docker run -p 8060:8060 -v movies-data:/storage movies
```

Then open http://localhost:8060. The API documentation is at http://localhost:8060/docs.

### Real posters (optional)

The app draws its own posters. To show real ones, get a free key from [TMDB](https://www.themoviedb.org/settings/api), copy `.env.example` to `.env`, and put the key after `TMDB_API_KEY=`. Keep `.env` private. Git already ignores it.

## How the suggestions work

1. Eight fields of each movie become numbers with TF-IDF, one field at a time: title, genres, keywords, story, tagline, cast, director and writers. Names stay whole, so "Tom Hanks" does not match "Tom Hardy".
2. Each field has a weight. The weighted fields form one vector for each movie.
3. Cosine similarity finds the closest movies. Well-known and well-rated movies get a small lift.
4. One director gets at most three places near the top, so the list has variety.
5. For several movies, the app averages the similarities. A low rating pushes similar movies down.

The [notebook](notebooks/movies_recommendation.ipynb) is the first version of this project. It joins all fields into one text and compares that.

### Does it work better than the first version?

I compared both with real ratings from [MovieLens](https://grouplens.org/datasets/movielens/latest/). For a movie that a person liked (4 stars or more), each method suggests ten movies. The table counts how many of those the same person also liked.

| Method | Liked per 10 shown | At least one liked | Different movies shown |
| --- | --- | --- | --- |
| Notebook (first version) | 0.51 | 32.1% | 3,389 |
| App, similarity only | 0.62 | 37.4% | 3,363 |
| **App** | **1.30** | **59.5%** | **2,236** |
| Most-voted movies for everyone | 0.92 | 32.0% | 11 |

- The weights were chosen with one half of the people. These numbers come from the other half: 299 people and 2,894 starting movies.
- People rate only some of the movies they would like, so use the numbers to compare methods, not as accuracy.
- Part of the gain comes from the lift for well-known movies, which people are more likely to have rated.

To repeat it, download `ml-latest-small` and run `python scripts/evaluate.py path/to/ml-latest-small`.

## Project structure

```
backend/        FastAPI server
  catalogue.py    loads the data, search and filters
  recommender.py  suggestions and reasons
  store.py        accounts, ratings and watchlists (SQLite)
  main.py         API and security rules
  tests/          automatic tests
frontend/       HTML, CSS and JavaScript, with no build step
data/           the movie dataset
notebooks/      the first version
scripts/        the quality measurement
```

## Main API addresses

| Address | What it returns |
| --- | --- |
| `GET /api/suggest?q=` | Quick search |
| `GET /api/movies` | Filtered list, in pages |
| `GET /api/movies/{id}` | One movie and similar movies |
| `POST /api/mix` | Suggestions from one to five movies |
| `GET /api/surprise` | A random well-rated movie |
| `POST /api/register`, `/api/login`, `/api/logout` | Accounts |
| `GET /api/me/library` | Watchlist, ratings and personal suggestions |

## Tests

```bash
pip install -r requirements-dev.txt
playwright install chromium
pytest
ruff check .
```

There are 134 test cases, 25 of them in a real browser. [TEST_CASES.md](TEST_CASES.md) lists each one with its result. GitHub runs them on Windows and Linux after every change.

## Security

Passwords are stored as salted scrypt hashes. Login cookies cannot be read by scripts, repeated wrong passwords are blocked for a few minutes, and changes sent from other websites are refused. If you put the app on the internet, use HTTPS and set `SECURE_COOKIES=1`.

## Limits

- The dataset ends in early 2017, so newer movies are missing. Few movies are not in English.
- The dataset lists actors without separators. The app works out where each name starts and ends, and is sometimes wrong for less known actors.
- The dataset names one director for each movie, so co-directors are missing.
- There is no password reset, because the app does not collect email addresses.

## Credits

- Movie data: TMDB 5000 dataset, from [The Movie Database](https://www.themoviedb.org/). This product uses the TMDB API but is not endorsed or certified by TMDB.
- Ratings for the measurement: F. Maxwell Harper and Joseph A. Konstan. 2015. The MovieLens Datasets: History and Context. ACM Transactions on Interactive Intelligent Systems 5, 4. The ratings are not in this repository.
- Font: Archivo, under the SIL Open Font License (`frontend/fonts/OFL.txt`).

## Built with

Python, FastAPI, scikit-learn, pandas, SQLite, JavaScript, HTML and CSS
