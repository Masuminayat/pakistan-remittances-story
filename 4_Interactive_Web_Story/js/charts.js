/* One function per chart. Each returns nothing, or {step(i)} when the scrolling text drives it. */
"use strict";
const Charts = {};
const country = iso => Story.meta.country_names[iso];
const cColor = iso => Story.meta.country_colors[iso];
const corridorColor = c => Story.meta.corridor_colors[c] || Story.meta.other_grey;

/* ---------- Question 1 ---------- */

const dark = () => cColor("PEER_COMPOSITE");
const complete = async () => (await load("remit_fy")).filter(r => r.is_complete_fy && r.fy_end_year >= 2001);
Charts.trend = async () => {
  const d = await complete();
  draw("trend", [{type:"bar",x:d.map(r=>r.fy_end_year),y:d.map(r=>r.value_usd_mn/1000),
    marker:{color:d.map(r=>r===d.at(-1)?COLOR.navy:COLOR.pakistan)},hovertemplate:"FY ending %{x} · US$ %{y:.1f} bn<extra></extra>"}],
    layout({xaxis:axis("Fiscal year ending in June",{dtick:5}),yaxis:axis("US$ billion")}));
  table("trend",()=>({head:["Fiscal year","US$ billion"],rows:d.map(r=>[r.fy_label,num(r.value_usd_mn/1000)])}));
};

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
    $("#flow-title").textContent = rows[0].corridor + " sends the most";
    $("#flow-year").setAttribute("aria-valuetext", fyName(y));
    table("flow", () => ({ head: ["Country", `${fyName(y)}, US$ mn`], rows: rows.map(r => [r.corridor, num(r.value_usd_mn, 0)]) }));
  };
  player($("#flow-play"), $("#flow-year"), years.length, years.length - 1, show, REDUCED ? 1600 : 800);
};

Charts.shares = async () => {
  const d = (await load("corridors_fy")).filter(r=>r.is_complete_fy);
  const years=(await complete()).map(r=>r.fy_end_year);
  const names=[...Story.meta.corridor_order.filter(c=>c!=="All others"),"All others"];
  const values=names.map(n=>years.map(y=>d.filter(r=>r.fy_end_year===y && (names.includes(r.corridor)?r.corridor:"All others")===n)
    .reduce((sum,r)=>sum+r.share_of_cash_pct,0)));
  draw("shares",names.map((name,i)=>({name,x:years,y:values[i],type:"bar",marker:{color:corridorColor(name)},
      hovertemplate:name+" · %{x} · %{y:.1f}%<extra></extra>"})),layout({barmode:"stack",showlegend:true,legend:{orientation:"h",y:1.04,yanchor:"bottom",font:{size:11}},
      xaxis:axis("Fiscal year ending in June",{dtick:5}),yaxis:axis("Share of cash (%)",{range:[0,100]})}));
  table("shares",()=>({head:["Year",...names],rows:years.map((y,i)=>[fyName(y),...values.map(a=>num(a[i])+"%")])}));
};

Charts.monthly = async () => {
  const fy=(await complete()).at(-1).fy_label;
  const d=(await load("pk_monthly")).filter(r=>r.fy_label===fy);
  const eid=r=>r.eid_fitr_in_month?"Fitr":r.eid_adha_in_month?"Adha":"";
  draw("monthly",[{type:"bar",x:d.map(r=>monthName(r.month).slice(0,3)),y:d.map(r=>r.remit_total_usd_mn/1000),
      marker:{color:d.map(r=>eid(r)?COLOR.navy:"#98c8f9")},text:d.map(eid),textposition:"outside",cliponaxis:false,
      hovertemplate:"%{x} · US$ %{y:.2f} bn<extra></extra>"}],
      layout({margin:{l:55,r:15,t:36,b:65},xaxis:axis(fy,{type:"category",tickangle:narrow()?-55:0}),yaxis:axis("US$ billion")}));
  table("monthly",()=>({head:["Month","US$ billion","Eid"],rows:d.map(r=>[monthName(r.month),num(r.remit_total_usd_mn/1000,2),eid(r)])}));
};

Charts.scatter = async () => {
  const {from,to}=$("#scatter").dataset;
  const d=(await load("pk_monthly")).filter(r=>r.month>=from && r.month<=to && r.fx_dlog12!==null && r.remit_dlog12!==null);
  const x=d.map(r=>r.fx_dlog12), y=d.map(r=>r.remit_dlog12);
  const mean=a=>a.reduce((s,v)=>s+v,0)/a.length, mx=mean(x), my=mean(y);
  const slope=mean(x.map((v,i)=>(v-mx)*(y[i]-my)))/mean(x.map(v=>(v-mx)**2));
  const ends=[Math.min(...x),Math.max(...x)];
  draw("scatter",[{x,y,text:d.map(r=>monthName(r.month)),mode:"markers",marker:{color:COLOR.pakistan,opacity:0.65},
      hovertemplate:"%{text} · rupee fall %{x:.1f}% · transfers %{y:.1f}%<extra></extra>"},
    {x:ends,y:ends.map(v=>my+slope*(v-mx)),mode:"lines",line:{dash:"dash",color:dark()},hoverinfo:"skip"}],
    layout({xaxis:axis("Rupee fall vs dollar (approx. %)"),yaxis:axis("Transfer growth (approx. %)")}));
  table("scatter",()=>({head:["Month","Rupee fall, approx. %","Transfer growth, approx. %"],rows:d.map((r,i)=>[monthName(r.month),num(x[i]),num(y[i])])}));
};

Charts.peers = async () => {
  const k="BX.TRF.PWKR.DT.GD.ZS";
  const d=(await load("peers_annual")).filter(r=>r.year===2025 && Story.meta.peers.includes(r.iso3)).sort((a,b)=>b[k]-a[k]);
  draw("peers",[{type:"bar",orientation:"h",x:d.map(r=>r[k]),y:d.map(r=>country(r.iso3)),text:d.map(r=>num(r[k])+"%"),
    textposition:"outside",cliponaxis:false,marker:{color:d.map(r=>cColor(r.iso3))},hovertemplate:"%{y} · %{x:.1f}%<extra></extra>"}],
    layout({margin:{l:86,r:45,t:16,b:55},xaxis:axis("Share of GDP (%)"),yaxis:axis("",{autorange:"reversed"})}));
  table("peers",()=>({head:["Country","Share of GDP (%)"],rows:d.map(r=>[country(r.iso3),num(r[k])])}));
};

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
    $("#bubble-title").textContent = "Income and reliance in " + y;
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


Charts.weo = async () => {
  const d=await load("weo"), traces=[], annotations=[];
  for (const iso of ["PAK","PEER_COMPOSITE"]) {
    const a=d.filter(r=>r.entity_id===iso).sort((r,s)=>r.year-s.year);
    const name=iso==="PAK"?"Pakistan":"South Asia", color=cColor(iso);
    const actual=a.filter(r=>!r.is_projection), forecast=[actual.at(-1),...a.filter(r=>r.is_projection)];
    for (const rows of [actual,forecast]) traces.push({x:rows.map(r=>r.year),y:rows.map(r=>r.value),mode:"lines",
      line:{color,width:3,dash:rows===actual?"solid":"dash"},hovertemplate:name+" · %{x} · %{y:.1f}%<extra></extra>"});
    annotations.push(endLabel(a.at(-1).year,a.at(-1).value,name,{font:{color,size:12}}));
  }
  draw("weo",traces,layout({annotations,margin:{l:50,r:88,t:16,b:50},xaxis:axis("Year"),yaxis:axis("Real GDP growth (%)")}));
  table("weo",()=>({head:["Economy","Year","Growth (%)","Period"],rows:d.map(r=>[r.entity_id==="PAK"?"Pakistan":"South Asia",r.year,num(r.value),r.is_projection?"Forecast":"Actual"])}));
};

Charts.ehi = async () => {
  const d=await load("ehi");
  draw("ehi",[{mode:"lines+markers",x:d.map(r=>r.year),y:d.map(r=>r.ehi_0_100),line:{color:COLOR.pakistan,width:3},
    hovertemplate:"%{x} · %{y:.0f}<extra></extra>"}],layout({xaxis:axis("Year"),yaxis:axis("Economic health")}));
  table("ehi",()=>({head:["Year","Economic health"],rows:d.map(r=>[r.year,num(r.ehi_0_100)])}));
};

Charts.fc = async () => {
  const act=(await load("pk_monthly")).filter(r=>r.month>="2020-01-01" && r.remit_total_usd_mn!==null);
  const fc=await load("forecast");
  const series=(rows,key,line,name,extra={})=>({x:rows.map(r=>r.month),y:rows.map(r=>r[key]/1000),mode:"lines",line,name,
    hovertemplate:name+" · %{x|%b %Y} · US$ %{y:.2f} bn<extra></extra>",...extra});
  draw("fc",[series(fc,"lo80_usd_mn",{width:0},"",{hoverinfo:"skip",hovertemplate:null}),
    series(fc,"hi80_usd_mn",{width:0},"Likely range",{fill:"tonexty",fillcolor:"rgba(37,125,224,0.24)",hoverinfo:"skip",hovertemplate:null}),
    series(act,"remit_total_usd_mn",{color:COLOR.pakistan,width:2.5},"Actual"),
    series(fc,"yhat_usd_mn",{color:dark(),dash:"dash",width:2.5},"Forecast")],
    layout({xaxis:axis("Month"),yaxis:axis("US$ billion")}));
  table("fc",()=>({head:["Month","Period","US$ billion","Likely range (bn)"],rows:[
    ...act.map(r=>[monthName(r.month),"Actual",num(r.remit_total_usd_mn/1000,2),"—"]),
    ...fc.map(r=>[monthName(r.month),"Forecast",num(r.yhat_usd_mn/1000,2),num(r.lo80_usd_mn/1000,2)+" to "+num(r.hi80_usd_mn/1000,2)])]}));
};
