"""01_q1_trajectory: how have Pakistan's remittances evolved since 2000, in US$ and as % of GDP?"""
from ..nb import code, md


def cells():
    return [
        md("""
# 01 · Q1: Long-term trajectory of Pakistan's remittances (2000–2026)
**Question (proposal Q1):** how have Pakistan's workers' remittances evolved since 2000, in US$ and as a share of GDP?

**Method.** Three views of the same flow, each from its own source: (1) SBP fiscal-year totals (Jul–Jun, the
official Pakistani series), (2) the SBP monthly series as a 12-month rolling sum (smooths seasonality, shows timing of
shocks), (3) World Bank personal remittances in US$ and % of GDP (calendar years, the cross-country comparable series).
Phase 3 showed WB = SBP calendar-year sums within 1%, so the two sources tell one story.
Shocks annotated: 2008 global financial crisis, 2020 COVID-19 (+ shift from informal hawala/hundi to formal channels),
Sep 2020 Roshan Digital Accounts, 2022–23 FX crisis / interbank–open-market exchange-rate gap.

**Course link:** time-series visualisation (Lecture 13: trend, events, moving averages); exploratory → explanatory
(Lecture 1): every chart has an insight title.
"""),
        code("""
fy = P("fact_remit_fy"); fy = fy[(fy.corridor == "Total")].merge(P("dim_fy")[["fy_end_year", "fy_label"]])
fyc = fy[fy.is_complete_fy & (fy.fy_end_year >= 2001)].set_index("fy_end_year")
pk = P("fact_pk_monthly").set_index("month")
macro = P("fact_macro_annual")
wb = macro[(macro.iso3 == "PAK")].pivot(index="year", columns="indicator_code", values="value")
first, last = fyc.index.min(), fyc.index.max()
v0, v1 = fyc.value_usd_mn[first], fyc.value_usd_mn[last]
cagr = ((v1 / v0) ** (1 / (last - first)) - 1) * 100
print(f"{fyc.fy_label[first]}: {v0:,.0f}  →  {fyc.fy_label[last]}: {v1:,.0f} US$ mn  (×{v1/v0:.1f}, CAGR {cagr:.1f}%)")
fyc[["fy_label", "value_usd_mn", "yoy_pct"]].round(1).tail(12)
"""),
        md("## Chart 1 · Fiscal-year totals: a near-continuous climb with three setbacks"),
        code("""
fig, ax = plt.subplots(figsize=(10, 4.8))
col = [style.PAKISTAN if g >= 0 or pd.isna(g) else style.STATUS["critical"] for g in fyc.yoy_pct]
ax.bar(fyc.index, fyc.value_usd_mn / 1000, color=col, width=0.72)
for y in [first, last] + list(fyc.yoy_pct.nsmallest(2).index):
    ax.text(y, fyc.value_usd_mn[y] / 1000 + 0.6, f"{fyc.value_usd_mn[y]/1000:.1f}", ha="center", fontsize=8)
ax.set_xticks(fyc.index[::2]); ax.set_xticklabels(fyc.fy_label[::2], rotation=45, ha="right", fontsize=8)
C.year_events(ax, [(2002, "Post-9/11 hawala crackdown"), (2009, "GFC (FY2008-09)"), (2020.4, "COVID-19"), (2021, "RDA (Sep 2020)"),
                   (2023, "FX crisis FY2022-23")], y=0.97)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=style.PAKISTAN, label="Increase vs previous FY"),
                   Patch(color=style.STATUS["critical"], label="Decline vs previous FY")], loc="center left",
          bbox_to_anchor=(0.01, 0.55), fontsize=8)
C.finish(fig, ax, f"Remittances rose ×{v1/v0:.0f} from {fyc.fy_label[first]} to {fyc.fy_label[last]} "
         f"(CAGR {cagr:.1f}%), falling in only {int((fyc.yoy_pct < 0).sum())} fiscal years",
         "Workers' remittances, US$ billion", C.src("sbp") + " Fiscal years Jul–Jun.", xlabel="Pakistan fiscal year")
fig1 = C.save(fig, "01_q1_fy_totals")
"""),
        md("## Chart 2 · Monthly 12-month rolling sum: when exactly did the shocks hit?"),
        code("""
r12 = pk.remit_roll12_usd_mn.loc["2000-01-01":].dropna() / 1000
fig, ax = plt.subplots(figsize=(10, 4.6))
ax.plot(r12.index, r12, color=style.PAKISTAN, lw=2.4)
C.events(ax, "2000-01-01", None)
peak = r12.idxmax()
C.end_label(ax, r12.index[-1], r12.iloc[-1], f"{r12.iloc[-1]:.1f} bn (12 months to {r12.index[-1]:%b %Y})", style.PAKISTAN)
trough = r12.loc["2022-07-01":"2024-06-01"].idxmin(); pre_peak = r12.loc["2021-01-01":trough].idxmax()
fx_drop = (r12[trough] / r12[pre_peak] - 1) * 100
covid_g = (r12["2021-06-01"] / r12["2020-03-01"] - 1) * 100
ax.annotate(f"{r12[pre_peak]:.1f} bn ({pre_peak:%b %Y})", (pre_peak, r12[pre_peak]), xytext=(-30, 9),
            textcoords="offset points", fontsize=8)
ax.annotate(f"{r12[trough]:.1f} bn ({trough:%b %Y})", (trough, r12[trough]), xytext=(12, -14),
            textcoords="offset points", fontsize=8)
C.year_axis(ax, 2); ax.set_xlim(r12.index[0], r12.index[-1] + pd.Timedelta(days=1100))
C.finish(fig, ax, f"Inflows jumped {covid_g:.0f}% between Mar 2020 and Jun 2021; the FX crisis then cut the "
         f"12-month total by {abs(fx_drop):.0f}% (peak to trough)",
         "12-month rolling sum, US$ billion", C.src("sbp"), subtitle="Sum of the last 12 months of SBP workers' remittances")
fig2 = C.save(fig, "01_q1_rolling12")
"""),
        md("## Chart 3 · As a share of GDP (World Bank, calendar years)"),
        code("""
g = wb["BX.TRF.PWKR.DT.GD.ZS"].loc[2000:]
fig, ax = plt.subplots(figsize=(10, 4.4))
ax.plot(g.index, g, color=style.PAKISTAN, lw=2.4, marker="o", ms=3.5)
pk_peak = g.idxmax(); pk_min = g.idxmin()
for y in sorted({pk_peak, pk_min, g.index[-1], 2000}):
    ax.annotate(f"{g[y]:.1f}%", (y, g[y]), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8)
C.year_events(ax, [(2001.7, "Post-9/11 hawala crackdown"), (2008.7, "GFC"), (2020.2, "COVID-19"), (2022.5, "FX crisis")])
ax.set_ylim(0, g.max() * 1.25); ax.set_xlim(1999.5, 2025.8)
C.finish(fig, ax, f"Remittances grew from {g[2000]:.1f}% of GDP in 2000 to {g.iloc[-1]:.1f}% in {g.index[-1]} "
         f"(peak {g.max():.1f}% in {pk_peak})", "Personal remittances received, % of GDP", C.src("wb"),
         xlabel="Calendar year")
fig3 = C.save(fig, "01_q1_pct_gdp")
"""),
        md("## Chart 4 · Year-on-year growth by fiscal year"),
        code("""
gy = fyc.yoy_pct.dropna()
fig, ax = plt.subplots(figsize=(10, 4.2))
ax.bar(gy.index, gy, color=[style.PAKISTAN if v >= 0 else style.STATUS["critical"] for v in gy], width=0.72)
ax.axhline(0, color=style.INK["primary"], lw=0.8)
C.year_events(ax, [(2021, "COVID-19 / RDA"), (2023, "FX crisis")], y=0.6)
ax.annotate("← post-9/11 crackdown on hawala/hundi\\n    pushed flows into formal channels", (gy.idxmax() + 0.5, gy.max() - 6),
            fontsize=8, color=style.INK["secondary"], va="top")
for y in list(gy.nlargest(2).index) + list(gy.nsmallest(2).index):
    ax.text(y, gy[y] + (2 if gy[y] >= 0 else -5), f"{gy[y]:+.1f}%", ha="center", fontsize=8)
ax.set_xticks(gy.index[::2]); ax.set_xticklabels(fyc.fy_label[gy.index][::2], rotation=45, ha="right", fontsize=8)
C.finish(fig, ax, f"Fastest growth: {fyc.fy_label[gy.idxmax()]} ({gy.max():+.1f}%); deepest fall: "
         f"{fyc.fy_label[gy.idxmin()]} ({gy.min():+.1f}%)", "Change vs previous fiscal year, %",
         C.src("sbp") + " Red = decline.", xlabel="Pakistan fiscal year")
fig4 = C.save(fig, "01_q1_fy_growth")
"""),
        md("## Current fiscal year to date"),
        code("""
cur = pk.remit_total_usd_mn.dropna(); lastm = cur.index[-1]
fytd_now = pk.remit_fytd_usd_mn[lastm]; fytd_prev = pk.remit_fytd_usd_mn[lastm - pd.DateOffset(years=1)]
fytd_g = (fytd_now / fytd_prev - 1) * 100
print(f"FYTD to {lastm:%b %Y}: {fytd_now:,.0f} vs {fytd_prev:,.0f} a year earlier ({fytd_g:+.1f}%)")
"""),
        md("## Results → `reports/results.json`"),
        code("""
covid_fy = 2021; fx_fy = 2023
res = {
  "first_fy_label": R(fyc.fy_label[first], "label", "SBP"), "first_fy_usd_mn": R(v0, "US$ mn", "SBP FY total"),
  "latest_fy_label": R(fyc.fy_label[last], "label", "SBP"), "latest_fy_usd_mn": R(v1, "US$ mn", "SBP FY total"),
  "growth_multiple": R(v1 / v0, "x", "SBP FY totals"), "cagr_pct": R(cagr, "% per year", "SBP FY totals"),
  "n_fy_declines": R(int((fyc.yoy_pct < 0).sum()), "fiscal years", "SBP FY totals"),
  "decline_fys": R(list(fyc.fy_label[fyc.yoy_pct < 0]), "labels", "SBP FY totals"),
  "max_growth_fy": R(fyc.fy_label[gy.idxmax()], "label", "SBP"), "max_growth_pct": R(gy.max(), "%", "SBP FY totals"),
  "min_growth_fy": R(fyc.fy_label[gy.idxmin()], "label", "SBP"), "min_growth_pct": R(gy.min(), "%", "SBP FY totals"),
  "covid_fy_growth_pct": R(fyc.yoy_pct[covid_fy], "%", "SBP FY2020-21 vs FY2019-20"),
  "fx_crisis_fy_growth_pct": R(fyc.yoy_pct[fx_fy], "%", "SBP FY2022-23 vs FY2021-22"),
  "roll12_latest_usd_mn": R(r12.iloc[-1] * 1000, "US$ mn", "SBP, 12 months to " + f"{r12.index[-1]:%b %Y}"),
  "roll12_fx_trough_month": R(trough, "date", "SBP"), "roll12_pre_fx_peak_month": R(pre_peak, "date", "SBP"),
  "roll12_fx_drop_pct": R(fx_drop, "%", "SBP 12-month rolling sum, peak (2021–22) to trough (2022–24)"),
  "roll12_covid_growth_pct": R(covid_g, "%", "SBP 12-month rolling sum, Mar 2020 → Jun 2021"), "roll12_fx_trough_usd_mn": R(r12[trough] * 1000, "US$ mn", "SBP"),
  "last_month": R(lastm, "date", "SBP"), "fytd_current_usd_mn": R(fytd_now, "US$ mn", "SBP FYTD"),
  "fytd_growth_pct": R(fytd_g, "%", "SBP FYTD vs same months previous FY"),
  "wb_remit_gdp_2000_pct": R(g[2000], "% of GDP", "WB BX.TRF.PWKR.DT.GD.ZS"),
  "wb_remit_gdp_latest_year": R(int(g.index[-1]), "year", "WB"),
  "wb_remit_gdp_latest_pct": R(g.iloc[-1], "% of GDP", "WB BX.TRF.PWKR.DT.GD.ZS"),
  "wb_remit_gdp_peak_year": R(int(pk_peak), "year", "WB"), "wb_remit_gdp_peak_pct": R(g.max(), "% of GDP", "WB"),
  "wb_remit_usd_latest_mn": R(wb["BX.TRF.PWKR.CD.DT"].iloc[-1] / 1e6, "US$ mn", "WB BX.TRF.PWKR.CD.DT"),
  "figures": R([fig1, fig2, fig3, fig4], "paths", "this notebook"),
}
RS.save_section("q1", res); pd.Series({k: v["value"] for k, v in res.items()})
"""),
        md("## Answer (Q1), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["q1"].items()}
Markdown(f'''
**Answer.** Pakistan's workers' remittances grew from **US$ {q['first_fy_usd_mn']/1000:.1f} bn in {q['first_fy_label']}**
to **US$ {q['latest_fy_usd_mn']/1000:.1f} bn in {q['latest_fy_label']}** (×{q['growth_multiple']:.0f}; {q['cagr_pct']:.1f}% a
year). They fell in only {q['n_fy_declines']} fiscal years ({", ".join(q['decline_fys'])}); the deepest fall was
{q['min_growth_fy']} ({q['min_growth_pct']:+.1f}%), during the FX crisis. COVID-19 did **not** cut remittances:
FY2020-21 grew {q['covid_fy_growth_pct']:+.1f}%, and the 12-month total rose {q['roll12_covid_growth_pct']:+.0f}%
from Mar 2020 to Jun 2021. As a share of GDP (World Bank) remittances went from {q['wb_remit_gdp_2000_pct']:.1f}% (2000)
to {q['wb_remit_gdp_latest_pct']:.1f}% ({q['wb_remit_gdp_latest_year']}), peaking at {q['wb_remit_gdp_peak_pct']:.1f}%
in {q['wb_remit_gdp_peak_year']}. The current FY to {pd.Timestamp(q['last_month']):%b %Y} is {q['fytd_growth_pct']:+.1f}% on the same months a year earlier.

**Interpretation (hypotheses, not proven here).** The 2020–21 surge coincides with travel bans that pushed
hawala/hundi flows into banks and with the Roshan Digital Accounts from Sep 2020; the 2022–23 fall coincides with
a wide gap between the interbank and open-market exchange rates, which makes informal channels more attractive
(tested in Q4).

**Caveats.** (1) SBP data cover *formal* workers' remittances only; part of the 2020 jump is a channel shift, not
new money. (2) % of GDP uses WB calendar-year GDP in current US$, so a falling rupee raises the ratio. (3) FY and
calendar-year totals differ by timing (Phase 3 reconciliation, gap < 1% on a like-for-like basis).
''')
"""),
    ]
