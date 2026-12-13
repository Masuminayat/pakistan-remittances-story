"""04_q4_sensitivity: do remittances respond to PKR depreciation and inflation?"""
from ..nb import code, md


def cells():
    return [
        md("""
# 04 · Q4: Macro sensitivity of remittances (PKR/US$ and CPI)
**Question (proposal Q4):** how do Pakistan's remittances co-move with PKR/US$ depreciation and CPI inflation,
monthly and annually?

**Method.**
* Growth rates only: 12-month log-differences 100·ln(xₜ/xₜ₋₁₂) of US$ remittances, PKR/US$ (↑ = weaker rupee)
  and the chain-linked CPI index; never raw levels (two trending series always correlate spuriously).
* **Lagged cross-correlations** k = 0…6 months (x leads remittances). Overlapping YoY changes are autocorrelated,
  so significance comes from OLS slopes with **Newey–West (HAC, 12 lags)** standard errors, not from naive p-values.
* Robustness: month-on-month log changes with calendar-month dummies; sample excluding 2022–23; pre-2020 sample.
* **Rolling 36-month correlation** to see whether the relationship is stable.
* **Annual view incl. peers** (World Bank): remittance growth vs depreciation and inflation, 2001–2025, per country.
* **2022–23 exchange-rate-gap hypothesis.** The IMF (staff report on Pakistan, July 2023) describes a tightly controlled
  exchange rate since September 2022 that discouraged remittances, and a growing FX black market from October 2022 to
  the end of January 2023. The open-market rate is not in our sources, so we test what our data can
  show: was remittance growth unusually low in the gap window **given** depreciation and inflation? Main window
  Jul 2022–Sep 2023 (Jul 2022 = start of the FX crisis; Sep 2023 = start of the crackdown on the open market,
  an assumption), with two alternative windows.

**Correlation is not causation.** Common shocks (oil prices, Gulf labour demand, crises) move all three series.

**Course link:** scatter/correlation views and small multiples (Lecture 12), avoiding dual axes (Lecture 7).
"""),
        code("""
from src import sensitivity as Q
pk = P("fact_pk_monthly").set_index("month")
S0 = "2009-08-01"            # first month with a 12-month CPI log change (chained index starts Aug 2008)
y, fx, cpi = pk.remit_dlog12.loc[S0:], pk.fx_dlog12.loc[S0:], pk.cpi_dlog12.loc[S0:]
end = y.dropna().index.max(); y, fx, cpi = y.loc[:end], fx.loc[:end], cpi.loc[:end]
cc_fx, cc_cpi = Q.ccf_table(y, fx), Q.ccf_table(y, cpi)
keep = ~((y.index >= "2022-01-01") & (y.index <= "2023-12-01"))
cc_fx_ex = Q.ccf_table(y.where(keep), fx.where(keep)); cc_fx_pre = Q.ccf_table(y.loc[:"2019-12-01"], fx.loc[:"2019-12-01"])
r1 = 100 * np.log(pk.remit_total_usd_mn).diff().loc[S0:end]; f1 = 100 * np.log(pk.pkr_per_usd).diff().loc[S0:end]
mdum = pd.get_dummies(r1.index.month, prefix="m", drop_first=True, dtype=float).set_index(r1.index)
cc_mom = Q.ccf_table(r1, f1, controls=mdum)
pd.concat({"FX YoY": cc_fx, "CPI YoY": cc_cpi, "FX excl. 2022-23": cc_fx_ex, "FX pre-2020": cc_fx_pre,
           "FX MoM + month dummies": cc_mom}, axis=1).round(3)
"""),
        md("## Chart 1 · Remittance growth vs PKR depreciation and CPI inflation (same unit, two panels)"),
        code("""
GAP = ("2022-07-01", "2023-09-01")
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10.5, 6.6), sharex=True)
for a, x, lab_, col in [(a1, fx, "PKR depreciation vs US$", style.COUNTRY_COLORS["IND"]),
                        (a2, cpi, "CPI inflation", style.COUNTRY_COLORS["BGD"])]:
    a.axvspan(pd.Timestamp(GAP[0]), pd.Timestamp(GAP[1]), color=style.INK["grid"], lw=0)
    a.plot(y.index, y, color=style.PAKISTAN, lw=2.2, label="Remittances (US$)")
    a.plot(x.index, x, color=col, lw=1.6, label=lab_)
    a.axhline(0, color=style.INK["primary"], lw=0.7); a.set_ylabel("12-month change,\\nlog points ≈ %", fontsize=8)
    a.legend(loc="upper left", fontsize=8, ncol=2)
a1.text(pd.Timestamp(GAP[0]), 0.97, " FX-gap window", transform=a1.get_xaxis_transform(), va="top", fontsize=8,
        color=style.INK["secondary"])
C.year_axis(a2, 2)
a1.set_title(f"When the rupee weakened fastest, US$ remittances grew slowest (r = {cc_fx.r[0]:.2f} with depreciation, "
             f"{cc_cpi.r[0]:.2f} with inflation)", loc="left")
style.source_note(fig, C.src("sbp", "sbp_fx", "sbp_cpi"))
f1 = C.save(fig, "04_q4_growth_lines")
"""),
        md("## Chart 2 · Cross-correlations at lags 0–6 months"),
        code("""
fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
for a, cc, name in [(axs[0], cc_fx, "PKR depreciation leads by k months"), (axs[1], cc_cpi, "CPI inflation leads by k months")]:
    cols = [style.PAKISTAN if p < 0.05 else style.CONTEXT_GREY for p in cc.p_hac]
    a.bar(cc.index, cc.r, color=cols, width=0.65)
    for k, (r, p) in enumerate(zip(cc.r, cc.p_hac)):
        a.text(k, r - 0.03, f"p={p:.2f}" if p >= 0.01 else "p<0.01", ha="center", va="top", fontsize=7.5)
    a.axhline(0, color=style.INK["primary"], lw=0.8); a.set_xlabel(name); a.set_xticks(cc.index)
axs[0].set_ylabel("Correlation with remittance growth (r)"); axs[0].set_ylim(min(cc_fx.r.min(), cc_cpi.r.min()) - 0.12, 0.1)
best = cc_fx.r.abs().idxmax()
fig.suptitle(f"Depreciation: strongest at lag {best} (r = {cc_fx.r[best]:.2f}), significant to lag "
             f"{int(cc_fx[cc_fx.p_hac < 0.05].index.max())}.\\nCPI inflation: " + ("not significant at any lag once autocorrelation is "
             "allowed for" if (cc_cpi.p_hac >= 0.05).all() else f"significant at lags {list(cc_cpi[cc_cpi.p_hac < 0.05].index)}"), x=0.01, ha="left", fontweight="bold", fontsize=11.5)
style.source_note(fig, C.src("sbp", "sbp_fx", "sbp_cpi") + f" {y.index.min():%b %Y}–{end:%b %Y}. Blue = HAC p < 0.05.")
f2 = C.save(fig, "04_q4_ccf")
"""),
        md("## Chart 3 · Is the relationship stable? 36-month rolling correlation"),
        code("""
rc = Q.rolling_corr(y, fx, 36)
fig, ax = plt.subplots(figsize=(10.5, 4.2))
ax.axvspan(pd.Timestamp(GAP[0]), pd.Timestamp(GAP[1]), color=style.INK["grid"], lw=0)
ax.plot(rc.index, rc, color=style.PAKISTAN, lw=2.2); ax.axhline(0, color=style.INK["primary"], lw=0.8)
ax.set_ylim(-1, 1); C.year_axis(ax, 2)
share_neg = (rc.dropna() < 0).mean() * 100
C.finish(fig, ax, f"The link is unstable: negative in {share_neg:.0f}% of 36-month windows, strongest around the FX crises "
         f"(min {rc.min():.2f})", "Rolling 36-month correlation (r)", C.src("sbp", "sbp_fx") + " Grey band = FX-gap window.")
f3 = C.save(fig, "04_q4_rolling_corr")
"""),
        md("## Chart 4 · Annual view with the peers (World Bank, 2001–2025)"),
        code("""
m = P("fact_macro_annual"); PEERS6 = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY"]
w = m[m.iso3.isin(PEERS6)].pivot_table(index=["iso3", "year"], columns="indicator_code", values="value").reset_index()
w = w.sort_values(["iso3", "year"])
w["remit_g"] = w.groupby("iso3")["BX.TRF.PWKR.CD.DT"].transform(lambda s: 100 * np.log(s).diff())
w["depr"] = w.groupby("iso3")["PA.NUS.FCRF"].transform(lambda s: 100 * np.log(s).diff())
w["infl"] = w["FP.CPI.TOTL.ZG"]
ac_d, ac_i = Q.annual_peer_corr(w, "remit_g", "depr"), Q.annual_peer_corr(w, "remit_g", "infl")
names = P("dim_country").set_index("iso3").country
fig, axs = plt.subplots(2, 3, figsize=(11, 6.6), sharex=True, sharey=True)
for a, iso in zip(axs.flat, PEERS6):
    g = w[w.iso3 == iso].dropna(subset=["remit_g", "depr"])
    a.scatter(g.depr, g.remit_g, s=22, color=style.COUNTRY_COLORS[iso], edgecolor="white", lw=0.6)
    b = np.polyfit(g.depr, g.remit_g, 1); xs = np.linspace(g.depr.min(), g.depr.max(), 10)
    a.plot(xs, np.polyval(b, xs), color=style.INK["secondary"], lw=1)
    a.axhline(0, color=style.INK["axis"], lw=0.6); a.axvline(0, color=style.INK["axis"], lw=0.6)
    a.set_title(f"{names[iso]}: r = {ac_d.r[iso]:.2f} (p = {ac_d.p[iso]:.2f})", fontsize=9.5, loc="left",
                fontweight="bold" if iso == "PAK" else "normal")
for a in axs[1]: a.set_xlabel("Depreciation vs US$, log points")
for a in axs[:, 0]: a.set_ylabel("Remittance growth, log points")
sig = ac_d.drop("POOLED").query("p < 0.05 and r < 0")
fig.suptitle(f"Significant negative link between depreciation and remittance growth only in "
             f"{' and '.join(names[i] for i in sig.index) or 'no country'} (pooled r = {ac_d.r['POOLED']:.2f})", x=0.01, ha="left", fontweight="bold", fontsize=11.5)
style.source_note(fig, C.src("wb") + " BX.TRF.PWKR.CD.DT and PA.NUS.FCRF; annual log changes 2001–2025.")
f4 = C.save(fig, "04_q4_peers_annual")
"""),
        md("## The 2022–23 exchange-rate-gap hypothesis"),
        code("""
WINDOWS = {"main Jul 2022–Sep 2023": GAP, "wide Jan 2022–Dec 2023": ("2022-01-01", "2023-12-01"),
           "short Jul 2022–Aug 2023": ("2022-07-01", "2023-08-01")}
gt = {}
for k, (a, b) in WINDOWS.items():
    mg, dg = Q.gap_test(y, fx, cpi, a, b)
    gt[k] = {"gap_coef": mg.params["gap"], "gap_p": mg.pvalues["gap"], "gap_x_fx": mg.params["gap_x_fx"],
             "gap_x_fx_p": mg.pvalues["gap_x_fx"], "fx_coef": mg.params["fx"], "fx_p": mg.pvalues["fx"], "n": int(mg.nobs),
             **Q.gap_average(mg, dg)}      # the average effect is the shortfall; gap_coef is only the effect at zero depreciation
gt = pd.DataFrame(gt).T; gt.round(4)
"""),
        md("## Results → `reports/results.json`"),
        code("""
res = {"sample_start": R(y.dropna().index.min(), "date", "fact_pk_monthly"), "sample_end": R(end, "date", "fact_pk_monthly")}
for k in range(7):
    res[f"fx_r_lag{k}"] = R(cc_fx.r[k], "r", "remit_dlog12 vs fx_dlog12"); res[f"fx_p_hac_lag{k}"] = R(cc_fx.p_hac[k], "p", "HAC 12")
    res[f"cpi_r_lag{k}"] = R(cc_cpi.r[k], "r", "remit_dlog12 vs cpi_dlog12"); res[f"cpi_p_hac_lag{k}"] = R(cc_cpi.p_hac[k], "p", "HAC 12")
res.update({
  "fx_best_lag": R(int(best), "months", "max |r|"), "fx_slope_lag0": R(cc_fx.slope[0], "log pts per log pt", "OLS HAC"),
  "fx_r_lag0_excl_2022_23": R(cc_fx_ex.r[0], "r", "excl. Jan 2022–Dec 2023"), "fx_p_lag0_excl_2022_23": R(cc_fx_ex.p_hac[0], "p", "HAC"),
  "fx_r_lag0_pre2020": R(cc_fx_pre.r[0], "r", "to Dec 2019"), "fx_p_lag0_pre2020": R(cc_fx_pre.p_hac[0], "p", "HAC"),
  "mom_min_p_hac": R(cc_mom.p_hac.min(), "p", "MoM with month dummies, lags 0–6"),
  "mom_lag_min_p": R(int(cc_mom.p_hac.idxmin()), "months", "MoM"),
  "rolling_r_min": R(rc.min(), "r", "36-month"), "rolling_r_max": R(rc.max(), "r", "36-month"),
  "rolling_share_negative_pct": R(share_neg, "%", "36-month windows"),
  "annual_pak_r_depr": R(ac_d.r["PAK"], "r", "WB 2001–2025"), "annual_pak_p_depr": R(ac_d.p["PAK"], "p", "Pearson n=25"),
  "annual_pooled_r_depr": R(ac_d.r["POOLED"], "r", "6 countries"), "annual_pooled_p_depr": R(ac_d.p["POOLED"], "p", "Pearson"),
  "annual_pak_r_infl": R(ac_i.r["PAK"], "r", "WB 2001–2025"), "annual_pak_p_infl": R(ac_i.p["PAK"], "p", "Pearson"),
  "annual_sig_countries_depr": R(list(ac_d.drop("POOLED").query("p < 0.05").index), "iso3", "p < 0.05"),
  "gap_main_avg": R(gt.loc["main Jul 2022–Sep 2023", "avg"], "log points", "average effect in the window (OLS with interaction, HAC)"),
  "gap_main_avg_p": R(gt.loc["main Jul 2022–Sep 2023", "avg_p"], "p", "HAC"),
  "gap_main_avg_low": R(gt.loc["main Jul 2022–Sep 2023", "avg_low"], "log points", "95% CI"), "gap_main_avg_high": R(gt.loc["main Jul 2022–Sep 2023", "avg_high"], "log points", "95% CI"),
  "gap_wide_avg": R(gt.loc["wide Jan 2022–Dec 2023", "avg"], "log points", "average effect in the window (OLS with interaction, HAC)"),
  "gap_wide_avg_p": R(gt.loc["wide Jan 2022–Dec 2023", "avg_p"], "p", "HAC"),
  "gap_wide_avg_low": R(gt.loc["wide Jan 2022–Dec 2023", "avg_low"], "log points", "95% CI"), "gap_wide_avg_high": R(gt.loc["wide Jan 2022–Dec 2023", "avg_high"], "log points", "95% CI"),
  "gap_short_avg": R(gt.loc["short Jul 2022–Aug 2023", "avg"], "log points", "average effect in the window (OLS with interaction, HAC)"),
  "gap_short_avg_p": R(gt.loc["short Jul 2022–Aug 2023", "avg_p"], "p", "HAC"),
  "gap_short_avg_low": R(gt.loc["short Jul 2022–Aug 2023", "avg_low"], "log points", "95% CI"), "gap_short_avg_high": R(gt.loc["short Jul 2022–Aug 2023", "avg_high"], "log points", "95% CI"),
  "gap_main_coef": R(gt.loc["main Jul 2022–Sep 2023", "gap_coef"], "log points", "effect at zero depreciation, not the average; OLS HAC"),
  "gap_main_p": R(gt.loc["main Jul 2022–Sep 2023", "gap_p"], "p", "HAC"),
  "gap_wide_coef": R(gt.loc["wide Jan 2022–Dec 2023", "gap_coef"], "log points", "effect at zero depreciation"),
  "gap_wide_p": R(gt.loc["wide Jan 2022–Dec 2023", "gap_p"], "p", "HAC"),
  "gap_short_coef": R(gt.loc["short Jul 2022–Aug 2023", "gap_coef"], "log points", "effect at zero depreciation"),
  "gap_short_p": R(gt.loc["short Jul 2022–Aug 2023", "gap_p"], "p", "HAC"),
  "figures": R([f1, f2, f3, f4], "paths", "this notebook"),
})
for iso in PEERS6:
    res[f"annual_{iso.lower()}_r_depr"] = R(ac_d.r[iso], "r", "WB 2001–2025"); res[f"annual_{iso.lower()}_p_depr"] = R(ac_d.p[iso], "p", "Pearson")
RS.save_section("q4", res)
pd.concat({"FX": cc_fx, "CPI": cc_cpi}, axis=1).round(4).to_csv(DOCS / "q4_ccf.csv", lineterminator="\\n")
# tables used by Power BI page 6 (same numbers as the charts above)
from src.common import write_table
lc = pd.concat([t.rename_axis("lag_months").reset_index().assign(driver=d, spec=s) for d, s, t in [
    ("PKR depreciation", "Full sample, YoY", cc_fx), ("CPI inflation", "Full sample, YoY", cc_cpi),
    ("PKR depreciation", "Excluding 2022-23, YoY", cc_fx_ex), ("PKR depreciation", "Pre-2020, YoY", cc_fx_pre),
    ("PKR depreciation", "Month-on-month, month dummies", cc_mom)]], ignore_index=True)
lc["significant_5pct"] = lc.p_hac < 0.05; lc["is_main_spec"] = lc.spec == "Full sample, YoY"
write_table(lc[["driver", "spec", "is_main_spec", "lag_months", "r", "slope", "p_hac", "n", "significant_5pct"]],
            "analysis_lag_correlation", PROCESSED)
rcm = rc.dropna().rename("rolling_r_36m").rename_axis("month").reset_index()
rcm.insert(0, "date_key", rcm.month.dt.year * 100 + rcm.month.dt.month)
write_table(rcm, "fact_rolling_correlation", PROCESSED)
pd.Series({k: v["value"] for k, v in res.items()}).head(40)
"""),
        md("## Answer (Q4), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["q4"].items()}
Markdown(f'''
**Answer.** Monthly ({pd.Timestamp(q['sample_start']):%b %Y}–{pd.Timestamp(q['sample_end']):%b %Y}), US$ remittance growth is
**negatively** correlated with PKR depreciation: r = {q['fx_r_lag0']:.2f} at lag 0 (HAC p = {q['fx_p_hac_lag0']:.4f}), fading
with longer lags. A faster-weakening rupee did **not** bring more dollars through formal channels; depreciation episodes
were crisis episodes. The link is driven by the crisis years: excluding 2022–23 it is r = {q['fx_r_lag0_excl_2022_23']:.2f}
(p = {q['fx_p_lag0_excl_2022_23']:.3f}), and before 2020 r = {q['fx_r_lag0_pre2020']:.2f} (p = {q['fx_p_lag0_pre2020']:.2f}, not
significant). The 36-month rolling correlation ranges from {q['rolling_r_min']:.2f} to {q['rolling_r_max']:.2f}, so the
relationship is **not stable**. CPI inflation correlates r = {q['cpi_r_lag0']:.2f} at lag 0 but is **not significant** once
autocorrelation is allowed for (HAC p = {q['cpi_p_hac_lag0']:.2f}). Annually (World Bank), Pakistan's r with depreciation
is {q['annual_pak_r_depr']:.2f} (p = {q['annual_pak_p_depr']:.2f}); significant countries: {", ".join(q['annual_sig_countries_depr'])};
pooled across six countries r = {q['annual_pooled_r_depr']:.2f}.

**FX-gap hypothesis.** Given depreciation and inflation, remittance growth in Jul 2022–Sep 2023 was on average
{-q['gap_main_avg']:.0f} log points lower than otherwise expected (95% CI {q['gap_main_avg_low']:.0f} to {q['gap_main_avg_high']:.0f},
HAC p = {q['gap_main_avg_p']:.4f}). Other windows give {-q['gap_short_avg']:.0f} (Jul 2022–Aug 2023, p = {q['gap_short_avg_p']:.4f}) and
{-q['gap_wide_avg']:.0f} (Jan 2022–Dec 2023, p = {q['gap_wide_avg_p']:.4f}). The model lets the effect of depreciation differ inside the window,
so the shortfall is the average effect over the window; the window coefficient alone ({q['gap_main_coef']:.0f}) is the effect at zero
depreciation, which did not occur. This is consistent with flows
moving to informal channels while the exchange rate was controlled, but our sources do not contain the
open-market rate, so the gap itself is not measured: we claim only an unusual shortfall in that window.

**Caveats.** Correlation ≠ causation; common shocks (oil prices, Gulf demand for labour, IMF programmes) drive all
series; YoY changes overlap (handled with HAC); month-on-month changes show only weak lagged effects
(smallest p = {q['mom_min_p_hac']:.3f} at lag {q['mom_lag_min_p']}).
''')
"""),
    ]
