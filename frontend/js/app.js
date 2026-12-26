import { get, post } from "./api.js";
import { h, toast } from "./dom.js";
import { searchBox } from "./search.js";
import { browse, home, login, mine, movie, state } from "./views.js";

const main = document.getElementById("main");
let request;

async function draw({ keep = false, scroll = 0 } = {}) {
  request?.abort();
  request = new AbortController();
  const { signal } = request;
  const { pathname } = location;
  const params = new URLSearchParams(location.search);
  main.setAttribute("aria-busy", "true");
  let page;
  try {
    state.meta ??= await get("/meta");
    drawNav();
    const id = pathname.match(/^\/movie\/(\d+)$/)?.[1];
    if (pathname === "/") page = await home(params, signal);
    else if (pathname === "/browse") page = await browse(params, signal);
    else if (id) page = await movie(id, signal);
    else if (pathname === "/me") page = await mine(signal);
    else if (pathname === "/login" || pathname === "/register") page = login(params, pathname === "/register");
    else page = problem("This page does not exist.");
  } catch (error) {
    if (error.name === "AbortError" || signal.aborted) return;
    if (error.status === 401 && state.meta) {
      state.meta.user = null; // the session ended
      drawNav();
      page = login(new URLSearchParams({ next: pathname }));
    } else {
      page = problem(error.status === 404 ? "This movie is not in the dataset." : error.message);
    }
  }
  if (signal.aborted) return;
  const focused = keep && document.activeElement?.name;
  document.title = `${page.title} | Movie Recommendations`;
  main.replaceChildren(...page.view.flat().filter(Boolean));
  main.removeAttribute("aria-busy");
  if (focused) main.querySelector(`[name="${focused}"]`)?.focus();
  else {
    main.focus({ preventScroll: true });
    window.scrollTo(0, scroll);
  }
}

const problem = (message) => ({
  title: "Problem",
  view: [h("div", { class: "empty-page" }, h("h1", {}, message),
    h("button", { type: "button", class: "button", onclick: () => draw() }, "Try again"), " ",
    h("a", { class: "button", href: "/" }, "Go to the home page"))],
});

state.go = (address, options) => {
  history.replaceState({ scroll: window.scrollY }, "");
  history.pushState(null, "", address);
  return draw(options);
};

function drawNav() {
  const link = (href, text) => h("a", { href, "aria-current": location.pathname === href ? "page" : null }, text);
  const logout = async () => {
    try {
      await post("/logout");
    } catch (error) {
      return toast(error.message);
    }
    state.meta.user = null;
    toast("You are logged out");
    state.go("/");
  };
  document.getElementById("nav").replaceChildren(
    link("/browse", "Browse"),
    ...(state.meta.user
      ? [link("/me", "My movies"), h("button", { type: "button", title: `Logged in as ${state.meta.user.username}`, onclick: logout }, "Log out")]
      : [link("/login", "Log in")]),
  );
}
state.drawNav = drawNav;

document.addEventListener("click", (e) => {
  const link = e.target.closest?.("a[href^='/']");
  if (!link || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  state.go(link.getAttribute("href"));
});
history.scrollRestoration = "manual";
window.addEventListener("popstate", (e) => draw({ scroll: e.state?.scroll || 0 }));

document.getElementById("top-search").append(searchBox({
  label: "Search movies and people",
  placeholder: "Search movies and people",
  onMovie: (m) => state.go(`/movie/${m.id}`),
  onPerson: (name) => state.go(`/browse?${new URLSearchParams({ person: name, sort: "newest" })}`),
  onSubmit: (q) => state.go(`/browse?${new URLSearchParams({ q, sort: "match" })}`),
}));
draw();
