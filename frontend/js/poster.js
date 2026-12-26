/** Draws a flat poster for each movie: the genre picks the picture, the id picks the colours. */
import { h } from "./dom.js";

// background, main shape, second shape, text
const PALETTES = [
  ["#1f3a5f", "#f2b134", "#e4572e", "#ffffff"],
  ["#f3c13a", "#14161a", "#d7372b", "#14161a"],
  ["#0f5c4d", "#f4e3b2", "#ff8552", "#ffffff"],
  ["#c8321f", "#ffe0b5", "#1c1f33", "#ffffff"],
  ["#d9e4e8", "#1d4e6b", "#e8623a", "#14161a"],
  ["#2b2140", "#ef7b9d", "#7fd1c7", "#ffffff"],
  ["#f0a08c", "#3b1f3f", "#fff1d6", "#14161a"],
  ["#14161a", "#5fb0d9", "#ffd21f", "#ffffff"],
];

const range = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join("");
const circle = (x, y, r, fill, more = "") => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${more}/>`;
const path = (d, fill, more = "") => `<path d="${d}" fill="${fill}" ${more}/>`;
const rect = (x, y, w, hh, fill, more = "") =>
  `<rect x="${x}" y="${y}" width="${w}" height="${hh}" fill="${fill}" ${more}/>`;
const ring = (x, y, r, colour, width) =>
  circle(x, y, r, "none", `stroke="${colour}" stroke-width="${width}"`);

// Each picture sits in the top 200 x 190. a and b are colours, n is a number from the id.
const PICTURES = {
  Action: (a, b, n) =>
    `<g transform="rotate(${-28 - (n % 3) * 6} 100 90)">${range(5, (i) => rect(-60, -10 + i * 44, 320, 20, i === n % 5 ? b : a))}</g>`,
  Adventure: (a, b, n) =>
    circle(60 + (n % 4) * 26, 62, 26, b) + path("M0 190 70 70l44 66 30-40 56 94z", a),
  Animation: (a, b, n) =>
    range(12, (i) => circle(34 + (i % 3) * 66, 28 + Math.floor(i / 3) * 46, 10 + ((i * 7 + n) % 4) * 4, i % 2 ? a : b)),
  Comedy: (a, b) => circle(64, 62, 17, b) + circle(136, 62, 17, b) + path("M30 100a70 70 0 0 0 140 0z", a),
  Crime: (a, b, n) => circle(100, 96, 66, b) + range(8, (i) => rect(0, 18 + i * 22, 200, 8 + (n % 3) * 2, a)),
  Documentary: (a, b) => ring(100, 92, 62, a, 14) + circle(100, 92, 30, b) + circle(112, 80, 8, a),
  Drama: (a, b, n) =>
    n % 2 ? path("M100 24a68 68 0 0 0 0 136z", a) + path("M100 24a68 68 0 0 1 0 136z", b)
      : rect(30, 30, 64, 130, a) + rect(106, 62, 64, 98, b),
  Family: (a, b) => path("M100 26 176 92H24z", b) + rect(44, 92, 112, 72, a) + rect(86, 118, 28, 46, b),
  Fantasy: (a, b, n) =>
    circle(92, 92, 60, a) + circle(118, 78, 52, "var(--bg)") +
    range(5, (i) => circle(150 + ((i * 37 + n) % 38), 30 + i * 30, 3 + (i % 3) * 2, b)),
  History: (a, b) => path("M100 22 178 62H22z", b) + range(4, (i) => rect(34 + i * 36, 72, 22, 78, a)) + rect(22, 156, 156, 12, b),
  Horror: (a, b) => path("M8 92q92-92 184 0-92 92-184 0z", a) + circle(100, 92, 36, b) + path("M100 60q14 32 0 64-14-32 0-64z", "var(--bg)"),
  Music: (a, b, n) => range(9, (i) => {
    const tall = 34 + ((i * 53 + n * 17) % 110);
    return rect(16 + i * 19, 100 - tall / 2, 11, tall, i % 3 ? a : b, 'rx="5.5"');
  }),
  Mystery: (a, b) => circle(100, 70, 40, a) + path("M88 92h24l18 74H70z", a) + circle(100, 70, 14, b),
  Romance: (a, b) => circle(76, 92, 50, a) + circle(124, 92, 50, b, 'fill-opacity=".88"'),
  "Science Fiction": (a, b, n) =>
    ring(100, 96, 78, a, 3) + ring(100, 96, 54, a, 5) + circle(100, 96, 28, a) +
    `<g transform="rotate(${(n * 47) % 360} 100 96)">${circle(178, 96, 11, b)}${circle(46, 96, 7, b)}</g>`,
  Thriller: (a, b, n) =>
    `<g transform="rotate(${(n % 5) * 9} 100 94)">${range(6, (i) => rect(22 + i * 14, 16 + i * 14, 156 - i * 28, 156 - i * 28, i % 2 ? "var(--bg)" : i === 4 ? b : a))}</g>`,
  War: (a, b) => range(4, (i) => path(`M20 ${96 + i * 26} 100 ${40 + i * 26}l80 56v16l-80-56-80 56z`, i === 1 ? b : a)),
  Western: (a, b) => circle(100, 106, 56, b) + rect(0, 106, 200, 84, a) + rect(92, 62, 10, 60, a) + path("M74 74h8v18h36V80h8v20H74z", a),
};

export function poster(movie, { image = false, large = false } = {}) {
  const [bg, a, b, ink] = PALETTES[movie.id % PALETTES.length];
  const drawable = movie.genres.filter((g) => PICTURES[g]).slice(0, 3);
  const genre = drawable[movie.id % drawable.length] || "Drama";
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 200 190");
  svg.innerHTML = PICTURES[genre](a, b, movie.id % 97); // fixed shapes and numbers only

  const longest = Math.max(...movie.title.split(/[\s-]+/).map((w) => w.length));
  const size = movie.title.length > 34 || longest > 12 ? "s" : movie.title.length > 16 || longest > 9 ? "m" : "l";
  const art = h(
    "span",
    { class: `poster ${large ? "large" : ""}`, "aria-hidden": "true" },
    svg,
    h("span", { class: `poster-title ${size}` }, movie.title),
    h("span", { class: "poster-by" }, movie.director || ""),
  );
  art.style.setProperty("--bg", bg);
  art.style.setProperty("--ink", ink);
  if (image) {
    const img = h("img", { src: `/api/posters/${movie.id}`, alt: "", loading: "lazy" });
    img.addEventListener("error", () => img.remove());
    art.append(img);
  }
  return art;
}
