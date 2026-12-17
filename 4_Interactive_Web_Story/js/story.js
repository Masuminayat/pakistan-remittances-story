/* Page logic: draw charts when they come near the screen, follow the scrolling steps, section links, dashboard gallery. */
"use strict";

if (location.hash === "#preprocessing") location.replace("preprocessing.html");

const PAGES = [
  ["01_overview", "Overview", "annual totals, growth and five economic signals"],
  ["02_where_when", "Where and when the money comes", "the largest senders and how often transfers rose before Eid"],
  ["03_rupee_peers", "Rupee, prices and neighbours", "the rupee, reliance on transfers and the growth outlook"],
  ["04_health_forecast", "Economy health and forecast", "economic stability, forecast tests and the likely range for transfers"],
];

function fail(err) {
  console.error(err);
  const box = document.getElementById("load-error");
  box.textContent = "Some charts could not be loaded. Check your internet connection and reload the page. The text is complete without them.";
  box.hidden = false;
}

/** Draw each chart once, when it is close to the screen. Steps wait for their chart. */
function lazyCharts() {
  const ready = {};
  const start = id => (ready[id] ??= Charts[id]().catch(fail));
  const seen = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { seen.unobserve(e.target); start(e.target.dataset.lazy); } }), { rootMargin: "900px 0px" });
  Object.keys(Charts).forEach(id => { const el = document.getElementById(id); el.dataset.lazy = id; seen.observe(el); });
  return start;
}

function sectionLinks() {
  const links = new Map([...document.querySelectorAll('.toc a[href^="#"]')].map(a => [a.hash.slice(1), a])), bar = document.querySelector(".toc .wrap");
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    links.forEach((a, id) => (id === e.target.id ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current")));
    const a = links.get(e.target.id);
    bar.scrollTo({ left: a.offsetLeft - bar.clientWidth / 2 + a.clientWidth / 2, behavior: REDUCED ? "auto" : "smooth" });
  }), { rootMargin: "-30% 0px -65% 0px" });
  links.forEach((_, id) => io.observe(document.getElementById(id)));
}

function gallery() {
  const img = document.getElementById("shot"), link = document.getElementById("shot-link"), cap = document.getElementById("shot-caption"), box = document.querySelector(".thumbs");
  const version = new URL(link.href).search;
  const show = ([file, name, text], btn) => {
    img.src = link.href = `img/pbi_${file}.webp${version}`;
    img.alt = `Power BI page: ${name}, ${text}`;
    cap.textContent = `${name}: ${text}`;
    box.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b === btn)));
  };
  PAGES.forEach(p => { const b = document.createElement("button"); b.type = "button"; b.className = "pick"; b.textContent = p[1]; b.onclick = () => show(p, b); box.append(b); });
  show(PAGES[0], box.firstElementChild);
}

/** The line under the headline is the real fiscal-year total. */
async function heroLine() {
  const d = (await load("remit_fy")).filter(r => r.is_complete_fy && r.fy_end_year >= 2001);
  const max = Math.max(...d.map(r => r.value_usd_mn));
  const pts = d.map((r,i) => [i / (d.length-1)*1000,215-r.value_usd_mn/max*200].join(",")).join(" L");
  document.getElementById("hero-line").innerHTML = `<path class="area" d="M0,220 L${pts} L1000,220 Z"/><path class="line" d="M${pts}"/>`;
}

(async () => {
  gallery();
  sectionLinks();
  try {
    Story.meta = await load("meta");
    await heroLine();
    if (!window.Plotly) throw new Error("Plotly.js did not load");
    lazyCharts();
    document.documentElement.dataset.ready = "true";
  } catch (e) { fail(e); }
})();
