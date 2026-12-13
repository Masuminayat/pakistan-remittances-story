/* Page logic: draw charts when they come near the screen, follow the scrolling steps, section links, dashboard gallery. */
"use strict";

const PAGES = [
  ["01_home", "Home", "the main numbers, the trend and the largest corridors"],
  ["02_scorecard", "Scorecard", "eight indicators with traffic lights and the rule behind each light"],
  ["03_long_term_trend", "Trend", "fiscal-year totals, growth and share of GDP"],
  ["04_corridors_map", "Corridors", "map, breakdown and concentration of the host countries"],
  ["05_seasonality_eid", "Eid", "monthly pattern and the effect of both Eids"],
  ["06_macro_sensitivity", "Sensitivity", "remittances against the rupee and inflation, with a lag slicer"],
  ["07_peer_comparison", "Peers", "six countries on six indicators"],
  ["08_imf_outlook", "Outlook", "IMF projections to 2031"],
  ["09_economic_health_index", "Index", "the PCA index and its strongest drivers"],
  ["10_forecast", "Forecast", "SARIMA and Prophet, with error and bias in the test"],
  ["11_drill_through", "Drill-through", "full history of a chosen corridor, country or indicator"],
  ["12_about_sources", "About", "sources, method and limits"],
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

function scrollSteps(start) {
  document.querySelectorAll(".scrolly").forEach(box => {
    const steps = [...box.querySelectorAll(".step")];
    let current = -1;
    const io = new IntersectionObserver(es => es.forEach(async e => {
      if (!e.isIntersecting) return;
      const i = +e.target.dataset.step;
      if (i === current) return;
      const before = current;
      current = i;
      steps.forEach((s, k) => s.classList.toggle("on", k === i));
      const chart = await start(box.dataset.chart);
      if (current === i && !(before === -1 && i === 0)) chart?.step(i);
    }), { rootMargin: matchMedia("(max-width: 860px)").matches ? "-62% 0px -22% 0px" : "-45% 0px -45% 0px" });
    steps.forEach(s => io.observe(s));
  });
}

function sectionLinks() {
  const links = new Map([...document.querySelectorAll(".toc a")].map(a => [a.hash.slice(1), a])), bar = document.querySelector(".toc .wrap");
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
  const show = ([file, name, text], btn) => {
    img.src = link.href = `img/pbi_${file}.webp`;
    img.alt = `Power BI page: ${name}, ${text}`;
    cap.textContent = `${name}: ${text}`;
    box.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b === btn)));
  };
  PAGES.forEach(p => { const b = document.createElement("button"); b.type = "button"; b.className = "pick"; b.textContent = p[1]; b.onclick = () => show(p, b); box.append(b); });
  show(PAGES[0], box.firstElementChild);
}

/** The line under the headline is the real 12-month total. */
async function heroLine() {
  const d = (await load("pk_monthly")).filter(r => r.remit_roll12_usd_mn !== null), max = Math.max(...d.map(r => r.remit_roll12_usd_mn));
  const pts = d.map((r, i) => `${(i / (d.length - 1) * 1000).toFixed(1)},${(215 - r.remit_roll12_usd_mn / max * 200).toFixed(1)}`).join(" L");
  document.getElementById("hero-line").innerHTML = `<path class="area" d="M0,220 L${pts} L1000,220 Z"/><path class="line" d="M${pts}"/>`;
}

(async () => {
  gallery();
  sectionLinks();
  try {
    Story.meta = await load("meta");
    heroLine();
    if (!window.Plotly) throw new Error("Plotly.js did not load");
    scrollSteps(lazyCharts());
    document.documentElement.dataset.ready = "true";
  } catch (e) { fail(e); }
})();
