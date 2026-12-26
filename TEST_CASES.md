# Test cases

**134 of 134 test cases pass.** Run on 26 December 2026 with Python 3.13.18 on Linux.

This file is written by `python scripts/test_report.py`, which runs every test. The tests
are in `backend/tests`.

## Data

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 1 | Catalogue is complete |  | Pass |
| 2 | Genres with spaces stay whole |  | Pass |
| 3 | Actor names are recovered |  | Pass |
| 4 | Normalise |  | Pass |

## Search

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 5 | Search finds the movie first | `'iron man', 'Iron Man'` | Pass |
| 6 | Search finds the movie first | `'avatr', 'Avatar'` | Pass |
| 7 | Search finds the movie first | `'spiderman', 'Spider-Man'` | Pass |
| 8 | Search finds the movie first | `'inceptoin', 'Inception'` | Pass |
| 9 | Search finds the movie first | `'the dark knigt', 'The Dark Knight'` | Pass |
| 10 | Search finds the movie first | `'amelie', 'Amélie'` | Pass |
| 11 | Search with no match | `''` | Pass |
| 12 | Search with no match | `'   '` | Pass |
| 13 | Search with no match | `'!!!'` | Pass |
| 14 | Search with no match | `'zzzzqqqq'` | Pass |
| 15 | Search with no match | `'3 idiots'` | Pass |
| 16 | Search with no match | `'<script>'` | Pass |
| 17 | Search finds people |  | Pass |
| 18 | Filters work together |  | Pass |
| 19 | Pages cover every movie once |  | Pass |
| 20 | Bad filters are refused | `'page=0'` | Pass |
| 21 | Bad filters are refused | `'sort=wrong'` | Pass |
| 22 | Bad filters are refused | `'min_rating=11'` | Pass |
| 23 | Bad filters are refused | `'year_from=abc'` | Pass |

## Recommendations

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 24 | Similar movies have reasons |  | Pass |
| 25 | Mix uses every movie |  | Pass |
| 26 | Bad mix is refused | `[], 422` | Pass |
| 27 | Bad mix is refused | `[1, 2, 3, 4, 5, 6], 422` | Pass |
| 28 | Bad mix is refused | `[-1], 404` | Pass |
| 29 | Every movie can be recommended from |  | Pass |
| 30 | Recommendations are fast |  | Pass |
| 31 | Suggestions are the same each time |  | Pass |
| 32 | A series is found |  | Pass |
| 33 | Similar limit | `0, 422` | Pass |
| 34 | Similar limit | `1, 200` | Pass |
| 35 | Similar limit | `50, 200` | Pass |
| 36 | Similar limit | `51, 422` | Pass |
| 37 | The same movie twice counts once |  | Pass |
| 38 | Disliked movies push similar ones down |  | Pass |
| 39 | A movie with no information does not break |  | Pass |
| 40 | One director does not fill the list |  | Pass |
| 41 | Suggestions can be narrowed | `{'genre': 'Comedy'}` | Pass |
| 42 | Suggestions can be narrowed | `{'year_from': 2010}` | Pass |
| 43 | Suggestions can be narrowed | `{'max_runtime': 90}` | Pass |
| 44 | Suggestions can be narrowed | `{'genre': 'Animation', 'year_from': 2000, 'max_runtime': ...` | Pass |
| 45 | Narrowing to nothing gives an empty list |  | Pass |
| 46 | Surprise is a well rated movie |  | Pass |

## Accounts

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 47 | Account from start to end |  | Pass |
| 48 | Logout ends the session on the server |  | Pass |
| 49 | Username is unique in any case |  | Pass |
| 50 | Bad sign up is refused | `{'username': 'ab'}` | Pass |
| 51 | Bad sign up is refused | `{'username': 'a b c'}` | Pass |
| 52 | Bad sign up is refused | `{'password': 'short'}` | Pass |
| 53 | Password and token are not stored as text |  | Pass |
| 54 | Password guessing is slowed down |  | Pass |
| 55 | Other websites cannot send changes |  | Pass |

## My movies

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 56 | Ratings shape the suggestions |  | Pass |
| 57 | Watchlist |  | Pass |
| 58 | Accounts are separate |  | Pass |
| 59 | Bad stars are refused | `0` | Pass |
| 60 | Bad stars are refused | `6` | Pass |
| 61 | Bad stars are refused | `'x'` | Pass |
| 62 | Bad stars are refused | `None` | Pass |
| 63 | Saving needs an account |  | Pass |

## Posters

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 64 | No posters without a key |  | Pass |
| 65 | Posters with a key |  | Pass |

## Pages

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 66 | Pages open the app | `'/'` | Pass |
| 67 | Pages open the app | `'/browse?genre=War'` | Pass |
| 68 | Pages open the app | `'/movie/1726'` | Pass |
| 69 | Pages open the app | `'/me'` | Pass |
| 70 | Unknown addresses |  | Pass |

## In the browser

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 71 | Pick movies and get suggestions |  | Pass |
| 72 | Picks survive reload and back |  | Pass |
| 73 | Narrowed suggestions stay in the link |  | Pass |
| 74 | Copy link |  | Pass |
| 75 | Surprise opens a movie with a trailer link |  | Pass |
| 76 | Only five movies can be picked |  | Pass |
| 77 | Search with the keyboard |  | Pass |
| 78 | Search without a match says so |  | Pass |
| 79 | Search text is never run as code |  | Pass |
| 80 | Filters change the list and can be cleared |  | Pass |
| 81 | Pages forward and back |  | Pass |
| 82 | Saving asks for login then returns |  | Pass |
| 83 | Watchlist rating and personal suggestions |  | Pass |
| 84 | Wrong password shows a message |  | Pass |
| 85 | Log out |  | Pass |
| 86 | Delete account needs a tick |  | Pass |
| 87 | Login never sends people to another website |  | Pass |
| 88 | Wrong address shows a way home | `'/movie/999999999'` | Pass |
| 89 | Wrong address shows a way home | `'/no-such-page'` | Pass |
| 90 | Pages fit a phone | `'/'` | Pass |
| 91 | Pages fit a phone | `'/?mix=27205,603'` | Pass |
| 92 | Pages fit a phone | `'/browse'` | Pass |
| 93 | Pages fit a phone | `'/movie/1726'` | Pass |
| 94 | Pages fit a phone | `'/register'` | Pass |
| 95 | Server stopped shows a clear message |  | Pass |

## The whole dataset

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 96 | Every movie has usable facts |  | Pass |
| 97 | Every title can be found by typing it |  | Pass |
| 98 | No actor words are lost |  | Pass |
| 99 | Every reason is true |  | Pass |
| 100 | Every shelf is full |  | Pass |

## Search and filters

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 101 | Search ignores case spaces and signs | `'IRON MAN'` | Pass |
| 102 | Search ignores case spaces and signs | `'  iron   man '` | Pass |
| 103 | Search ignores case spaces and signs | `'ironman'` | Pass |
| 104 | Search ignores case spaces and signs | `'Iron-Man!'` | Pass |
| 105 | Strange search text is safe | `'%'` | Pass |
| 106 | Strange search text is safe | `"' OR 1=1 --"` | Pass |
| 107 | Strange search text is safe | `'\\'` | Pass |
| 108 | Strange search text is safe | `'💥'` | Pass |
| 109 | Strange search text is safe | `'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa...` | Pass |
| 110 | Strange search text is safe | `'日本'` | Pass |
| 111 | Very long search is refused |  | Pass |
| 112 | Person search ignores case |  | Pass |
| 113 | Sort order | `'rating', 'rating', True` | Pass |
| 114 | Sort order | `'newest', 'year', True` | Pass |
| 115 | Sort order | `'oldest', 'year', False` | Pass |
| 116 | Language filter |  | Pass |
| 117 | Filters without a match | `{'year_from': 2010, 'year_to': 2000}` | Pass |
| 118 | Filters without a match | `{'genre': 'Nothing'}` | Pass |
| 119 | Filters without a match | `{'person': 'Nobody At All'}` | Pass |
| 120 | Page after the last is empty |  | Pass |

## Accounts and safety

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 121 | Same password is stored differently |  | Pass |
| 122 | Password with other letters |  | Pass |
| 123 | Login does not say which part is wrong |  | Pass |
| 124 | Cookie is protected |  | Pass |
| 125 | Old sessions stop working |  | Pass |
| 126 | Made up session is refused |  | Pass |
| 127 | Deleting an account removes its data |  | Pass |
| 128 | Saved data survives a restart |  | Pass |
| 129 | Many changes at the same time |  | Pass |
| 130 | Wrong tries are forgotten after a while |  | Pass |
| 131 | Rating an unknown movie |  | Pass |

## Settings and posters

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 132 | Env file is read |  | Pass |
| 133 | Poster service offline then back |  | Pass |
| 134 | Bad poster address is ignored |  | Pass |
