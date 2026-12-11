// The masthead search, loaded on first use: Base.astro imports this file when the search link is clicked, or on "/"
// or Cmd/Ctrl-K. It is built as one standalone file (?worker&url), which keeps no exports, so importing it opens
// the field, and later opens arrive as an "msearch:open" event. On desktop the section nav gives way to the field, with the results dropping down under it, and
// "Close" replaces the link. On phones the field and list open as a full-screen sheet with "Cancel".
// An empty field lists the sections and the detail guides; typing lists garments by name or nickname, as on /search/.
import css from "./msearch.css?inline";
import { esc, mark, search, type Entry } from "../search/match";

/** What the field lists before you type; served by src/pages/nav.json.ts. */
export type Nav = {
  sections: { title: string; url: string; types: string[] }[];
  guides: { label: string; url: string }[];
};

const MAX = 6;
const wide = matchMedia("(min-width: 960px)");
let index: Promise<Entry[]> | null = null;
const load = () => (index ??= fetch("/search/index.json").then((r) => r.json()));


const MAG = `<svg class="ms-mag" viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="6.25"></circle><line x1="13.2" y1="13.2" x2="18" y2="18"></line></svg>`;

function build(link: HTMLAnchorElement) {
  const style = document.createElement("style");
  style.textContent = css;
  document.head.append(style);
  const head = link.closest<HTMLElement>(".masthead")!;
  const form = document.createElement("form");
  form.className = "ms";
  form.action = "/search/";
  form.method = "get";
  form.setAttribute("role", "search");
  form.innerHTML =
    `<div class="ms-bar"><label class="ms-field">${MAG}<span class="visually-hidden">Garment name or nickname</span>` +
    `<input type="search" name="q" placeholder="Name or nickname" autocomplete="off" autocapitalize="off" spellcheck="false" ` +
    `enterkeyhint="search" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="ms-list"></label>` +
    `<button type="button" class="ms-cancel">Cancel</button></div>` +
    `<div class="ms-panel"><div class="ms-index"></div>` +
    `<ul class="ms-hits" id="ms-list" role="listbox" aria-label="Garments"></ul><p class="ms-none"></p>` +
    `<div class="ms-foot"><a href="/search/" class="ms-all"></a><span class="ms-hint">Enter to open the highlighted garment</span></div></div>`;
  head.querySelector(".sections")!.after(form);

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "ms-close";
  closeBtn.textContent = "Close";
  link.before(closeBtn);

  const input = form.querySelector("input")!;
  const indexEl = form.querySelector<HTMLElement>(".ms-index")!;
  const list = form.querySelector<HTMLUListElement>(".ms-hits")!;
  const none = form.querySelector<HTMLElement>(".ms-none")!;
  const all = form.querySelector<HTMLAnchorElement>(".ms-all")!;
  let urls: string[] = [];
  let active = -1;

  fetch("/nav.json")
    .then((r) => r.json())
    .then((nav: Nav) => {
      indexEl.innerHTML =
        nav.sections
          .map(
            (s) =>
              `<div class="ms-irow"><p class="ms-iname"><a href="${s.url}">${esc(s.title)}</a></p>` +
              `<ul class="ms-dots">${s.types.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></div>`,
          )
          .join("") +
        `<div class="ms-irow ms-details"><p class="ms-iname">Details</p><ul class="ms-dots">` +
        nav.guides.map((g) => `<li><a href="${g.url}">${esc(g.label)}</a></li>`).join("") +
        `</ul></div>`;
    });

  const select = (i: number) => {
    active = i;
    list.querySelectorAll("li").forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    if (i >= 0) input.setAttribute("aria-activedescendant", `ms-${i}`);
    else input.removeAttribute("aria-activedescendant");
  };

  async function render() {
    const q = input.value.trim();
    form.classList.toggle("typed", q.length > 0);
    if (!q) {
      form.classList.remove("has-hits");
      none.textContent = "";
      urls = [];
      select(-1);
      return;
    }
    const hits = search(await load(), q).slice(0, MAX);
    if (input.value.trim() !== q) return; // a newer keystroke won
    urls = hits.map((h) => h.e.url);
    form.classList.toggle("has-hits", hits.length > 0);
    none.textContent = hits.length ? "" : `No garment called “${q}”. Press Enter to search the guide.`;
    list.innerHTML = hits
      .map((h, i) => {
        const e = h.e;
        const sub = h.via ? `<span class="ms-sub">Also called ${mark(h.via, q, "b")}</span>` : `<span class="ms-sub ms-mtype">${esc(e.type)}</span>`;
        return (
          `<li id="ms-${i}" role="option" data-i="${i}">` +
          `<span class="ms-icon"><img src="${e.icon.src}" srcset="${e.icon.srcset}" sizes="48px" width="${e.icon.w}" height="${e.icon.h}" alt=""></span>` +
          `<span class="ms-txt"><a class="ms-nm" href="${e.url}" tabindex="-1">${h.via ? esc(e.name) : mark(e.name, q, "u")}</a>${sub}</span>` +
          `<span class="ms-ty">${esc(e.type)}</span></li>`
        );
      })
      .join("");
    all.textContent = `All results for “${q}”`;
    all.href = `/search/?q=${encodeURIComponent(q)}`;
    select(hits.length ? 0 : -1);
  }

  const hide = () => {
    head.classList.remove("searching");
    document.documentElement.classList.remove("ms-lock");
    link.focus();
  };

  input.addEventListener("input", render);
  input.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      if (!urls.length) return;
      ev.preventDefault();
      select((active + (ev.key === "ArrowDown" ? 1 : -1) + urls.length) % urls.length);
    } else if (ev.key === "Escape") {
      ev.preventDefault();
      hide();
    } else if (ev.key === "Enter" && active >= 0 && urls[active]) {
      ev.preventDefault();
      location.href = urls[active];
    }
  });
  list.addEventListener("mousemove", (ev) => {
    const li = (ev.target as HTMLElement).closest("li");
    if (li) select(Number(li.dataset.i));
  });
  list.addEventListener("click", (ev) => {
    const li = (ev.target as HTMLElement).closest("li");
    if (li) location.href = urls[Number(li.dataset.i)];
  });
  form.querySelector(".ms-cancel")!.addEventListener("click", hide);
  closeBtn.addEventListener("click", hide);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && head.classList.contains("searching")) hide();
  });
  document.addEventListener("pointerdown", (ev) => {
    const t = ev.target as Node;
    if (wide.matches && head.classList.contains("searching") && !form.contains(t) && t !== closeBtn && t !== link) hide();
  });
  form.addEventListener("submit", (ev) => {
    if (!input.value.trim()) ev.preventDefault();
  });

  return {
    show() {
      head.classList.add("searching");
      if (!wide.matches) document.documentElement.classList.add("ms-lock");
      input.focus();
      input.select();
      load();
      render();
    },
  };
}

const link = document.querySelector<HTMLAnchorElement>("[data-msearch]");
if (link) {
  const ui = build(link);
  addEventListener("msearch:open", ui.show);
  ui.show();
}
