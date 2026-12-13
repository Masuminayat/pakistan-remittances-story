"""06_q6_outlook: IMF WEO October 2026 projections 2026–2031, Pakistan vs South Asia."""
from ..nb import code, md


def cells():
    return [
        md("""
# 06 · Q6: IMF outlook 2026–2031 (WEO October 2026)
**Question (proposal Q6):** what does the IMF project for Pakistan's growth and inflation over the next five years,
compared with South Asia, and how do the fiscal balance, government debt and current account compare?

**Method.** IMF WEO October 2026 (history + projections to 2031). Each series carries its own `is_projection` flag
(from the WEO `LATEST_ACTUAL_ANNUAL_DATA` field, with the verified fiscal-year mapping). Pakistan is compared with
each peer, with a **South Asia peer composite** (India, Bangladesh, Sri Lanka, Nepal) built with the **WEO
aggregation method**: PPP-GDP weights for growth, log-difference weighting for inflation, US$ GDP weights for the
fiscal and current-account ratios (validated in Phase 3 by rebuilding the IMF's own G505 group from its 30 members
within 0.01 pp), and with the official groups **G505** (Emerging & Developing Asia) and **G400** (Middle East &
Central Asia, Pakistan's IMF group). Actuals are solid lines; projections are dashed on a shaded background.

**Fiscal-year bases (footnote on every chart):** Pakistan, Bangladesh, Egypt Jul/Jun and Nepal Aug/Jul (year = FY end);
India Apr/Mar (year = FY start); Sri Lanka calendar year.

**Course link:** time-series with uncertainty and labelled projections (Lecture 13); small multiples (Lecture 12).
"""),
        code("""
weo = P("fact_weo")
ENT = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY", "PEER_COMPOSITE", "G505", "G400"]
KEY = {"NGDP_RPCH": ("Real GDP growth", "annual %"), "PCPIPCH": ("Inflation (average CPI)", "annual %"),
       "GGXCNL_NGDP": ("Fiscal balance", "% of GDP, net lending"),
       "GGXWDG_NGDP": ("General government gross debt", "% of GDP"), "BCA_NGDPD": ("Current account balance", "% of GDP")}
FY_NOTE = ("Fiscal years: PAK, BGD, EGY Jul/Jun and NPL Aug/Jul (year = FY end); IND Apr/Mar (year = FY start); "
           "LKA calendar. PEER_COMPOSITE = IND+BGD+LKA+NPL, WEO aggregation method.")
names = P("dim_country").set_index("iso3").country.to_dict()
names.update({"PEER_COMPOSITE": "South Asia peer composite", "G505": "IMF Emerging & Developing Asia", "G400": "IMF Middle East & Central Asia"})
x = weo[weo.entity_id.isin(ENT) & weo.indicator_id.isin(list(KEY) + ["NGDPD"])]
proj = x[x.year.between(2026, 2031)]
full = pd.MultiIndex.from_product([ENT, list(KEY) + ["NGDPD"], range(2026, 2032)], names=["entity_id", "indicator_id", "year"])
missing = pd.DataFrame(index=full.difference(proj.dropna(subset=["value"]).set_index(["entity_id", "indicator_id", "year"]).index)).reset_index()
print("Missing projection cells 2026–2031:"); print(missing.groupby(["entity_id", "indicator_id"]).year.agg(["min", "max", "count"]))
avg = proj.groupby(["entity_id", "indicator_id"]).value.mean().unstack().round(6)      # as stored: 4.15 is shown as 4.2 everywhere
avg.loc[ENT, list(KEY)].round(2)
"""),
        md("## Chart 1 · Pakistan vs the South Asia composite and the IMF groups, 2015–2031"),
        code("""
SHOW = ["PAK", "PEER_COMPOSITE", "G505", "G400"]
COL = {"PAK": style.PAKISTAN, "PEER_COMPOSITE": style.COUNTRY_COLORS["PEER_COMPOSITE"], "G505": style.COUNTRY_COLORS["G505"],
       "G400": style.COUNTRY_COLORS["G400"]}
fig, axs = plt.subplots(2, 3, figsize=(13.5, 7.6), sharex=True)
for a, (ind, (title, unit)) in zip(axs.flat, KEY.items()):
    a.axvspan(2025.5, 2031.5, color=style.INK["grid"], alpha=0.6, lw=0)
    for e in SHOW:
        s = x[(x.entity_id == e) & (x.indicator_id == ind) & x.year.between(2015, 2031)].set_index("year").sort_index()
        if s.empty: continue
        act, pr = s[~s.is_projection], s[s.is_projection]
        lw = style.line_width("PAK" if e == "PAK" else "X")
        a.plot(act.index, act.value, color=COL[e], lw=lw, label=names[e])
        if len(pr):
            bridge = pd.concat([act.tail(1), pr]) if len(act) else pr
            a.plot(bridge.index, bridge.value, color=COL[e], lw=lw, ls="--")
    a.set_title(title, loc="left", fontsize=10); a.set_ylabel(unit, fontsize=8)
    a.axhline(0, color=style.INK["axis"], lw=0.6)
    a.set_xticks(range(2015, 2032, 4))
    a.text(2025.6, 0.97, "IMF projection", transform=a.get_xaxis_transform(), fontsize=7, va="top", color=style.INK["secondary"])
ax_t = axs.flat[5]; ax_t.axis("off")
g_pak, g_cmp = avg.loc["PAK", "NGDP_RPCH"], avg.loc["PEER_COMPOSITE", "NGDP_RPCH"]
i_pak, i_cmp = avg.loc["PAK", "PCPIPCH"], avg.loc["PEER_COMPOSITE", "PCPIPCH"]
ax_t.text(0, 0.95, "Average 2026–2031 (IMF projection)", fontweight="bold", fontsize=10, va="top", transform=ax_t.transAxes)
rows = [("", "Growth", "Inflation")] + [(names[e][:30], f"{avg.loc[e, 'NGDP_RPCH']:.1f}%", f"{avg.loc[e, 'PCPIPCH']:.1f}%") for e in SHOW]
for k, (n_, g_, i_) in enumerate(rows):
    y_ = 0.82 - k * 0.11; wgt = "bold" if k == 0 or n_ == "Pakistan" else "normal"
    ax_t.text(0, y_, n_, fontsize=9, transform=ax_t.transAxes, fontweight=wgt)
    ax_t.text(0.68, y_, g_, fontsize=9, transform=ax_t.transAxes, ha="right", fontweight=wgt)
    ax_t.text(0.95, y_, i_, fontsize=9, transform=ax_t.transAxes, ha="right", fontweight=wgt)
h, l = axs.flat[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=4, fontsize=8.5, bbox_to_anchor=(0.5, 0.945))
fig.suptitle(f"IMF projects Pakistan to grow {g_pak:.1f}% a year in 2026–31 vs {g_cmp:.1f}% for its South Asian peers; "
             f"inflation {i_pak:.1f}% vs {i_cmp:.1f}%", x=0.01, ha="left", fontweight="bold", fontsize=12.5)
fig.tight_layout(rect=(0, 0, 1, 0.92))
style.source_note(fig, C.src("weo") + " Solid = actual, dashed = projection. " + FY_NOTE)
f1 = C.save(fig, "06_q6_outlook_lines")
"""),
        md("## Chart 2 · Every peer: average 2026–2031 projection (dot plot)"),
        code("""
fig, axs = plt.subplots(1, 5, figsize=(14, 4.6), sharey=True)
order = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY", "PEER_COMPOSITE", "G505", "G400"]
for a, (ind, (title, unit)) in zip(axs, KEY.items()):
    v = avg.loc[order, ind]
    for k, e in enumerate(order):
        col = style.PAKISTAN if e == "PAK" else (style.COUNTRY_COLORS["PEER_COMPOSITE"] if e == "PEER_COMPOSITE" else style.CONTEXT_GREY)
        a.plot([0, v[e]], [k, k], color=style.INK["grid"], lw=1.2, zorder=1)
        a.scatter(v[e], k, s=60 if e == "PAK" else 40, color=col, zorder=3)
        a.text(v[e], k - 0.32, f"{v[e]:.1f}", ha="center", fontsize=7.5)
    a.axvline(0, color=style.INK["axis"], lw=0.7); a.set_title(title, fontsize=9, loc="left"); a.set_xlabel(unit, fontsize=8)
    a.grid(axis="y", visible=False); a.grid(axis="x", visible=True)
axs[0].set_yticks(range(len(order))); axs[0].set_yticklabels([names[e] if e != "PEER_COMPOSITE" else "South Asia composite" for e in order], fontsize=8.5)
axs[0].invert_yaxis()
rk = avg.loc[["PAK", "IND", "BGD", "LKA", "NPL", "EGY"], "NGDP_RPCH"].rank(ascending=False)
fig.suptitle(f"Average 2026–31: Pakistan's projected growth ranks #{int(rk['PAK'])} of 6; its government debt "
             f"({avg.loc['PAK', 'GGXWDG_NGDP']:.0f}% of GDP) vs the composite's {avg.loc['PEER_COMPOSITE', 'GGXWDG_NGDP']:.0f}%",
             x=0.01, ha="left", fontweight="bold", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.93))
style.source_note(fig, C.src("weo") + " Mean of annual projections 2026–2031. " + FY_NOTE)
f2 = C.save(fig, "06_q6_peer_dots")
"""),
        md("## Chart 3 · Growth gap: Pakistan minus the South Asia composite"),
        code("""
gp = x[(x.entity_id == "PAK") & (x.indicator_id == "NGDP_RPCH")].set_index("year")
gc = x[(x.entity_id == "PEER_COMPOSITE") & (x.indicator_id == "NGDP_RPCH")].set_index("year")
gap = (gp.value - gc.value).loc[2005:2031].dropna(); isp = (gp.is_projection | gc.is_projection).loc[gap.index]
fig, ax = plt.subplots(figsize=(10.5, 4.2))
ax.bar(gap.index, gap, color=[style.CONTEXT_GREY if p else (style.PAKISTAN if v >= 0 else style.DIVERGING["neg"]) for v, p in zip(gap, isp)],
       hatch=None, width=0.72)
for yv, v, p in zip(gap.index, gap, isp):
    if p: ax.bar(yv, v, width=0.72, fill=False, hatch="///", edgecolor=style.INK["secondary"], lw=0)
ax.axhline(0, color=style.INK["primary"], lw=0.8)
n_below = int((gap[~isp] < 0).sum()); n_act = int((~isp).sum())
C.finish(fig, ax, f"Pakistan grew slower than its South Asian peers in {n_below} of {n_act} actual years since 2005; the IMF "
         f"projects a gap of {gap[isp].mean():+.1f} pp a year to 2031", "Growth difference, percentage points",
         C.src("weo") + " Hatched grey = projection. " + FY_NOTE, xlabel="Year")
f3 = C.save(fig, "06_q6_growth_gap")
"""),
        md("## Results → `reports/results.json`"),
        code("""
res = {"projection_window": R("2026–2031", "years", "WEO Oct 2026")}
SH = {"NGDP_RPCH": "growth", "PCPIPCH": "inflation", "GGXCNL_NGDP": "fiscal_balance", "GGXWDG_NGDP": "gov_debt", "BCA_NGDPD": "current_account"}
for ind, k in SH.items():
    for e in ENT:
        res[f"{k}_avg2026_31_{e.lower()}"] = R(avg.loc[e, ind], KEY[ind][1], f"WEO {ind}, mean 2026–31")
    for yr in (2026, 2031):
        v = x[(x.entity_id == "PAK") & (x.indicator_id == ind) & (x.year == yr)].value
        res[f"{k}_pak_{yr}"] = R(v.iloc[0], KEY[ind][1], f"WEO {ind}")
res["growth_rank_pak_of6"] = R(int(rk["PAK"]), "rank", "mean 2026–31 growth, 1 = fastest")
res["growth_gap_pak_vs_composite_proj_pp"] = R(gap[isp].mean(), "pp", "mean of projected years")
res["growth_years_below_composite"] = R(n_below, "years", f"actual years 2005–{int(gap[~isp].index.max())}")
res["growth_actual_years_compared"] = R(n_act, "years", "actual years")
res["missing_projection_cells"] = R([f"{r.entity_id} {r.indicator_id} {r.year}" for r in missing.itertuples()], "cells", "WEO Oct 2026")
res["pak_latest_actual_growth_year"] = R(int(gp[~gp.is_projection].index.max()), "year", "WEO LATEST_ACTUAL")
res["figures"] = R([f1, f2, f3], "paths", "this notebook")
RS.save_section("q6", res); pd.Series({k: v["value"] for k, v in res.items() if "pak" in k or "composite" in k})
"""),
        md("## Answer (Q6), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["q6"].items()}
miss = q["missing_projection_cells"]
Markdown(f'''
**Answer.** The IMF (WEO Oct 2026) projects Pakistan's real growth at **{q["growth_avg2026_31_pak"]:.1f}% a year on average
in 2026–2031** ({q["growth_pak_2026"]:.1f}% in 2026, {q["growth_pak_2031"]:.1f}% in 2031), against
**{q["growth_avg2026_31_peer_composite"]:.1f}%** for the PPP-weighted South Asia peer composite,
{q["growth_avg2026_31_g505"]:.1f}% for Emerging & Developing Asia and {q["growth_avg2026_31_g400"]:.1f}% for Middle East &
Central Asia; Pakistan ranks #{q["growth_rank_pak_of6"]} of 6 on projected growth and the projected gap with the composite is
{q["growth_gap_pak_vs_composite_proj_pp"]:+.1f} pp a year (Pakistan grew slower than the composite in {q["growth_years_below_composite"]}
of {q["growth_actual_years_compared"]} actual years since 2005). Inflation is projected at {q["inflation_avg2026_31_pak"]:.1f}%
(composite {q["inflation_avg2026_31_peer_composite"]:.1f}%). Government debt is projected at {q["gov_debt_pak_2026"]:.0f}% of GDP in
2026 and {q["gov_debt_pak_2031"]:.0f}% in 2031 (composite average {q["gov_debt_avg2026_31_peer_composite"]:.0f}%); the fiscal balance
averages {q["fiscal_balance_avg2026_31_pak"]:.1f}% and the current account {q["current_account_avg2026_31_pak"]:.1f}% of GDP.

**Missing projections (shown, not filled):** {", ".join(miss) if miss else "none"}. US$ GDP (NGDPD) is used only as a
weight for the composite's ratios, which include Pakistan only as a comparator, so the gap does not affect the composite.

**Caveats.** Projections are the IMF's baseline, not forecasts of this project; WEO years follow national fiscal years
(footnote); groups are IMF aggregates; projections are revised every April and October.
''')
"""),
    ]
