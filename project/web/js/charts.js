/* One function per chart. Each returns nothing, or {step(i)} when the scrolling text drives it. */
"use strict";
const Charts = {};
const country = iso => Story.meta.country_names[iso];
const cColor = iso => Story.meta.country_colors[iso];
const corridorColor = c => Story.meta.corridor_colors[c] || Story.meta.other_grey;

/* ---------- Question 1 ---------- */
Charts.trend = async () => {
  const d = (await load("pk_monthly")).filter(r => r.remit_roll12_usd_mn !== null);
  const x = d.map(r => r.month), y = d.map(r => r.remit_roll12_usd_mn / 1000), last = x[x.length - 1];
  const views = [[x[0], last], ["2019-01-01", "2021-12-01"], ["2021-07-01", "2024-06-01"], ["2016-01-01", last]];
  const spans = [null, ["2020-03-01", "2021-06-01"], ["2022-04-01", "2023-09-01"], ["2023-09-01", last]];
  const step = i => {
    const [a, b] = views[i], inside = d.filter(r => r.month >= a && r.month <= b).map(r => r.remit_roll12_usd_mn / 1000);
    const ev = eventMarks(a, b), span = spans[i], pad = (Math.max(...inside) - Math.min(...inside)) * 0.12;
    const traces = [{ x, y, mode: "lines", line: { color: span ? "#9dc8f7" : COLOR.pakistan, width: 2.5 }, hovertemplate: "%{x|%b %Y}<br><b>US$ %{y:.1f} bn</b><extra></extra>" }];
    if (span) {
      const s = d.filter(r => r.month >= span[0] && r.month <= span[1]), e = [s[0], s[s.length - 1]];
      traces.push({ x: s.map(r => r.month), y: s.map(r => r.remit_roll12_usd_mn / 1000), mode: "lines", line: { color: COLOR.pakistan, width: 4 }, hoverinfo: "skip" });
      traces.push({ x: e.map(r => r.month), y: e.map(r => r.remit_roll12_usd_mn / 1000), mode: "markers", marker: { color: COLOR.pakistan, size: 10, line: { color: "#fff", width: 2 } }, hoverinfo: "skip" });
      e.forEach((r, k) => ev.annotations.push({ x: r.month, y: r.remit_roll12_usd_mn / 1000, text: `<b>${num(r.remit_roll12_usd_mn / 1000)}</b>`, showarrow: false, yshift: e[1 - k].remit_roll12_usd_mn > r.remit_roll12_usd_mn ? -18 : 18, xshift: k && r.month === last ? -8 : 0, font: { size: 15 } }));
    }
    const lo = i === 0 ? 0 : Math.max(0, Math.min(...inside) - pad * 1.5), hi = Math.max(...inside) + pad * (i === 0 ? 1.8 : 2.6);
    draw("trend", traces, layout({ xaxis: axis("", { type: "date", range: [a, i === 1 || i === 2 ? b : "2027-03-01"], showgrid: false }), yaxis: axis("US$ billion, last 12 months", { range: [lo, hi], nticks: 6 }), ...ev }));
  };
  step(0);
  table("trend", () => ({ head: ["Month", "Last 12 months, US$ bn", "Month, US$ mn"], rows: d.map(r => [monthName(r.month), num(r.remit_roll12_usd_mn / 1000, 2), num(r.remit_total_usd_mn, 0)]).reverse() }));
  return { step };
};

Charts.gdpshare = async () => {
  const d = await load("peers_annual"), k = "BX.TRF.PWKR.DT.GD.ZS";
  const line = (iso, w) => { const r = d.filter(q => q.iso3 === iso); return { x: r.map(q => q.year), y: r.map(q => q[k]), mode: "lines", line: { color: cColor(iso), width: w }, hovertemplate: `${iso === "PAK" ? "Pakistan" : "South Asia"} %{x}: <b>%{y:.1f}%</b><extra></extra>` }; };
  const t = [line("SAS", 2), line("PAK", 3)], end = s => [s.x[s.x.length - 1], s.y[s.y.length - 1]];
  const marks = [[2008, "Financial crisis"], [2020, "COVID-19"], [2022, "Currency crisis"]];
  draw("gdpshare", t, layout({
    margin: { l: 56, r: 92, t: 16, b: 40 }, xaxis: axis("", { showgrid: false, dtick: 5 }), yaxis: axis("% of GDP", { range: [0, 12], dtick: 2 }),
    shapes: marks.map(([x]) => ({ type: "line", x0: x, x1: x, y0: 0, y1: 1, yref: "paper", line: { color: "#8c8c8c", width: 1, dash: "dot" }, layer: "below" })),
    annotations: [endLabel(...end(t[1]), "Pakistan"), endLabel(...end(t[0]), "South Asia<br>(World Bank)"),
      ...marks.map(([x, s]) => ({ x, y: 1, yref: "paper", yanchor: "top", xanchor: x === 2022 ? "left" : "right", xshift: x === 2022 ? 4 : -4, text: s, showarrow: false, font: { size: 12, color: COLOR.muted } }))],
  }));
  table("gdpshare", () => ({ head: ["Year", "Pakistan, %", "South Asia (World Bank), %"], rows: t[1].x.map((y, i) => [y, num(t[1].y[i]), num(t[0].y[t[0].x.indexOf(y)])]).reverse() }));
};

/* ---------- Question 2 ---------- */
Charts.flow = async () => {
  const d = (await load("flow_map")).filter(r => r.is_complete_fy), to = (await load("flow_map")).meta.destination;
  const years = [...new Set(d.map(r => r.fy_end_year))].sort(), max = Math.max(...d.map(r => r.value_usd_mn));
  const show = i => {
    const y = years[i], rows = d.filter(r => r.fy_end_year === y && r.value_usd_mn > 0).sort((a, b) => b.value_usd_mn - a.value_usd_mn);
    const col = r => corridorColor(r.parent_corridor || r.corridor);
    const lines = rows.map(r => ({ type: "scattergeo", mode: "lines", lon: [r.lon, to.lon], lat: [r.lat, to.lat], line: { color: col(r), width: Math.max(0.6, r.value_usd_mn / max * 16) }, opacity: 0.65, hoverinfo: "skip" }));
    const dots = { type: "scattergeo", mode: "markers+text", lon: rows.map(r => r.lon), lat: rows.map(r => r.lat),
      marker: { size: rows.map(r => Math.max(7, Math.sqrt(r.value_usd_mn / max) * 26)), color: rows.map(col), line: { color: "#fff", width: 1.5 } },
      text: rows.map((r, k) => k < (narrow() ? 3 : 4) ? `<b>${r.corridor}</b>` : ""), textposition: rows.map(r => r.corridor === "Saudi Arabia" ? "bottom left" : r.corridor === "UAE" ? "bottom right" : "top center"), textfont: { size: 12, color: COLOR.ink },
      customdata: rows.map(r => [r.corridor, num(r.value_usd_mn, 0)]), hovertemplate: "<b>%{customdata[0]}</b><br>US$ %{customdata[1]} million<extra></extra>" };
    const pak = { type: "scattergeo", mode: "markers+text", lon: [to.lon], lat: [to.lat], marker: { size: 13, symbol: "diamond", color: COLOR.pakistan, line: { color: "#fff", width: 1.5 } }, text: ["<b>Pakistan</b>"], textposition: "top right", textfont: { size: 13, color: COLOR.ink }, hoverinfo: "skip" };
    draw("flow", [...lines, dots, pak], layout({
      margin: { l: 0, r: 0, t: 0, b: 0 }, dragmode: false, uirevision: "map",
      geo: { projection: { type: "natural earth" }, lonaxis: { range: [-128, 158] }, lataxis: { range: [-42, 84] }, showland: true, landcolor: "#e9edf2", showocean: false, showcountries: true, countrycolor: "#fff", countrywidth: 0.6, coastlinewidth: 0, showframe: false, showcoastlines: false, bgcolor: "rgba(0,0,0,0)" },
    }));
    $("#flow-label").textContent = fyName(y);
    $("#flow-title").textContent = `${fyName(y)}: ${rows[0].corridor} sent the most, US$ ${num(rows[0].value_usd_mn / 1000)} billion`;
    $("#flow-year").setAttribute("aria-valuetext", fyName(y));
    table("flow", () => ({ head: ["Country", `${fyName(y)}, US$ mn`], rows: rows.map(r => [r.corridor, num(r.value_usd_mn, 0)]) }));
  };
  const p = player($("#flow-play"), $("#flow-year"), years.length, 0, show, REDUCED ? 1600 : 800);
  const at = [0, years.indexOf(2016), years.length - 1];
  return { step: i => p.set(at[i]) };
};

Charts.shares = async () => {
  const d = (await load("corridors_fy")).filter(r => r.is_complete_fy), names = Story.meta.corridor_order.filter(c => c !== "Malaysia");
  const t = names.map(c => { const r = d.filter(q => q.corridor === c).sort((a, b) => a.fy_end_year - b.fy_end_year); return { name: c, x: r.map(q => q.fy_end_year), y: r.map(q => q.share_of_cash_pct), mode: "lines", line: { color: corridorColor(c), width: 2.5 }, hovertemplate: `${c}, FY ending %{x}: <b>%{y:.1f}%</b><extra></extra>` }; });
  const lab = spread(t.map(s => ({ name: s.name, x: s.x[s.x.length - 1], y: s.y[s.y.length - 1], v: s.y[s.y.length - 1] })), 2.6);
  draw("shares", t, layout({
    margin: { l: 56, r: 118, t: 16, b: 48 }, xaxis: axis("Fiscal year ending in June", { showgrid: false, dtick: 5, range: [2001, 2026.2] }), yaxis: axis("Share of remittances, %", { range: [0, 37.5], dtick: 5 }),
    shapes: [2018.5, 2019.5].map(x => ({ type: "line", x0: x, x1: x, y0: 0, y1: 1, yref: "paper", line: { color: "#8c8c8c", width: 1, dash: "dot" }, layer: "below" })),
    annotations: [...lab.map(l => endLabel(l.x, l.y, `${l.name} ${num(l.v, 0)}%`)), { x: 2018.5, y: 1, yref: "paper", yanchor: "top", xanchor: "right", xshift: -4, text: narrow() ? "New method" : "SBP method changes", showarrow: false, font: { size: 12, color: COLOR.muted } }],
  }));
  table("shares", () => ({ head: ["Fiscal year", ...names], rows: t[0].x.map((y, i) => [fyName(y), ...t.map(s => num(s.y[i]) + "%")]).reverse() }));
};

/* ---------- Question 3 ---------- */
Charts.heat = async () => {
  const d = await load("seasonality"), order = [7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6], cell = {};
  d.forEach(r => { const m = +r.month.slice(5, 7), fy = +r.month.slice(0, 4) + (m >= 7 ? 1 : 0); (cell[fy] ??= {})[m] = r; });
  const fys = Object.keys(cell).map(Number).sort((a, b) => a - b), lim = 25;
  const val = fys.map(f => order.map(m => cell[f][m]?.deviation_pct ?? null));
  const mark = r => r ? (r.eid_fitr_in_month ? " F" : "") + (r.eid_adha_in_month ? " A" : "") : "";
  const small = narrow();
  const text = fys.map(f => order.map(m => { const r = cell[f][m]; return !r ? "" : small ? `<b>${mark(r).trim().replace(" ", "")}</b>` : mark(r) ? `<b>${num(r.deviation_pct, 0, true)}${mark(r)}</b>` : num(r.deviation_pct, 0, true); }));
  draw("heat", [{
    type: "heatmap", x: order.map(m => MONTHS[m - 1]), y: fys.map(fyName), z: val, text, texttemplate: "%{text}", textfont: { size: 11.5, color: COLOR.ink }, xgap: 2, ygap: 2,
    zmin: -lim, zmax: lim, zmid: 0, colorscale: [[0, "#ee7374"], [0.5, "#f4f4f4"], [1, "#6aabf1"]],
    colorbar: { orientation: "h", thickness: 10, len: small ? 0.9 : 0.4, y: -0.06, yanchor: "top", ticksuffix: "%", tickfont: { size: 11, color: COLOR.muted }, outlinewidth: 0 },
    hovertemplate: "%{x}, %{y}<br><b>%{z:+.1f}%</b> from trend<extra></extra>", hoverongaps: false,
  }], layout({ margin: { l: 76, r: 8, t: 28, b: 50 }, xaxis: axis("", { side: "top", showgrid: false, ticks: "" }), yaxis: axis("", { autorange: "reversed", showgrid: false, ticks: "", dtick: 1, tickfont: { size: 11, color: COLOR.muted } }) }));
  table("heat", () => ({ head: ["Fiscal year", ...order.map(m => MONTHS[m - 1])], rows: fys.map((f, i) => [fyName(f), ...order.map((m, j) => val[i][j] === null ? "n/a" : num(val[i][j], 1, true) + mark(cell[f][m]))]) }));
};

Charts.eidfx = async () => {
  const d = await load("eid_effects"), want = ["pre_fitr", "post_fitr", "pre_adha", "post_adha"], r = want.map(k => d.find(q => q.regressor === k));
  const name = q => q.effect_label.replace("Before ", "30 days before<br>").replace("After ", "30 days after<br>");
  draw("eidfx", [{
    x: r.map(q => q.effect_pct), y: r.map(name), mode: "markers+text", marker: { color: COLOR.pakistan, size: 13 }, text: r.map(q => `<b>${num(q.effect_pct, 0, true)}%</b>`), textposition: "top center", textfont: { size: 14 },
    error_x: { type: "data", symmetric: false, array: r.map(q => q.effect_high_pct - q.effect_pct), arrayminus: r.map(q => q.effect_pct - q.effect_low_pct), color: COLOR.pakistan, thickness: 3, width: 0 },
    customdata: r.map(q => [num(q.effect_low_pct, 1, true), num(q.effect_high_pct, 1, true)]), hovertemplate: "%{x:+.1f}%<br>95% interval %{customdata[0]} to %{customdata[1]}<extra></extra>",
  }], layout({ margin: { l: 128, r: 16, t: 8, b: 48 }, xaxis: axis("Effect on remittances in the month, %", { zeroline: true, zerolinecolor: "#767676", zerolinewidth: 1.5, ticksuffix: "%" }), yaxis: axis("", { autorange: "reversed", showgrid: false, range: [3.5, -0.9] }) }));
  table("eidfx", () => ({ head: ["Window", "Effect, %", "95% low", "95% high", "p-value"], rows: r.map(q => [q.effect_label, num(q.effect_pct, 1, true), num(q.effect_low_pct, 1, true), num(q.effect_high_pct, 1, true), q.p_value < 0.001 ? "< 0.001" : num(q.p_value, 3)]) }));
};

/* ---------- Question 4 ---------- */
function fit(pts) {
  const n = pts.length, mx = pts.reduce((s, p) => s + p[0], 0) / n, my = pts.reduce((s, p) => s + p[1], 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  pts.forEach(([x, y]) => { sxy += (x - mx) * (y - my); sxx += (x - mx) ** 2; syy += (y - my) ** 2; });
  return { b: sxy / sxx, a: my - sxy / sxx * mx, r: sxy / Math.sqrt(sxx * syy) };
}

Charts.scatter = async () => {
  const res = (await load("results")).results.q4;
  const d = (await load("pk_monthly")).filter(r => r.month >= res.sample_start && r.month <= res.sample_end && r.fx_dlog12 !== null && r.remit_dlog12 !== null);
  const xs = d.map(r => r.fx_dlog12), x0 = Math.min(...xs) - 2, x1 = Math.max(...xs) + 2;
  const views = [
    { on: () => true, title: r => `All months: correlation ${num(r, 2)}` },
    { on: r => r.month >= "2022-07-01" && r.month <= "2023-09-01", all: true, title: () => "July 2022 to September 2023 sits at the bottom right" },
    { on: r => r.month < "2020-01-01", title: r => `Before 2020: correlation ${num(r, 2)}` },
  ];
  const step = i => {
    const v = views[i], on = d.filter(v.on), off = d.filter(r => !v.on(r)), base = v.all ? d : on, f = fit(base.map(r => [r.fx_dlog12, r.remit_dlog12]));
    const dots = (rows, color, o) => ({ x: rows.map(r => r.fx_dlog12), y: rows.map(r => r.remit_dlog12), mode: "markers", marker: { color, size: 9, opacity: o, line: { color: "#fff", width: 1 } }, customdata: rows.map(r => monthName(r.month)), hovertemplate: "<b>%{customdata}</b><br>Rupee depreciation %{x:.1f}<br>Remittance growth %{y:.1f}<extra></extra>" });
    const lx = [Math.max(x0, Math.min(...base.map(r => r.fx_dlog12))), Math.max(...base.map(r => r.fx_dlog12))];
    draw("scatter", [dots(off, "#b3b3b3", 0.55), dots(on, i === 1 ? Story.meta.country_colors.IND : COLOR.pakistan, 0.85), { x: lx, y: lx.map(x => f.a + f.b * x), mode: "lines", line: { color: COLOR.ink, width: 2, dash: "dash" }, hoverinfo: "skip" }],
      layout({ xaxis: axis(narrow() ? "Rupee depreciation, 12 months" : "Rupee depreciation over 12 months (right = weaker rupee)", { range: [x0, x1] }), yaxis: axis("Remittance growth over 12 months", { zeroline: true, zerolinecolor: COLOR.axis }) }));
    $("#scatter-title").textContent = v.title(f.r);
    document.getElementById("scatter").dataset.r = f.r;
  };
  step(0);
  table("scatter", () => ({ head: ["Month", "Rupee depreciation", "Remittance growth"], rows: d.map(r => [monthName(r.month), num(r.fx_dlog12), num(r.remit_dlog12)]).reverse() }));
  return { step };
};

Charts.lags = async () => {
  const d = await load("lag_correlation"), sel = $("#lag-driver"), drivers = [...new Set(d.map(r => r.driver))].sort().reverse();
  sel.replaceChildren(...drivers.map(v => new Option(v === "PKR depreciation" ? "Rupee depreciation" : "Consumer price inflation", v)));
  const show = () => {
    const r = d.filter(q => q.driver === sel.value).sort((a, b) => a.lag_months - b.lag_months), sig = r.map(q => q.p_hac < 0.05);
    draw("lags", [{ type: "bar", x: r.map(q => q.lag_months), y: r.map(q => q.r), width: 0.7, marker: { color: sig.map(s => s ? COLOR.pakistan : "#b6d5f8") }, text: r.map(q => num(q.r, 2)), textposition: "outside", cliponaxis: false, customdata: r.map(q => q.p_hac < 0.001 ? "p < 0.001" : `p = ${num(q.p_hac, 3)}`), hovertemplate: "Lag %{x} months: <b>%{y:.2f}</b><br>%{customdata}<extra></extra>" }],
      layout({ xaxis: axis("Months by which the driver moves first", { dtick: 1, showgrid: false }), yaxis: axis("Correlation", { range: [-0.62, 0.12], zeroline: true, zerolinecolor: "#767676" }) }));
    const n = sig.filter(Boolean).length;
    $("#lag-title").textContent = `${sel.selectedOptions[0].text}: the link is significant at ${n === 0 ? "none" : n} of ${r.length} lags`;
    table("lags", () => ({ head: ["Lag, months", "Correlation", "p-value", "Months used"], rows: r.map(q => [q.lag_months, num(q.r, 2), num(q.p_hac, 3), q.n]) }));
  };
  sel.onchange = show; show();
};

Charts.rolling = async () => {
  const d = (await load("rolling_correlation")).filter(r => r.rolling_r_36m !== null);
  draw("rolling", [{ x: d.map(r => r.month), y: d.map(r => r.rolling_r_36m), mode: "lines", line: { color: COLOR.pakistan, width: 2.5 }, hovertemplate: "36 months to %{x|%b %Y}: <b>%{y:.2f}</b><extra></extra>" }],
    layout({ xaxis: axis("Last month of the window", { type: "date", showgrid: false }), yaxis: axis("Correlation", { range: [-1, 0.8], zeroline: true, zerolinecolor: "#767676" }), ...eventMarks(d[0].month, d[d.length - 1].month) }));
  table("rolling", () => ({ head: ["Window ends", "Correlation"], rows: d.map(r => [monthName(r.month), num(r.rolling_r_36m, 2)]).reverse() }));
};

/* ---------- Question 5 ---------- */
Charts.bubble = async () => {
  const d = await load("bubble"), years = [...new Set(d.map(r => r.year))].sort((a, b) => a - b), isos = Story.meta.peers;
  const max = Math.max(...d.map(r => r.remit_usd_bn)), big = narrow() ? 52 : 84, at = (iso, y) => d.find(r => r.iso3 === iso && r.year === y);
  const X = [2300, 22000], Y = [-1.5, 36];
  const frame = i => {
    const y = years[i], rows = isos.map(k => at(k, y)), L = v => (Math.log10(v) - Math.log10(X[0])) / (Math.log10(X[1]) - Math.log10(X[0]));
    const radius = r => Math.sqrt(r.remit_usd_bn / max) * big / 2 / (narrow() ? 12 : 14.3);                  // circle radius in y-axis units
    const lab = spread(rows.filter(r => r.iso3 !== "IND").map(r => ({ iso: r.iso3, x: L(r.gdppc_ppp_const2021), y: r.remit_gdp_pct + 0.3 + radius(r) })), narrow() ? 1.5 : 1.35);
    rows.filter(r => r.iso3 === "IND").forEach(r => lab.push({ iso: "IND", x: L(r.gdppc_ppp_const2021), y: r.remit_gdp_pct - 0.2 - radius(r), below: true }));   // the largest circle sits lowest
    const trails = isos.map(k => { const t = years.slice(0, i + 1).map(q => at(k, q)); return { x: t.map(r => r.gdppc_ppp_const2021), y: t.map(r => r.remit_gdp_pct), mode: "lines", line: { color: cColor(k), width: 1.5 }, opacity: 0.45, hoverinfo: "skip" }; });
    const dots = rows.map(r => ({ x: [r.gdppc_ppp_const2021], y: [r.remit_gdp_pct], mode: "markers", marker: { color: cColor(r.iso3), opacity: 0.85, size: [r.remit_usd_bn], sizemode: "area", sizeref: 2 * max / big ** 2, sizemin: 4, line: { color: "#fff", width: 1.5 } }, hovertemplate: `<b>${country(r.iso3)}, ${y}</b><br>GDP per person $${num(r.gdppc_ppp_const2021, 0)}<br>Remittances ${num(r.remit_gdp_pct)}% of GDP<br>US$ ${num(r.remit_usd_bn)} billion<extra></extra>` }));
    draw("bubble", [...trails, ...dots], layout({
      xaxis: axis(narrow() ? "GDP per person, PPP (log scale)" : "GDP per person, PPP, constant 2021 international $", { type: "log", range: X.map(Math.log10), tickvals: [2500, 5000, 10000, 20000], ticktext: ["2,500", "5,000", "10,000", "20,000"] }), yaxis: axis("Remittances, % of GDP", { range: Y, ticksuffix: "%", tickvals: [0, 10, 20, 30] }),
      annotations: [{ xref: "paper", yref: "paper", x: 0.98, y: 0.98, text: `<b>${y}</b>`, showarrow: false, font: { size: narrow() ? 44 : 72, color: "#d5dbe3" } }, ...lab.map(l => ({ xref: "paper", x: l.x, y: l.y, text: l.iso === "PAK" ? "<b>Pakistan</b>" : country(l.iso), showarrow: false, yanchor: l.below ? "top" : "bottom", font: { size: 13 } }))],
    }));
    const p = at("PAK", y);
    $("#bubble-label").textContent = y;
    $("#bubble-title").textContent = `${y}: remittances are ${num(p.remit_gdp_pct)}% of Pakistan's GDP and ${num(at("NPL", y).remit_gdp_pct)}% of Nepal's`;
    table("bubble", () => ({ head: [`Country, ${y}`, "GDP per person, $", "Remittances, % of GDP", "Remittances, US$ bn"], rows: rows.map(r => [country(r.iso3), num(r.gdppc_ppp_const2021, 0), num(r.remit_gdp_pct), num(r.remit_usd_bn)]) }));
  };
  player($("#bubble-play"), $("#bubble-year"), years.length, years.length - 1, frame, REDUCED ? 1600 : 650);
};

Charts.radar = async () => {
  const d = await load("radar"), sel = $("#radar-period"), box = $("#radar");
  const short = { "Remittances, % of GDP": "Remittances", "CPI inflation, %": "Low<br>inflation", "GDP per capita, PPP": "Income", "External debt, % of GDP": "Low<br>debt", "Real GDP growth, %": "Growth", "Exchange-rate index (up = weaker)": "Stable<br>currency" };
  const metrics = Object.keys(short), isos = ["PAK", ...Story.meta.peers.filter(p => p !== "PAK")];
  sel.replaceChildren(...[...new Set(d.map(r => r.period))].map(p => new Option(p, p)));
  box.replaceChildren(...isos.map(i => { const c = document.createElement("div"); c.innerHTML = `<h4></h4><div class="plot" id="radar-${i}" role="img"></div>`; $("h4", c).textContent = country(i); return c; }));
  const show = () => {
    const row = (iso, m) => d.find(r => r.period === sel.value && r.iso3 === iso && r.metric === m), close = a => [...a, a[0]];
    const trace = (iso, fill) => ({ type: "scatterpolar", r: close(metrics.map(m => row(iso, m).score)), theta: close(metrics.map(m => short[m])), mode: "lines", fill: fill ? "toself" : "none", fillcolor: cColor(iso) + "4d", line: { color: cColor(iso), width: fill ? 2 : 1.5 }, customdata: close(metrics.map(m => [m, num(row(iso, m).value, Math.abs(row(iso, m).value) > 100 ? 0 : 1)])), hovertemplate: `<b>${country(iso)}</b><br>%{customdata[0]}: %{customdata[1]}<br>Score %{r:.0f}<extra></extra>` });
    isos.forEach(iso => {
      const ranked = metrics.map(m => [m, row(iso, m).score]);
      document.getElementById(`radar-${iso}`).setAttribute("aria-label", `Radar for ${country(iso)}: ` + ranked.map(([m, s]) => `${m} ${num(s, 0)}`).join(", "));
      draw(`radar-${iso}`, iso === "PAK" ? [trace("PAK", true)] : [trace(iso, true), trace("PAK", false)], layout({ margin: { l: 58, r: 58, t: 26, b: 44 }, polar: { bgcolor: "rgba(0,0,0,0)", radialaxis: { range: [0, 100], tickvals: [50, 100], showticklabels: false, gridcolor: "#d5dbe3", showline: false, ticks: "" }, angularaxis: { tickfont: { size: 11, color: COLOR.muted }, gridcolor: COLOR.grid, linecolor: "#c2c2c2", rotation: 90, direction: "clockwise" } } }));
    });
  };
  sel.onchange = () => { show(); fillTable(); };
  const fillTable = () => { const sub = d.filter(r => r.period === sel.value); const f = box.closest("figure").querySelector("details.data"); f.id ||= "radar-data"; table("radar", () => ({ head: [`Measure (${sel.value})`, "Better when", ...isos.map(country)], rows: metrics.map(m => [m, sub.find(r => r.metric === m).higher_is_better ? "higher" : "lower", ...isos.map(i => { const q = sub.find(r => r.metric === m && r.iso3 === i); return `${num(q.value, Math.abs(q.value) > 100 ? 0 : 1)} (score ${num(q.score, 0)})`; })]) })); };
  show(); fillTable();
};

/* ---------- Question 6 ---------- */
Charts.weo = async () => {
  const d = await load("weo"), sel = $("#outlook-metric"), first = 2026;
  const M = { NGDP_RPCH: ["Real GDP growth", "% per year"], PCPIPCH: ["Inflation", "% per year"], GGXWDG_NGDP: ["Government debt", "% of GDP"], GGXCNL_NGDP: ["Government budget balance", "% of GDP"], BCA_NGDPD: ["Current account balance", "% of GDP"] };
  sel.replaceChildren(...Object.entries(M).map(([k, v]) => new Option(v[0], k)));
  const ents = ["EGY", "LKA", "NPL", "BGD", "IND", "PEER_COMPOSITE", "PAK"];
  const show = () => {
    const ind = sel.value, [name, unit] = M[ind], traces = [], lab = [];
    ents.forEach(e => {
      const r = d.filter(q => q.entity_id === e && q.indicator_id === ind && q.value !== null).sort((a, b) => a.year - b.year), main = e === "PAK" || e === "PEER_COMPOSITE";
      const act = r.filter(q => !q.is_projection), pro = r.filter(q => q.is_projection), link = act.length ? [act[act.length - 1], ...pro] : pro, color = main ? cColor(e) : "#b3b3b3";
      const n = e === "PEER_COMPOSITE" ? (narrow() ? "S. Asia composite" : "South Asia composite") : country(e);
      [[act, "solid", "actual"], [link, main ? "4px,3px" : "2px,3px", "IMF projection"]].forEach(([s, dash, w], k) => traces.push({ x: s.map(q => q.year), y: s.map(q => q.value), mode: "lines", line: { color, width: main ? 3 : 1.3, dash }, customdata: s.map(q => q.is_projection ? "IMF projection" : "actual"), hovertemplate: `${n} %{x}: <b>%{y:.1f}</b> (%{customdata})<extra></extra>` }));
      const z = r[r.length - 1]; lab.push({ e, n, x: z.year, y: z.value, v: z.value, main });
    });
    const all = traces.flatMap(t => t.y), range = Math.max(...all) - Math.min(...all);
    spread(lab, range * 0.062);
    draw("weo", traces, layout({
      margin: { l: 56, r: narrow() ? 112 : 150, t: 16, b: 40 }, xaxis: axis("", { range: [narrow() ? 2019 : 2015, 2031], dtick: narrow() ? 5 : 2, showgrid: false }), yaxis: axis(`${name}, ${unit}`, { zeroline: true, zerolinecolor: COLOR.axis }),
      shapes: [{ type: "rect", xref: "x", yref: "paper", x0: first - 0.5, x1: 2031, y0: 0, y1: 1, fillcolor: "#eef2f7", line: { width: 0 }, layer: "below" }],
      annotations: [...lab.map(l => endLabel(l.x, l.y, "", { text: l.main ? `<b>${l.n}</b>` : l.n, font: { size: 12, color: l.main ? COLOR.ink : COLOR.muted } })), { x: first - 0.4, y: 1, yref: "paper", yanchor: "top", xanchor: "left", text: narrow() ? "Projected" : "IMF projections", showarrow: false, font: { size: 12, color: COLOR.muted } }],
    }));
    const avg = e => { const r = d.filter(q => q.entity_id === e && q.indicator_id === ind && q.year >= first && q.value !== null); return r.reduce((s, q) => s + q.value, 0) / r.length; };
    $("#outlook-title").textContent = `${name}: Pakistan averages ${num(avg("PAK"))}% in 2026–31, the South Asia composite ${num(avg("PEER_COMPOSITE"))}%`;
    $("#outlook-sub").textContent = `${name}, ${unit}. Solid = actual, dashed = IMF projection`;
    document.getElementById("weo").dataset.avg = avg("PAK");
    table("weo", () => { const ys = [...new Set(d.map(q => q.year))].sort((a, b) => a - b), o = [...ents].reverse(); return { head: ["Year", ...o.map(e => e === "PEER_COMPOSITE" ? "South Asia composite" : country(e))], rows: ys.map(y => [y, ...o.map(e => { const q = d.find(r => r.entity_id === e && r.indicator_id === ind && r.year === y); return q && q.value !== null ? num(q.value) + (q.is_projection ? " p" : "") : "n/a"; })]) }; });
  };
  sel.onchange = show; show();
};

/* ---------- Question 7 ---------- */
const indexChart = (id, key, marks, colour) => async () => {
  const d = (await load("ehi")).filter(r => r[key] !== null), low = marks ? (await load("results")).results.q7.ehi_lowest_years : [];
  const pts = d.filter(r => low.includes(r.year));
  draw(id, [{ x: d.map(r => r.year), y: d.map(r => r[key]), mode: "lines", line: { color: colour(), width: 2.5 }, hovertemplate: "%{x}: <b>%{y:.0f}</b><extra></extra>" },
    { x: pts.map(r => r.year), y: pts.map(r => r[key]), mode: "markers+text", marker: { color: colour(), size: 10, line: { color: "#fff", width: 2 } }, text: pts.map(r => `<b>${r.year}</b>`), textposition: pts.map(r => pts.some(q => q.year === r.year + 1 && q[key] < r[key]) ? "top right" : "bottom center"), textfont: { size: 13 }, hoverinfo: "skip", cliponaxis: false }],
    layout({ xaxis: axis("", { showgrid: false, dtick: 5 }), yaxis: axis("Index, 0–100", { range: [-14, 106], tickvals: [0, 25, 50, 75, 100] }) }));
  table(id, () => ({ head: ["Year", "Index"], rows: d.map(r => [r.year, num(r[key])]).reverse() }));
};
Charts.ehi = indexChart("ehi", "ehi_0_100", true, () => COLOR.pakistan);
Charts.dev = indexChart("dev", "dev_index_0_100", false, () => Story.meta.other_grey);

Charts.loadings = async () => {
  const d = [...await load("pca_loadings")].sort((a, b) => a.loading - b.loading), wrap = s => { const w = s.split(" "), n = narrow() ? 24 : 46, out = [""]; w.forEach(x => { if ((out[out.length - 1] + x).length > n) out.push(""); out[out.length - 1] += x + " "; }); return out.map(x => x.trim()).join("<br>"); };
  draw("loadings", [{ type: "bar", orientation: "h", x: d.map(r => r.loading), y: d.map(r => wrap(r.short_name)), marker: { color: d.map(r => Story.meta.loading_colors[r.loading < 0 ? "down" : "up"]) }, hovertemplate: "%{y}<br><b>%{x:.3f}</b><extra></extra>" }],
    layout({ margin: { l: 10, r: 16, t: 8, b: 44 }, bargap: 0.35, xaxis: axis("Loading on the first component", { zeroline: true, zerolinecolor: "#767676", nticks: 6 }), yaxis: axis("", { showgrid: false, ticks: "", tickfont: { size: 11.5, color: COLOR.ink } }) }));
  table("loadings", () => ({ head: ["Indicator", "Loading"], rows: [...d].reverse().map(r => [r.short_name, num(r.loading, 3)]) }));
};

/* ---------- Forecast ---------- */
Charts.fc = async () => {
  const d = await load("forecast"), res = (await load("results")).results.forecast, act = d.filter(r => r.run === "actual" && r.month >= "2022-01-01"), buttons = [...document.querySelectorAll(".pick[data-model]")];
  const top = Math.max(...d.filter(r => r.run === "forecast").map(r => r.hi95_usd_mn)) / 1000 * 1.08;       // the same scale for both models
  const show = model => {
    const f = d.filter(r => r.run === "forecast" && r.model === model), x = f.map(r => r.month), B = k => f.map(r => r[k] / 1000), start = act[act.length - 1];
    const band = (lo, hi, c) => [{ x, y: B(hi), mode: "lines", line: { width: 0 }, hoverinfo: "skip" }, { x, y: B(lo), mode: "lines", line: { width: 0 }, fill: "tonexty", fillcolor: c, hoverinfo: "skip" }];
    const violet = cColor("PEER_COMPOSITE");
    const peak = f[f.length - 1];
    draw("fc", [...band("lo95_usd_mn", "hi95_usd_mn", violet + "26"), ...band("lo80_usd_mn", "hi80_usd_mn", violet + "40"),
      { x: act.map(r => r.month), y: act.map(r => r.actual_usd_mn / 1000), mode: "lines", line: { color: COLOR.pakistan, width: 2.5 }, hovertemplate: "%{x|%b %Y}: <b>US$ %{y:.2f} bn</b><extra></extra>" },
      { x: [start.month, ...x], y: [start.actual_usd_mn / 1000, ...B("yhat_usd_mn")], mode: "lines", line: { color: violet, width: 2.5, dash: "6px,3px" }, customdata: [["", ""], ...f.map(r => [num(r.lo95_usd_mn / 1000), num(r.hi95_usd_mn / 1000)])], hovertemplate: "%{x|%b %Y} forecast: <b>US$ %{y:.2f} bn</b><br>95%: %{customdata[0]} to %{customdata[1]}<extra></extra>" }],
      layout({
        margin: { l: 56, r: 20, t: 16, b: 40 }, xaxis: axis("", { type: "date", showgrid: false, range: ["2022-01-01", "2028-07-15"] }), yaxis: axis("US$ billion per month", { range: [0, top] }),
        shapes: [{ type: "line", x0: start.month, x1: start.month, y0: 0, y1: 1, yref: "paper", line: { color: "#8c8c8c", width: 1, dash: "dot" } }],
        annotations: [{ x: start.month, y: 1, yref: "paper", yanchor: "top", xanchor: "right", xshift: -6, text: "Actual", showarrow: false, font: { color: COLOR.muted } }, { x: start.month, y: 1, yref: "paper", yanchor: "top", xanchor: "left", xshift: 6, text: "Forecast", showarrow: false, font: { color: COLOR.muted } }],
      }));
    const k = model.toLowerCase();
    $("#fc-title").textContent = `${model} expects US$ ${num(res[`${k}_fy2027_usd_mn`] / 1000)} billion in FY2026-27 and ${num(res[`${k}_fy2028_usd_mn`] / 1000)} billion in FY2027-28`;
    buttons.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.model === model)));
    table("fc", () => ({ head: [`Month (${model})`, "Forecast, US$ mn", "95% low", "95% high"], rows: f.map(r => [monthName(r.month), num(r.yhat_usd_mn, 0), num(r.lo95_usd_mn, 0), num(r.hi95_usd_mn, 0)]) }));
  };
  buttons.forEach(b => { b.onclick = () => show(b.dataset.model); });
  show(res.preferred_model);
};
