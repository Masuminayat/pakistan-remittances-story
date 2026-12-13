/* Shared helpers: data loading, number formats, chart defaults, data tables. */
"use strict";
const Story = { data: {}, meta: null };

const CSS_VARS = getComputedStyle(document.documentElement);
const COLOR = Object.fromEntries(["pakistan", "navy", "ink", "muted", "grid", "axis", "surface", "page"].map(k => [k, CSS_VARS.getPropertyValue("--" + k).trim()]));
const FONT = '"Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif';
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const narrow = () => innerWidth <= 860;
const $ = (sel, root = document) => root.querySelector(sel);

/** Number with thousands separators and a real minus sign; "n/a" for a missing value. */
function num(v, digits = 1, sign = false) {
  if (v === null || v === undefined || Number.isNaN(v)) return "n/a";
  const p = 10 ** digits, r = Math.sign(v) * Math.floor(Math.abs(v) * p + 0.5 + 1e-6) / p || 0;   // same rule as _num() in build_web.py
  const s = Math.abs(r).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return (r < 0 ? "−" : sign && r > 0 ? "+" : "") + s;
}
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const monthName = iso => `${MONTHS[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`;
const fyName = end => `FY${end - 1}-${String(end).slice(2)}`;

/** Load one JSON file once. Column-oriented files come back as row objects with the meta block attached. */
function load(name) {
  return (Story.data[name] ??= (async () => {
    const res = await fetch(`data/${name}.json`);
    if (!res.ok) throw new Error(`data/${name}.json: HTTP ${res.status}`);
    const j = await res.json();
    if (!j.columns) return j;
    const rows = j.data[j.columns[0]].map((_, i) => Object.fromEntries(j.columns.map(c => [c, j.data[c][i]])));
    rows.meta = j.meta;
    return rows;
  })());
}

/** Axis defaults: quiet grid, no zero line, no zoom by drag. */
const axis = (title, more = {}) => ({
  title: { text: title, font: { size: 13, color: COLOR.muted }, standoff: 8 }, gridcolor: COLOR.grid, linecolor: COLOR.axis,
  zeroline: false, fixedrange: true, tickfont: { size: 12, color: COLOR.muted }, automargin: true, ...more,
});
const layout = (more = {}) => ({
  font: { family: FONT, size: 13, color: COLOR.ink }, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", showlegend: false,
  margin: { l: 56, r: 24, t: 16, b: 48 }, hoverlabel: { bgcolor: "#fff", bordercolor: COLOR.axis, font: { family: FONT, size: 13, color: COLOR.ink } }, ...more,
});
const CONFIG = { displayModeBar: false, responsive: true, scrollZoom: false, doubleClick: false };
const draw = (id, traces, lay) => Plotly.react(id, traces, lay, CONFIG);

/** Dotted vertical lines with a short name for each event; a white box behind the name keeps it readable over other lines. */
function eventMarks(from, to) {
  const short = { "2008-09-01": "Financial crisis", "2020-03-01": "COVID-19", "2020-09-01": "Roshan accounts", "2022-07-01": "Currency crisis" };
  const row = { "2008-09-01": 0, "2020-03-01": 0, "2020-09-01": 1, "2022-07-01": 0 }, right = e => e.date === "2022-07-01";
  const ev = Story.meta.events.filter(e => e.date >= from && e.date <= to);
  return {
    shapes: ev.map(e => ({ type: "line", xref: "x", yref: "paper", x0: e.date, x1: e.date, y0: 0, y1: 1, line: { color: "#8c8c8c", width: 1, dash: "dot" }, layer: "below" })),
    annotations: ev.map(e => ({ x: e.date, xref: "x", y: 1 - row[e.date] * 0.075, yref: "paper", yanchor: "top", xanchor: right(e) ? "left" : "right", xshift: right(e) ? 3 : -3, text: short[e.date], showarrow: false, bgcolor: "#fff", borderpad: 1, font: { size: 12, color: COLOR.muted } })),
  };
}

/** Name at the end of a line, so that identity never depends on colour alone. */
const endLabel = (x, y, text, more = {}) => ({ x, y, text: `<b>${text}</b>`, showarrow: false, xanchor: "left", xshift: 6, align: "left", font: { size: 12, color: COLOR.ink }, ...more });

/** Push label heights apart so that they do not overlap; `gap` is in axis units. */
function spread(items, gap) {
  const s = [...items].sort((a, b) => a.y - b.y);
  for (let pass = 0; pass < 40; pass++) {
    for (let i = 1; i < s.length; i++) {
      const d = s[i].y - s[i - 1].y;
      if (d < gap) { s[i - 1].y -= (gap - d) / 2; s[i].y += (gap - d) / 2; }
    }
  }
  return items;
}

/** Fill the "Show the data as a table" block of a chart when it is opened. `get` returns {head, rows}. */
function table(id, get) {
  const d = document.getElementById(id).closest("figure").querySelector("details.data");
  const fill = () => {
    if (!d.open) return;
    $(".scroll", d)?.remove();
    const { head, rows } = get();
    const box = document.createElement("div");
    box.className = "scroll"; box.tabIndex = 0; box.setAttribute("role", "region"); box.setAttribute("aria-label", "Data table");
    const t = document.createElement("table");
    const line = (cells, tag, parent) => {
      const tr = parent.insertRow();
      cells.forEach(c => { const e = document.createElement(tag); if (tag === "th") e.scope = "col"; e.textContent = c; tr.append(e); });
    };
    line(head, "th", t.createTHead());
    const body = t.createTBody();
    rows.forEach(r => line(r, "td", body));
    box.append(t); d.append(box);
  };
  d.ontoggle = fill;
  fill();
}

/** Range input + Play button. `show(i)` draws position i. Returns {set}. */
function player(button, range, count, start, show, ms) {
  let timer = null;
  range.min = 0; range.max = count - 1;
  const stop = () => { clearInterval(timer); timer = null; button.textContent = "Play"; };
  const set = i => { range.value = i; show(i); };
  range.addEventListener("input", () => { stop(); show(+range.value); });
  button.addEventListener("click", () => {
    if (timer) return stop();
    if (+range.value >= count - 1) set(0);
    button.textContent = "Pause";
    timer = setInterval(() => {
      const i = +range.value + 1;
      if (i < count) set(i);
      if (i >= count - 1) stop();
    }, ms);
  });
  set(start);
  return { set: i => { stop(); set(i); } };
}
