# Test cases

**124 of 124 test cases pass.** Run on 26 December 2026 with Python 3.13.18 on Linux.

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

## Accounts

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 40 | Account from start to end |  | Pass |
| 41 | Logout ends the session on the server |  | Pass |
| 42 | Username is unique in any case |  | Pass |
| 43 | Bad sign up is refused | `{'username': 'ab'}` | Pass |
| 44 | Bad sign up is refused | `{'username': 'a b c'}` | Pass |
| 45 | Bad sign up is refused | `{'password': 'short'}` | Pass |
| 46 | Password and token are not stored as text |  | Pass |
| 47 | Password guessing is slowed down |  | Pass |
| 48 | Other websites cannot send changes |  | Pass |

## My movies

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 49 | Ratings shape the suggestions |  | Pass |
| 50 | Watchlist |  | Pass |
| 51 | Accounts are separate |  | Pass |
| 52 | Bad stars are refused | `0` | Pass |
| 53 | Bad stars are refused | `6` | Pass |
| 54 | Bad stars are refused | `'x'` | Pass |
| 55 | Bad stars are refused | `None` | Pass |
| 56 | Saving needs an account |  | Pass |

## Posters

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 57 | No posters without a key |  | Pass |
| 58 | Posters with a key |  | Pass |

## Pages

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 59 | Pages open the app | `'/'` | Pass |
| 60 | Pages open the app | `'/browse?genre=War'` | Pass |
| 61 | Pages open the app | `'/movie/1726'` | Pass |
| 62 | Pages open the app | `'/me'` | Pass |
| 63 | Unknown addresses |  | Pass |

## In the browser

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 64 | Pick movies and get suggestions |  | Pass |
| 65 | Picks survive reload and back |  | Pass |
| 66 | Only five movies can be picked |  | Pass |
| 67 | Search with the keyboard |  | Pass |
| 68 | Search without a match says so |  | Pass |
| 69 | Search text is never run as code |  | Pass |
| 70 | Filters change the list and can be cleared |  | Pass |
| 71 | Pages forward and back |  | Pass |
| 72 | Saving asks for login then returns |  | Pass |
| 73 | Watchlist rating and personal suggestions |  | Pass |
| 74 | Wrong password shows a message |  | Pass |
| 75 | Log out |  | Pass |
| 76 | Delete account needs a tick |  | Pass |
| 77 | Login never sends people to another website |  | Pass |
| 78 | Wrong address shows a way home | `'/movie/999999999'` | Pass |
| 79 | Wrong address shows a way home | `'/no-such-page'` | Pass |
| 80 | Pages fit a phone | `'/'` | Pass |
| 81 | Pages fit a phone | `'/?mix=27205,603'` | Pass |
| 82 | Pages fit a phone | `'/browse'` | Pass |
| 83 | Pages fit a phone | `'/movie/1726'` | Pass |
| 84 | Pages fit a phone | `'/register'` | Pass |
| 85 | Server stopped shows a clear message |  | Pass |

## The whole dataset

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 86 | Every movie has usable facts |  | Pass |
| 87 | Every title can be found by typing it |  | Pass |
| 88 | No actor words are lost |  | Pass |
| 89 | Every reason is true |  | Pass |
| 90 | Every shelf is full |  | Pass |

## Search and filters

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 91 | Search ignores case spaces and signs | `'IRON MAN'` | Pass |
| 92 | Search ignores case spaces and signs | `'  iron   man '` | Pass |
| 93 | Search ignores case spaces and signs | `'ironman'` | Pass |
| 94 | Search ignores case spaces and signs | `'Iron-Man!'` | Pass |
| 95 | Strange search text is safe | `'%'` | Pass |
| 96 | Strange search text is safe | `"' OR 1=1 --"` | Pass |
| 97 | Strange search text is safe | `'\\'` | Pass |
| 98 | Strange search text is safe | `'💥'` | Pass |
| 99 | Strange search text is safe | `'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa...` | Pass |
| 100 | Strange search text is safe | `'日本'` | Pass |
| 101 | Very long search is refused |  | Pass |
| 102 | Person search ignores case |  | Pass |
| 103 | Sort order | `'rating', 'rating', True` | Pass |
| 104 | Sort order | `'newest', 'year', True` | Pass |
| 105 | Sort order | `'oldest', 'year', False` | Pass |
| 106 | Language filter |  | Pass |
| 107 | Filters without a match | `{'year_from': 2010, 'year_to': 2000}` | Pass |
| 108 | Filters without a match | `{'genre': 'Nothing'}` | Pass |
| 109 | Filters without a match | `{'person': 'Nobody At All'}` | Pass |
| 110 | Page after the last is empty |  | Pass |

## Accounts and safety

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 111 | Same password is stored differently |  | Pass |
| 112 | Password with other letters |  | Pass |
| 113 | Login does not say which part is wrong |  | Pass |
| 114 | Cookie is protected |  | Pass |
| 115 | Old sessions stop working |  | Pass |
| 116 | Made up session is refused |  | Pass |
| 117 | Deleting an account removes its data |  | Pass |
| 118 | Saved data survives a restart |  | Pass |
| 119 | Many changes at the same time |  | Pass |
| 120 | Wrong tries are forgotten after a while |  | Pass |
| 121 | Rating an unknown movie |  | Pass |

## Settings and posters

| No. | What is checked | Input | Result |
| --- | --- | --- | --- |
| 122 | Env file is read |  | Pass |
| 123 | Poster service offline then back |  | Pass |
| 124 | Bad poster address is ignored |  | Pass |
