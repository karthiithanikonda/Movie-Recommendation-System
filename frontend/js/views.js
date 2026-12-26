import { del, get, post, put } from "./api.js";
import { h, toast } from "./dom.js";
import { poster } from "./poster.js";
import { searchBox } from "./search.js";

export const state = { meta: null, go: null, drawNav: null };

const plural = (n, word) => `${n.toLocaleString("en")} ${n === 1 ? word : `${word}s`}`;
const browseLink = (filters) => `/browse?${new URLSearchParams(filters)}`;
const money = (n) =>
  n >= 1e9 ? `$${(n / 1e9).toFixed(2)} billion` : n >= 1e6 ? `$${Math.round(n / 1e6)} million` : `$${n.toLocaleString("en")}`;

function card(movie, extra) {
  const facts = [movie.year, movie.rating ? `${movie.rating.toFixed(1)} / 10` : "Not rated"];
  return h("li", { class: "card" },
    h("a", { href: `/movie/${movie.id}` },
      poster(movie, { image: state.meta.posters }),
      h("strong", {}, movie.title),
      h("span", { class: "facts" }, facts.filter(Boolean).join(", ")),
    ),
    movie.reasons?.length ? h("ul", { class: "why" }, movie.reasons.slice(0, 2).map((r) => h("li", {}, r))) : null,
    extra,
  );
}

const grid = (movies, extra) => h("ul", { class: "grid" }, movies.map((m) => card(m, extra?.(m))));

function shelf({ title, link, movies }) {
  return h("section", { class: "shelf" },
    h("div", { class: "row" }, h("h2", {}, title), link && h("a", { href: link }, `See all`, h("span", { class: "hidden" }, ` ${title}`))),
    h("ul", { class: "strip", tabindex: "0", "aria-label": title }, movies.map((m) => card(m))),
  );
}

// ---------- home ----------

const MOST = 5;

export async function home(params, signal) {
  const ids = [...new Set((params.get("mix") || "").split(",").map(Number).filter(Boolean))].slice(0, MOST);
  const [page, ...picked] = await Promise.all([
    get("/home", signal),
    ...ids.map((id) => get(`/movies/${id}`, signal).then((d) => d.movie).catch((e) => { if (e.name === "AbortError") throw e; return null; })),
  ]);
  let picks = picked.filter(Boolean);
  const chosen = h("ul", { class: "picks", "aria-label": "Movies you picked" });
  const results = h("div");
  const shelves = h("div", {}, page.shelves.map(shelf));
  let run = 0;

  const choice = (label, name, options) => {
    const box = h("select", { name, onchange: () => update() }, options.map(([value, text]) => h("option", { value }, text)));
    box.value = params.get(name) || "";
    if (box.selectedIndex < 0) box.value = "";
    return { box, field: h("label", {}, label, box) };
  };
  const genre = choice("Genre", "genre", [["", "Any genre"], ...state.meta.genres.map((g) => [g, g])]);
  const since = choice("Released", "since", [["", "Any year"], ...[2010, 2000, 1990, 1980].map((y) => [String(y), `${y} or later`])]);
  const length = choice("Length", "length", [["", "Any length"], ["90", "Up to 1 h 30 min"], ["120", "Up to 2 hours"], ["150", "Up to 2 h 30 min"]]);
  const copy = h("button", { type: "button", class: "button", onclick: async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      toast("Link copied");
    } catch {
      toast("Can't copy here. Copy the address from the top of the browser.");
    }
  } }, "Copy link to this list");
  const list = h("div", { "aria-live": "polite" });
  const panel = h("section", {}, h("h2", {}, "Watch next"),
    h("form", { class: "filters", "aria-label": "Narrow the suggestions", onsubmit: (e) => e.preventDefault() },
      genre.field, since.field, length.field, copy),
    list);

  async function update(save = true) {
    const mine = ++run;
    if (save) {
      const query = new URLSearchParams();
      if (picks.length) {
        query.set("mix", picks.map((m) => m.id).join(","));
        for (const { box } of [genre, since, length]) if (box.value) query.set(box.name, box.value);
      }
      history.replaceState(null, "", picks.length ? `/?${query}`.replaceAll("%2C", ",") : "/");
    }
    chosen.replaceChildren(
      ...picks.map((m) => h("li", {},
        poster(m, { image: state.meta.posters }),
        h("button", {
          type: "button", "aria-label": `Remove ${m.title}`,
          onclick: () => { picks = picks.filter((p) => p !== m); update(); },
        }, "×"),
      )),
      ...Array.from({ length: MOST - picks.length }, () => h("li", { class: "empty", "aria-hidden": "true" })),
    );
    if (!picks.length) return results.replaceChildren();
    try {
      const { movies } = await post("/mix", {
        movies: picks.map((m) => m.id),
        genre: genre.box.value,
        year_from: Number(since.box.value) || null,
        max_runtime: Number(length.box.value) || null,
      });
      if (mine !== run) return;
      if (picks.length === 1) movies.forEach((m) => (m.reasons = m.reasons.slice(1)));
      list.replaceChildren(movies.length ? grid(movies) : h("p", {}, "No similar movie fits these choices. Try a wider one."));
      if (!panel.isConnected) results.replaceChildren(panel);
    } catch (error) {
      if (mine === run) results.replaceChildren(h("p", { class: "error" }, error.message));
    }
  }

  const add = (movie) => {
    if (picks.some((p) => p.id === movie.id)) return toast(`${movie.title} is already picked`);
    if (picks.length === MOST) return toast("You can pick five movies. Remove one first.");
    picks.push(movie);
    update();
  };

  const surprise = async () => {
    try {
      state.go(`/movie/${(await get("/surprise")).id}`);
    } catch (error) {
      toast(error.message);
    }
  };

  await update(false);
  return {
    title: "Home",
    view: [
      h("section", { class: "hero" },
        h("div", {},
          h("h1", {}, "What did you love watching?"),
          h("p", {}, `Pick up to five movies. You get suggestions from ${state.meta.movies.toLocaleString("en")} movies, with the reason for each one.`),
          searchBox({ label: "Add a movie you love", placeholder: "Type a movie, like Inception", onMovie: add }),
          h("button", { type: "button", class: "link", onclick: surprise }, "Not sure? Surprise me with a good movie"),
        ),
        chosen,
      ),
      results,
      shelves,
    ],
  };
}

// ---------- browse ----------

const SORTS = { popular: "Most popular", rating: "Highest rated", newest: "Newest", oldest: "Oldest", title: "Title A to Z" };

export async function browse(params, signal) {
  const data = await get(`/movies?${params}`, signal);
  const { genres, languages, years } = state.meta;
  const change = (values) => {
    const next = new URLSearchParams(params);
    next.delete("page");
    for (const [key, value] of Object.entries(values)) value ? next.set(key, value) : next.delete(key);
    state.go(`/browse?${next}`, { keep: true });
  };
  const select = (label, name, options) => {
    const box = h("select", { name, onchange: () => change({ [name]: box.value }) },
      options.map(([value, text]) => h("option", { value }, text)));
    box.value = params.get(name) || options[0][0];
    return h("label", {}, label, box);
  };
  const decades = [];
  for (let y = Math.floor(years[1] / 10) * 10; y >= years[0] - 9; y -= 10) decades.push(y);
  const decade = h("select", {
    name: "decade",
    onchange: () => change({ year_from: decade.value, year_to: decade.value && String(Number(decade.value) + 9) }),
  }, h("option", { value: "" }, "Any year"), decades.map((y) => h("option", { value: y }, `${y}s`)));
  decade.value = params.get("year_from") || "";

  const q = params.get("q");
  const person = params.get("person");
  const title = q ? `Results for "${q}"` : person || params.get("genre") || "All movies";
  const pageLink = (page, text) => {
    const next = new URLSearchParams(params);
    next.set("page", page);
    return h("a", { class: "button", href: `/browse?${next}` }, text);
  };

  return {
    title,
    view: [
      h("h1", { class: "page-title" }, title),
      h("form", { class: "filters", "aria-label": "Filters", onsubmit: (e) => e.preventDefault() },
        select("Genre", "genre", [["", "Any genre"], ...genres.map((g) => [g, g])]),
        h("label", {}, "Years", decade),
        select("Rating", "min_rating", [["", "Any rating"], ...[8, 7, 6, 5].map((n) => [String(n), `${n} or more`])]),
        select("Language", "language", [["", "Any language"], ...languages.map((l) => [l.code, l.name])]),
        select("Sort by", "sort", [...(q ? [["match", "Best match"]] : []), ...Object.entries(SORTS)]),
      ),
      h("p", { class: "facts", role: "status" }, plural(data.total, "movie")),
      data.total
        ? grid(data.movies)
        : h("div", { class: "empty-page" }, h("p", {}, "No movie fits these filters."), h("a", { class: "button", href: "/browse" }, "Clear filters")),
      data.pages > 1 && h("nav", { class: "pages", "aria-label": "Pages" },
        data.page > 1 && pageLink(data.page - 1, "Previous"),
        h("span", {}, `Page ${data.page} of ${data.pages}`),
        data.page < data.pages && pageLink(data.page + 1, "Next"),
      ),
    ],
  };
}

// ---------- one movie ----------

function needAccount() {
  if (state.meta.user) return false;
  toast("Log in to save movies and ratings");
  state.go(`/login?next=${encodeURIComponent(location.pathname)}`);
  return true;
}

function starPicker(movie, stars) {
  const box = h("div", { class: "stars", role: "group", "aria-label": "Your rating" });
  const draw = () => {
    box.replaceChildren(
      ...[1, 2, 3, 4, 5].map((n) => h("button", {
        type: "button", class: n <= stars ? "on" : "", "aria-pressed": String(n === stars),
        "aria-label": `${n} of 5 stars`, onclick: () => save(n === stars ? null : n),
      }, "★")),
      h("span", { class: "facts" }, stars ? "Your rating. Press it again to remove it." : "Rate this movie"),
    );
  };
  const save = async (value) => {
    if (needAccount()) return;
    try {
      await (value ? put(`/me/ratings/${movie.id}`, { stars: value }) : del(`/me/ratings/${movie.id}`));
      stars = value;
      draw();
      box.children[(value || 1) - 1].focus();
      toast(value ? `You gave ${movie.title} ${plural(value, "star")}` : "Rating removed");
    } catch (error) {
      toast(error.message);
    }
  };
  draw();
  return box;
}

function watchButton(movie, saved) {
  const text = () => (saved ? "Remove from watchlist" : "Add to watchlist");
  const button = h("button", { type: "button", class: "button", onclick: async () => {
    if (needAccount()) return;
    button.disabled = true;
    try {
      await (saved ? del : put)(`/me/watchlist/${movie.id}`);
      saved = !saved;
      button.textContent = text();
      toast(saved ? "Added to your watchlist" : "Removed from your watchlist");
    } catch (error) {
      toast(error.message);
    }
    button.disabled = false;
  } }, text());
  return button;
}

export async function movie(id, signal) {
  const { movie: m, similar, mine } = await get(`/movies/${id}`, signal);
  const person = (name) => h("a", { href: browseLink({ person: name, sort: "newest" }) }, name);
  const people = (names) => names.map((n, i) => [i ? ", " : null, person(n)]);
  const fact = (name, ...value) => h("div", {}, h("dt", {}, name), h("dd", {}, ...value));
  const length = m.runtime && `${Math.floor(m.runtime / 60)} h ${m.runtime % 60} min`;

  return {
    title: m.title,
    view: [
      h("article", { class: "movie" },
        poster(m, { image: state.meta.posters, large: true }),
        h("div", {},
          h("h1", {}, m.title),
          h("p", { class: "facts" }, [m.year, length, m.language].filter(Boolean).join(", ")),
          m.tagline && h("p", { class: "tagline" }, m.tagline),
          h("p", { class: "overview" }, m.overview || "This movie has no description in the dataset."),
          h("ul", { class: "tags", "aria-label": "Genres" }, m.genres.map((g) => h("li", {}, h("a", { href: browseLink({ genre: g, sort: "rating" }) }, g)))),
          h("div", { class: "actions" },
            watchButton(m, mine?.watchlist),
            h("a", { class: "button", href: `/?mix=${m.id}` }, "Mix with other movies"),
            h("a", {
              class: "button", target: "_blank", rel: "noopener noreferrer",
              href: `https://www.youtube.com/results?${new URLSearchParams({ search_query: `${m.title} ${m.year || ""} trailer` })}`,
            }, "Find trailer on YouTube"),
          ),
          starPicker(m, mine?.stars || null),
          h("dl", {},
            m.rating && fact("TMDB rating", `${m.rating.toFixed(1)} / 10 from ${plural(m.votes, "vote")}`),
            m.director && fact("Director", person(m.director)),
            m.cast.length > 0 && fact("Cast", ...people(m.cast)),
            m.writers.length > 0 && fact("Writing", m.writers.join(", ")),
            m.original_title !== m.title && fact("Original title", m.original_title),
            m.budget && fact("Budget", money(m.budget)),
            m.revenue && fact("Box office", money(m.revenue)),
          ),
        ),
      ),
      h("section", {}, h("h2", {}, "Similar movies"),
        similar.length ? grid(similar) : h("p", {}, "This movie has too little information to compare it with others.")),
    ],
  };
}

// ---------- my movies ----------

export async function mine(signal) {
  if (!state.meta.user) return login(new URLSearchParams({ next: "/me" }));
  const data = await get("/me/library", signal);
  const removeAccount = async () => {
    if (!sure.checked) return sure.focus();
    try {
      await del("/me");
    } catch (error) {
      return toast(error.message);
    }
    state.meta.user = null;
    state.drawNav();
    toast("Account deleted");
    state.go("/");
  };
  const sure = h("input", { type: "checkbox" });
  return {
    title: "My movies",
    view: [
      h("h1", { class: "page-title" }, "My movies"),
      h("section", {}, h("h2", {}, "Picked for you"),
        data.recommended.length ? grid(data.recommended)
          : h("p", {}, "Give three or more stars to a movie you like. Suggestions based on your ratings appear here. ", h("a", { href: "/browse" }, "Find a movie to rate"))),
      h("section", {}, h("h2", {}, "Watchlist"),
        data.watchlist.length ? grid(data.watchlist) : h("p", {}, "Nothing saved yet. Open a movie and choose Add to watchlist.")),
      h("section", {}, h("h2", {}, "Your ratings"),
        data.rated.length
          ? grid(data.rated, (m) => h("span", { class: "given", "aria-label": `You gave ${m.stars} of 5 stars` }, "★".repeat(m.stars)))
          : h("p", {}, "You have not rated a movie yet.")),
      h("details", { class: "danger" }, h("summary", {}, "Delete account"),
        h("p", {}, "This removes your account, ratings and watchlist. You can't undo it."),
        h("label", {}, sure, " Yes, delete everything"),
        h("button", { type: "button", class: "button", onclick: removeAccount }, "Delete account")),
    ],
  };
}

// ---------- log in and sign up ----------

export function login(params, creating = false) {
  const wanted = params.get("next") || "/me";
  const next = /^\/(?![/\\])/.test(wanted) ? wanted : "/me"; // only addresses inside this app
  const username = h("input", { name: "username", autocomplete: "username", required: true, minlength: creating ? 3 : null, maxlength: 30, autocapitalize: "none", pattern: creating ? "[A-Za-z0-9_.\\-]+" : null, title: creating ? "Letters, numbers, dots, dashes and underscores" : null });
  const password = h("input", { name: "password", type: "password", autocomplete: creating ? "new-password" : "current-password", required: true, minlength: creating ? 8 : null, maxlength: 128 });
  const problem = h("p", { class: "error", role: "alert" });
  const name = creating ? "Create account" : "Log in";
  const submit = h("button", { class: "button main" }, name);
  const form = h("form", { class: "account", onsubmit: async (e) => {
    e.preventDefault();
    problem.textContent = "";
    submit.disabled = true;
    try {
      state.meta.user = await post(creating ? "/register" : "/login", { username: username.value.trim(), password: password.value });
      state.drawNav();
      state.go(next);
    } catch (error) {
      problem.textContent = error.message;
      submit.disabled = false;
    }
  } },
    h("h1", {}, name),
    h("p", {}, "An account saves your ratings and watchlist. You don't need one to search or get suggestions."),
    h("label", {}, "Username", username),
    h("label", {}, "Password", password, creating && h("small", {}, "At least 8 characters. Choose one you don't use anywhere else.")),
    problem, submit,
    h("p", {}, creating ? "Already have an account? " : "New here? ",
      h("a", { href: `/${creating ? "login" : "register"}?next=${encodeURIComponent(next)}` }, creating ? "Log in" : "Create account")),
  );
  return { title: name, view: [form] };
}
