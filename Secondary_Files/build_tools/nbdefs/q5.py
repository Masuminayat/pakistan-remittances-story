"""05_q5_peers: Pakistan vs India, Bangladesh, Sri Lanka, Nepal, Egypt and the WB South Asia aggregate."""
from ..nb import code, md


def cells():
    return [
        md("""
# 05 · Q5: Pakistan vs South Asian peers (2000–2025)
**Question (proposal Q5):** how does Pakistan compare with India, Bangladesh, Sri Lanka, Nepal and Egypt (and the
World Bank South Asia aggregate) on remittances % of GDP, inflation, GDP per capita (PPP), external debt (level and
% of GDP), growth and the exchange rate?

**Method.** World Bank WDI (2026 release) for the six economies + `SAS`; GDP per capita PPP from OWID in constant 2021
international $ (comparable over time; the WB current-PPP series is kept for level tables). External debt % GDP =
DT.DOD.DECT.CD / NY.GDP.MKTP.CD × 100 (derived, Phase 2). Exchange rate as an index of LCU per US$ (2000 = 100;
higher = weaker currency); `SAS` has no exchange rate. **Note:** the WB "South Asia" aggregate **excludes Pakistan**
(WB now classifies Pakistan in Middle East & North Africa; verified in the audit), and Egypt is a non-South-Asian
comparator chosen in the proposal (large remittance receiver, similar IMF-programme history).

**Course link:** small multiples / faceting and consistent colour for the same entity (Gestalt similarity,
Lectures 3a and 12); ranking table instead of a cluttered radar for exact values (the radar is in the web story).
"""),
        code("""
m = P("fact_macro_annual"); dc = P("dim_country").set_index("iso3")
ECON = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY", "SAS"]
IND = {"BX.TRF.PWKR.DT.GD.ZS": ("Remittances, % of GDP", "% of GDP", True),
       "FP.CPI.TOTL.ZG": ("CPI inflation", "annual %", False),
       "OWID.GDPPC_PPP_2021": ("GDP per capita, PPP", "const. 2021 int'l $", True),
       "DERIVED.DEBT_GDP_PCT": ("External debt, % of GDP", "% of GDP", False),
       "NY.GDP.MKTP.KD.ZG": ("Real GDP growth", "annual %", True),
       "FX_IDX": ("Exchange rate index (LCU per US$)", "2000 = 100, ↑ = weaker", False)}
w = m[m.iso3.isin(ECON) & m.year.between(2000, 2025)].pivot_table(index=["iso3", "year"], columns="indicator_code", values="value")
fx0 = w["PA.NUS.FCRF"].xs(2000, level="year")
w["FX_IDX"] = w["PA.NUS.FCRF"] / w.index.get_level_values("iso3").map(fx0) * 100
w = w.reset_index()
last = int(w.dropna(subset=["BX.TRF.PWKR.DT.GD.ZS"]).year.max())
latest = w[w.year == last].set_index("iso3")[list(IND)]
avg5 = w[w.year.between(last - 4, last)].groupby("iso3")[list(IND)].mean()
six = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY"]
def ranks(df):
    \"\"\"Rank 1 = best among the six economies (direction per indicator).\"\"\"
    return pd.DataFrame({c: df.loc[six, c].rank(ascending=not hb).astype(int) for c, (_, _, hb) in IND.items()})
rk_last, rk_avg = ranks(latest), ranks(avg5)
SHORTNAME = {"BX.TRF.PWKR.DT.GD.ZS": "remittances/GDP", "FP.CPI.TOTL.ZG": "inflation", "OWID.GDPPC_PPP_2021": "income per head",
             "DERIVED.DEBT_GDP_PCT": "external debt/GDP", "NY.GDP.MKTP.KD.ZG": "growth", "FX_IDX": "currency stability"}
rank_txt = ", ".join(f"{SHORTNAME[c]} #{rk_last.loc['PAK', c]}" for c in IND)
latest.round(1)
"""),
        md("## Chart 1 · Six indicators, six economies (small multiples, one scale per panel)"),
        code("""
fig, axs = plt.subplots(2, 3, figsize=(13, 7.6), sharex=True)
for a, (code_, (title, unit, _)) in zip(axs.flat, IND.items()):
    for iso in ECON:
        s = w[w.iso3 == iso].set_index("year")[code_].dropna()
        if s.empty:
            continue
        a.plot(s.index, s, color=style.COUNTRY_COLORS[iso], lw=style.line_width(iso),
               ls="--" if iso == "SAS" else "-", zorder=5 if iso == "PAK" else 2, label=dc.country[iso] if iso != "SAS" else "WB South Asia (excl. PAK)")
    a.set_title(f"{title}", loc="left", fontsize=10); a.set_ylabel(unit, fontsize=8)
    a.set_xlim(2000, last + 5)
C.log_axis(axs[1, 2], "y", [100, 200, 300, 500, 1000, 2000]); axs[1, 2].set_ylabel("2000 = 100 (log scale)", fontsize=8)
h, _ = axs[0, 0].get_legend_handles_labels()
pick = [ECON.index("PAK"), ECON.index("IND")] + ([ECON.index("SAS")] if "SAS" in ECON else [])
fig.legend([h[i] for i in pick], ["Pakistan", "The five peers (codes at the line ends)", "WB South Asia (excl. PAK)"][:len(pick)], loc="upper center", ncol=3, fontsize=8.5, bbox_to_anchor=(0.5, 0.95))
fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.canvas.draw()
for a, code_ in zip(axs.flat, IND):                      # the peers are all grey, so every line carries its code; labels keep a minimum distance
    frac = lambda v: a.transAxes.inverted().transform(a.transData.transform((last, v)))[1]
    lab = sorted((frac(latest.loc[i, code_]), i) for i in six if pd.notna(latest.loc[i, code_]))
    ys = [y_ for y_, _ in lab]
    for k in range(1, len(ys)): ys[k] = max(ys[k], ys[k - 1] + 0.062)
    over = max(0, ys[-1] - 0.97); ys = [y_ - over for y_ in ys]
    for k in range(len(ys) - 2, -1, -1): ys[k] = min(ys[k], ys[k + 1] - 0.062)
    for y_, (_, i) in zip(ys, lab):
        a.annotate(f"{i} {latest.loc[i, code_]:,.1f}", (last + 0.4, y_), xycoords=a.get_xaxis_transform(), fontsize=7.5, va="center",
                   color=style.INK["primary" if i == "PAK" else "secondary"], fontweight="bold" if i == "PAK" else "normal")
fig.suptitle(f"Pakistan's rank among the six economies in {last} (1 = best): {rank_txt}",
             x=0.01, ha="left", fontweight="bold", fontsize=12.5)
fig.tight_layout(rect=(0, 0, 1, 0.92))
style.source_note(fig, C.src("wb") + " GDP per capita: " + C.src("owid") + " External debt % GDP derived (DT.DOD.DECT.CD / NY.GDP.MKTP.CD).")
f1 = C.save(fig, "05_q5_small_multiples")
"""),
        md("## Chart 2 · Where Pakistan ranks among the six economies (latest year and 5-year average)"),
        code("""
tbl = latest.loc[six].copy()
fig, ax = plt.subplots(figsize=(12, 4.2)); ax.axis("off")
cols = [IND[c][0] for c in IND]
cell = [[f"{tbl.loc[i, c]:,.1f}  (#{rk_last.loc[i, c]})" for c in IND] for i in six]
t = ax.table(cellText=cell, rowLabels=[dc.country[i] for i in six], colLabels=["Remittances\\n% of GDP", "CPI inflation\\n%", "GDP per capita\\nPPP, 2021 $", "External debt\\n% of GDP",
                        "Real GDP\\ngrowth, %", "Exchange rate\\nindex, 2000=100"],
             loc="center", cellLoc="center")
t.auto_set_font_size(False); t.set_fontsize(8.5); t.scale(1, 1.7)
for (r_, c_), cl in t.get_celld().items():
    cl.set_edgecolor(style.INK["grid"])
    if r_ == 0: cl.set_text_props(fontweight="bold"); cl.set_height(0.2)
    if r_ == 1: cl.set_facecolor("#e6f0fc")      # Pakistan row (light tint of the Pakistan blue)
best = [cols[i] for i, c in enumerate(IND) if rk_last.loc["PAK", c] == 1]
worst = [cols[i] for i, c in enumerate(IND) if rk_last.loc["PAK", c] == 6]
bestr = rk_last.loc["PAK"].min(); worstr = rk_last.loc["PAK"].max()
ax.set_title(f"{last}: Pakistan's best rank is #{bestr} of 6 ({', '.join(SHORTNAME[c] for c in IND if rk_last.loc['PAK', c] == bestr)}), "
             f"its worst #{worstr} ({', '.join(SHORTNAME[c] for c in IND if rk_last.loc['PAK', c] == worstr)})", loc="left", fontweight="bold")
style.source_note(fig, C.src("wb") + " Rank 1 = best: higher is better for remittances, income and growth; lower is better for inflation, debt and depreciation.")
f2 = C.save(fig, "05_q5_rank_table")
"""),
        md("## Chart 3 · External debt: level and burden"),
        code("""
d = w[w.year == last].set_index("iso3").loc[six]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
o = d["DT.DOD.DECT.CD"].sort_values()
a1.barh([dc.country[i] for i in o.index], o / 1e9, color=[style.COUNTRY_COLORS[i] for i in o.index], height=0.65)
for k, v in enumerate(o / 1e9): a1.text(v + 8, k, f"{v:,.0f}", va="center", fontsize=8)
a1.set_xlabel("External debt stock, US$ bn"); a1.grid(axis="y", visible=False); a1.set_xlim(0, o.max() / 1e9 * 1.15)
o2 = d["DERIVED.DEBT_GDP_PCT"].sort_values()
a2.barh([dc.country[i] for i in o2.index], o2, color=[style.COUNTRY_COLORS[i] for i in o2.index], height=0.65)
for k, v in enumerate(o2): a2.text(v + 0.8, k, f"{v:.1f}%", va="center", fontsize=8)
a2.set_xlabel("External debt, % of GDP"); a2.grid(axis="y", visible=False); a2.set_xlim(0, o2.max() * 1.2)
fig.suptitle(f"{last}: Pakistan owes US$ {d.loc['PAK', 'DT.DOD.DECT.CD']/1e9:,.0f} bn abroad ({d.loc['PAK', 'DERIVED.DEBT_GDP_PCT']:.0f}% of GDP), "
             f"vs {d['DERIVED.DEBT_GDP_PCT'].drop('PAK').min():.0f}–{d['DERIVED.DEBT_GDP_PCT'].drop('PAK').max():.0f}% for the peers",
             x=0.01, ha="left", fontweight="bold", fontsize=11.5)
fig.tight_layout(rect=(0, 0, 1, 0.93))
style.source_note(fig, C.src("wb") + " DT.DOD.DECT.CD; % of GDP derived with NY.GDP.MKTP.CD.")
f3 = C.save(fig, "05_q5_external_debt")
"""),
        md("## Chart 4 · Remittance dependence vs income: 2000 → latest (static preview of the web bubble chart)"),
        code("""
fig, ax = plt.subplots(figsize=(9.5, 5.6))
for iso in six:
    s = w[w.iso3 == iso].set_index("year")[["OWID.GDPPC_PPP_2021", "BX.TRF.PWKR.DT.GD.ZS"]].dropna()
    s = s.loc[[2000, last]]
    col = style.PAKISTAN if iso == "PAK" else style.CONTEXT_GREY
    ax.annotate("", xy=(s.iloc[1, 0], s.iloc[1, 1]), xytext=(s.iloc[0, 0], s.iloc[0, 1]),
                arrowprops=dict(arrowstyle="-|>", color=col, lw=2.2 if iso == "PAK" else 1.2))
    ax.scatter(*s.iloc[0], s=25, facecolor="white", edgecolor=col, zorder=3)
    ax.scatter(*s.iloc[1], s=45, color=col, zorder=3)
    ax.annotate(dc.country[iso], s.iloc[1], xytext=(5, 4), textcoords="offset points", fontsize=8.5,
                fontweight="bold" if iso == "PAK" else "normal")
C.log_axis(ax, "x", [2000, 3000, 5000, 10000, 20000])
dchg = {iso: (w[(w.iso3 == iso) & (w.year == last)]["BX.TRF.PWKR.DT.GD.ZS"].iloc[0] /
              w[(w.iso3 == iso) & (w.year == 2000)]["BX.TRF.PWKR.DT.GD.ZS"].iloc[0]) for iso in six}
top_mult = max(dchg, key=dchg.get)
C.finish(fig, ax, f"Remittances/GDP grew ×{dchg['PAK']:.1f} in Pakistan since 2000; the largest multiple was "
         f"{dc.country[top_mult]} (×{dchg[top_mult]:.1f}) (○ 2000 → ● {last})",
         "Personal remittances, % of GDP", C.src("wb") + " x-axis: " + C.src("owid"),
         xlabel="GDP per capita, PPP, constant 2021 int'l $ (log scale)")
f4 = C.save(fig, "05_q5_remit_vs_income")
"""),
        md("## Results → `results.json`"),
        code("""
SHORT = {"BX.TRF.PWKR.DT.GD.ZS": "remit_gdp", "FP.CPI.TOTL.ZG": "inflation", "OWID.GDPPC_PPP_2021": "gdppc_ppp",
         "DERIVED.DEBT_GDP_PCT": "extdebt_gdp", "NY.GDP.MKTP.KD.ZG": "growth", "FX_IDX": "fx_idx"}
res = {"latest_year": R(last, "year", "WB WDI")}
for code_ in IND:
    k = SHORT[code_]
    for iso in ECON:
        if iso in latest.index and pd.notna(latest.loc[iso, code_]):
            res[f"{k}_{iso.lower()}_{last}"] = R(latest.loc[iso, code_], IND[code_][1], code_)
    res[f"{k}_pak_rank_{last}"] = R(int(rk_last.loc["PAK", code_]), "rank of 6", "1 = best")
    res[f"{k}_pak_rank_avg5"] = R(int(rk_avg.loc["PAK", code_]), "rank of 6", f"{last-4}–{last} average")
    p0 = w[(w.iso3 == "PAK") & (w.year == 2000)][code_]
    if len(p0) and pd.notna(p0.iloc[0]):
        res[f"{k}_pak_2000"] = R(p0.iloc[0], IND[code_][1], code_)
res["ext_debt_usd_bn_pak"] = R(d.loc["PAK", "DT.DOD.DECT.CD"] / 1e9, "US$ bn", "DT.DOD.DECT.CD")
res["pak_best_on"] = R(best, "indicators", "rank #1"); res["pak_worst_on"] = R(worst, "indicators", "rank #6")
res["pak_best_rank"] = R(int(bestr), "rank of 6", "latest year"); res["pak_worst_rank"] = R(int(worstr), "rank of 6", "latest year")
res["remit_gdp_multiple_pak"] = R(dchg["PAK"], "x", "2000 → latest"); res["remit_gdp_top_multiple_country"] = R(top_mult, "iso3", "2000 → latest")
res["figures"] = R([f1, f2, f3, f4], "paths", "this notebook")
RS.save_section("q5", res); pd.Series({k: v["value"] for k, v in res.items()}).head(60)
"""),
        md("## Answer (Q5), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["q5"].items()}; L = q["latest_year"]
Markdown(f'''
**Answer ({L}).** Remittances are worth **{q[f"remit_gdp_pak_{L}"]:.1f}% of GDP** in Pakistan (rank #{q[f"remit_gdp_pak_rank_{L}"]} of 6;
{q["remit_gdp_pak_2000"]:.1f}% in 2000) vs {q[f"remit_gdp_ind_{L}"]:.1f}% India, {q[f"remit_gdp_bgd_{L}"]:.1f}% Bangladesh,
{q[f"remit_gdp_lka_{L}"]:.1f}% Sri Lanka, {q[f"remit_gdp_npl_{L}"]:.1f}% Nepal, {q[f"remit_gdp_egy_{L}"]:.1f}% Egypt and
{q[f"remit_gdp_sas_{L}"]:.1f}% for WB South Asia (excl. Pakistan). Inflation was {q[f"inflation_pak_{L}"]:.1f}% (rank #{q[f"inflation_pak_rank_{L}"]};
5-year average rank #{q["inflation_pak_rank_avg5"]}). GDP per capita (PPP, const. 2021 $) was {q[f"gdppc_ppp_pak_{L}"]:,.0f}
(rank #{q[f"gdppc_ppp_pak_rank_{L}"]}). External debt was US$ {q["ext_debt_usd_bn_pak"]:,.0f} bn,
{q[f"extdebt_gdp_pak_{L}"]:.0f}% of GDP (rank #{q[f"extdebt_gdp_pak_rank_{L}"]}). Real growth {q[f"growth_pak_{L}"]:.1f}%
(rank #{q[f"growth_pak_rank_{L}"]}; 5-year rank #{q["growth_pak_rank_avg5"]}). The rupee's exchange-rate index stands at
{q[f"fx_idx_pak_{L}"]:,.0f} (2000 = 100; rank #{q[f"fx_idx_pak_rank_{L}"]}). Pakistan's best rank is #{q["pak_best_rank"]} and its worst #{q["pak_worst_rank"]} of 6: it is
nowhere the leader and nowhere the laggard, but sits in the lower half on income, growth and currency stability.

**Caveats.** One year can mislead (hence the 5-year ranks); Pakistan's national accounts are fiscal-year based in the
WB data; Egypt is not South Asian; the WB SAS aggregate excludes Pakistan; exchange-rate indices compare each
currency with its own 2000 level, not with each other.
''')
"""),
    ]
