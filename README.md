# Movie Recommendation System

Type the name of a movie and get ten similar ones. The notebook compares 4,803 movies by genre, keywords, tagline, cast and director.

## Example

Input: `iron man`

First results: Iron Man, Iron Man 2, Iron Man 3, Avengers: Age of Ultron, The Avengers, Captain America: Civil War

## How it works

1. The five text features of each movie are joined into one text. Missing values become empty text.
2. `TfidfVectorizer` turns the texts into 17,318 numeric features.
3. Cosine similarity compares every movie with every other movie.
4. `difflib` finds the closest title, so small spelling mistakes are allowed.
5. The movies with the highest similarity are printed.

## Run it

1. Download this repository.
2. Install the packages: `pip install jupyter numpy pandas scikit-learn`
3. Put the movie data next to the notebook and name it `movies (3).csv`. The file is not in this repository. It needs the columns `index`, `title`, `genres`, `keywords`, `tagline`, `cast` and `director`.
4. Run `jupyter notebook movies_recommedation.ipynb`.

## Limits

- Recommendations use the movie descriptions only, not ratings or what other people watched.
- A very different spelling can match the wrong title.
- The searched movie itself appears first in the list.

## Built with

Python, pandas, NumPy, scikit-learn, Jupyter Notebook
