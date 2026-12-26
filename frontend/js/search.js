/** A search box with a list of matches. Works with the mouse and the arrow keys. */
import { get } from "./api.js";
import { h } from "./dom.js";

let count = 0;

export function searchBox({ label, placeholder, onMovie, onPerson, onSubmit }) {
  const id = `search-${++count}`;
  const list = h("ul", { id: `${id}-list`, role: "listbox", "aria-label": label, hidden: true });
  const input = h("input", {
    id, type: "search", placeholder, "aria-label": label, autocomplete: "off", spellcheck: "false",
    role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": list.id,
    maxlength: 100,
  });
  let active = -1;
  let timer;
  let request;

  const close = () => {
    clearTimeout(timer);
    request?.abort();
    list.hidden = true;
    active = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  };

  const choose = (action) => {
    input.value = "";
    close();
    action();
  };

  const option = (action, ...content) => {
    const item = h("li", { role: "option", "aria-selected": "false" }, ...content);
    item.addEventListener("pointerdown", (e) => e.preventDefault()); // keeps the cursor in the box
    item.addEventListener("click", () => choose(action));
    return item;
  };

  const show = async () => {
    const q = input.value.trim();
    if (!q) return close();
    request?.abort();
    request = new AbortController();
    try {
      const found = await get(`/suggest?q=${encodeURIComponent(q)}`, request.signal);
      const options = found.movies.map((m) =>
        option(() => onMovie(m), h("span", {}, m.title), h("small", {}, [m.year, m.director].filter(Boolean).join(", "))),
      );
      if (onPerson) {
        options.push(...found.people.map((p) =>
          option(() => onPerson(p.name), h("span", {}, p.name), h("small", {}, `${p.movies} ${p.movies === 1 ? "movie" : "movies"}`)),
        ));
      }
      options.forEach((item, i) => (item.id = `${id}-${i}`));
      list.replaceChildren(
        ...(options.length ? options : [h("li", { class: "none" }, `No movie found for "${q}". Try another spelling.`)]),
      );
      active = -1;
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
    } catch (error) {
      if (error.name !== "AbortError") {
        list.replaceChildren(h("li", { class: "none" }, error.message));
        list.hidden = false;
      }
    }
  };

  const move = (step) => {
    const options = [...list.querySelectorAll("[role=option]")];
    if (list.hidden || !options.length) return;
    options[active]?.setAttribute("aria-selected", "false");
    active = (active + step + options.length + (active < 0 && step < 0 ? 1 : 0)) % options.length;
    options[active].setAttribute("aria-selected", "true");
    options[active].scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", options[active].id);
  };

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(show, 120);
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      move(e.key === "ArrowDown" ? 1 : -1);
    } else if (e.key === "Escape") {
      close();
    }
  });
  input.addEventListener("blur", close);

  const form = h("form", { class: "search", role: "search" }, input, list);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = input.value.trim();
    if (!q) return;
    if (active < 0 && onSubmit) return choose(() => onSubmit(q));
    if (active < 0) {
      clearTimeout(timer);
      await show(); // someone who types fast and presses Enter gets the best match
    }
    list.querySelectorAll("[role=option]")[Math.max(active, 0)]?.click();
  });
  return form;
}
