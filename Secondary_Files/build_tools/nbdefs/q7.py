"""07_q7_pca: 1,500 World Bank indicators → compact uncorrelated subset + Economic Health Index."""
from ..nb import code, md


def cells():
    return [
        md("""
# 07 · Q7: From ~1,500 indicators to a compact set and an Economic Health Index (PCA)
**Question (proposal Q7):** can the ~1,500 World Bank indicators for Pakistan be reduced to a compact,
uncorrelated subset, and summarised in one Economic Health Index?

**Method (`src/pca.py`).**
1. Coverage screen: ≥ 80% of years 2000–2024 non-missing (2025 is sparse: only 575 indicators have it).
2. Linear interpolation **within** each series only; indicators still missing first/last years are **dropped** (no
   extrapolation). Every imputed cell is logged in `Secondary_Files/audit_logs/pca_imputation_log.csv`.
3. Near-zero variance removed.
4. **Scale-free only:** amounts in US$ or rupees, counts, tonnes and price-index levels are removed. They grow with
   prices and population whatever the state of the economy.
5. **Macro balances only:** growth rates, inflation, unemployment, and ratios to GDP, GNI, export earnings, reserves,
   imports or external debt. Shares of a sub-total (export mix, jobs by sector), demography, health and energy
   describe the *structure* of the country, and real income per person describes its *prosperity*.
6. Near-duplicates pruned at |r| > 0.95 (anchors first, then the easier name); **sensitivity at 0.90**.
7. Standardise and run PCA (scikit-learn); scree and explained variance.
8. Compact subset: one representative per leading PC (to 90% of variance), mutually |r| ≤ 0.7.
9. **Economic Health Index (EHI)** = PC1, scaled 0–100. Six **anchors** set the sign: GDP growth (+), reserves in months of
   imports (+), CPI inflation (−), unemployment (−), external debt % GNI (−), debt service % exports (−).
10. Cross-check with **Ward hierarchical clustering** of the indicators (course notes on hierarchical clustering & PCA).

**Why steps 4 and 5?** Without them PC1 is a calendar: it goes up almost every year, and "more debt" and "higher prices" count as
healthier because they also grow. That version is kept below under an honest name, the **long-run development index**.

**Two decisions made after we saw the data.** (a) The current account was planned as an anchor. Its loading on PC1 is about zero, because
Pakistan's deficit shrinks in crisis years when imports collapse, so it has no clear healthy direction here. It stays in the
PCA and its loading is reported. (b) Step 5 was added because step 4 alone still gave a time trend (see the checks below).

**Course link:** data reduction: correlation redundancy, feature selection, PCA, hierarchical clustering, curse of
dimensionality (Lecture 5; Hierarchical Clustering & PCA notes; MMRIS case study).
"""),
        code("""
from src import pca as PCAQ
from src.common import flush_missing_log
wide = pd.read_parquet(CLEANED / "wb_pak_wide.parquet").set_index("year")
names = pd.read_parquet(CLEANED / "wb_indicator_meta.parquet").set_index("indicator_code").indicator_name
o = PCAQ.run(wide, names, prune_r=0.95)
o90 = PCAQ.run(wide, names, prune_r=0.90)
dev = PCAQ.run(wide, names, kind="development")
tables = PCAQ.export(o, dev); flush_missing_log()
stages = o["log"].stage_dropped.replace("", "kept").value_counts()
evr = o["evr"]; k = o["k"]
print(f"indicators: {wide.shape[1]} → kept {o['x'].shape[1]} (|r|≤0.95) / {o90['x'].shape[1]} (|r|≤0.90); PCs for 90%: {k}; development index: {dev['x'].shape[1]}")
print(f"imputed cells: {len(o['imputations'])} in {o['imputations'].indicator_code.nunique()} indicators")
stages
"""),
        md("## Chart 1 · The reduction funnel"),
        code("""
n0 = wide.shape[1]; n1 = n0 - stages.get("1_coverage", 0); n2 = n1 - stages.get("2_edge_gap_no_extrapolation", 0)
n3 = n2 - stages.get("3_near_zero_variance", 0); n4 = n3 - stages.get("4_not_scale_free", 0); n5 = n4 - stages.get("5_not_macro_balance", 0)
n6 = o["x"].shape[1]; n7 = len(o["subset"])
steps = [("All WB indicators for Pakistan", n0), ("≥80% coverage 2000–2024", n1), ("complete after interior interpolation", n2),
         ("non-zero variance", n3), ("scale-free (%, ratio, rate, per person)", n4), ("macro balances", n5),
         ("after |r| > 0.95 pruning", n6), ("compact uncorrelated subset", n7)]
fig, ax = plt.subplots(figsize=(9.5, 4.8))
for i, (lab_, n) in enumerate(steps):
    ax.barh(i, n, color=style.PAKISTAN if i == len(steps) - 1 else style.SEQ_BLUE[min(2 + i, len(style.SEQ_BLUE) - 1)], height=0.68)
    ax.text(n + 15, i, f"{n:,}", va="center", fontsize=9)
ax.set_yticks(range(len(steps))); ax.set_yticklabels([s[0] for s in steps]); ax.invert_yaxis()
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True); ax.set_xlim(0, n0 * 1.1)
C.finish(fig, ax, f"{n0:,} indicators reduced to {n6} macro balances and a compact set of {n7}", "",
         C.src("wb") + " Pakistan, all indicators file; 2000–2024.", xlabel="Number of indicators")
f1 = C.save(fig, "07_q7_funnel")
"""),
        md("## Chart 2 · Scree plot and cumulative explained variance"),
        code("""
m_ = 15
fig, ax = plt.subplots(figsize=(9.5, 4.4))
ax.bar(range(1, m_ + 1), evr[:m_] * 100, color=style.PAKISTAN, width=0.7, label="Individual PC")
ax.plot(range(1, m_ + 1), np.cumsum(evr[:m_]) * 100, color=style.INK["primary"], marker="o", ms=4, lw=1.5, label="Cumulative")
ax.axhline(90, color=style.INK["axis"], ls=":", lw=1); ax.text(m_, 91, "90%", ha="right", fontsize=8, color=style.INK["secondary"])
ax.plot(range(1, m_ + 1), np.cumsum(o90["evr"][:m_]) * 100, color=style.CONTEXT_GREY, ls="--", lw=1.2, label="Cumulative, |r|≤0.90 sensitivity")
for i in range(3): ax.text(i + 1, evr[i] * 100 + 1.5, f"{evr[i]*100:.1f}%", ha="center", fontsize=8)
ax.set_xticks(range(1, m_ + 1)); ax.set_ylim(0, 105); ax.legend(fontsize=8, loc="center right")
C.finish(fig, ax, f"PC1 explains {evr[0]*100:.0f}% of the variance of {o['x'].shape[1]} indicators; {k} PCs reach 90%",
         "Explained variance, %", C.src("wb") + " Standardised indicators, 2000–2024 (n = 25 years).", xlabel="Principal component")
f2 = C.save(fig, "07_q7_scree")
"""),
        md("## Chart 3 · What PC1 and PC2 measure (top loadings)"),
        code("""
fig, axs = plt.subplots(1, 2, figsize=(13, 6.4), gridspec_kw={"width_ratios": [1.15, 1]})
l1 = o["loadings"].PC1.sort_values(); l2 = o["loadings"].PC2
show = [pd.concat([l1.head(10), l1.tail(10)]), l2.reindex(l2.abs().sort_values(ascending=False).index[:12]).sort_values()]
for a, pc, top in zip(axs, ["PC1", "PC2"], show):
    a.barh([("● " if c in PCAQ.ANCHORS and pc == "PC1" else "") + PCAQ.short_name(names[c]) for c in top.index], top,
           color=[style.PAKISTAN if v >= 0 else style.DIVERGING["neg"] for v in top], height=0.7)
    a.axvline(0, color=style.INK["primary"], lw=0.8); a.tick_params(axis="y", labelsize=7.5)
    a.set_title(f"{pc} ({o['evr'][int(pc[2:]) - 1]*100:.0f}% of variance)" + (": ten lowest and ten highest; ● = anchor" if pc == "PC1" else ": twelve largest"), loc="left", fontsize=9.5)
    a.grid(axis="y", visible=False); a.grid(axis="x", visible=True); a.set_xlabel("Loading")
bad = [c for c in o["x"].columns if PCAQ.is_debt_or_inflation(c, names[c])]
n_bad_neg = int((l1[bad] < 0).sum())
fig.suptitle(f"All {len(bad)} debt and inflation measures pull the health index down; private investment, saving and reserves push it up"
             if n_bad_neg == len(bad) else f"{n_bad_neg} of {len(bad)} debt and inflation measures pull the health index down",
             x=0.01, ha="left", fontweight="bold", fontsize=11.5)
fig.tight_layout(rect=(0, 0, 1, 0.95))
style.source_note(fig, C.src("wb") + " Positive = higher when the index is higher. A loading shows what moves together, not a cause.")
f3 = C.save(fig, "07_q7_loadings")
"""),
        md("## Chart 4 · Economic Health Index, and the long-run development index for comparison"),
        code("""
ehi, dv = o["index"], dev["index"]
low3 = sorted(int(v) for v in ehi.nsmallest(3).index)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10.5, 6.8), sharex=True, gridspec_kw={"height_ratios": [1.5, 1]})
a1.plot(ehi.index, ehi, color=style.PAKISTAN, lw=2.6, marker="o", ms=4)
for yv in [int(ehi.idxmax())] + low3:
    a1.text(yv - (0.12 if yv == 2022 else 0), ehi[yv] + (4 if yv == ehi.idxmax() else -9), str(yv), ha="right" if yv == 2022 else "center", fontsize=8, color=style.INK["secondary"])
a1.set_ylabel("Health index, 0–100"); a1.set_ylim(-14, 118)
a2.plot(dv.index, dv, color=style.CONTEXT_GREY, lw=2.2, marker="o", ms=3)
a2.set_ylabel("Development index, 0–100"); a2.set_ylim(-5, 118)
for a in (a1, a2):
    C.year_events(a, [(2008.7, "GFC"), (2020, "COVID-19"), (2022.5, "FX crisis")], y=0.97, fontsize=7)
n_up = int((ehi.diff() > 0).sum()); n_up_dev = int((dv.diff() > 0).sum())
a1.set_title(f"Economic health peaked in {int(ehi.idxmax())} and was lowest in {int(ehi.idxmin())}; it rose in {n_up} of {len(ehi) - 1} years", loc="left")
a2.set_title(f"Long-run development, in contrast, rose in {n_up_dev} of {len(dv) - 1} years: PC1 of levels is mostly a trend", loc="left", fontsize=10)
a2.set_xlabel("Year")
style.source_note(fig, C.src("wb") + f" Health = PC1 of {o['x'].shape[1]} growth rates and ratios ({evr[0]*100:.0f}% of their variance); "
                  f"development = PC1 of {dev['x'].shape[1]} indicators, levels included ({dev['evr'][0]*100:.0f}%). 0 = lowest year, 100 = highest year of 2000–2024.")
f4 = C.save(fig, "07_q7_ehi")
"""),
        md("""## Checks: is the index robust, and what does it *not* say?
* **Choices:** pruning at 0.90; real per-capita levels added back; unemployment left out (the ILO series for Pakistan jumps in 2012); one year left out at a time.
* **Is it only a trend?** Every indicator and the index are de-trended with a straight line and compared again.
* **Without step 5:** PC1 of all scale-free indicators, to show why the macro-balance screen is needed.
* **Living standards:** poverty and income per person are *not* in the index. The correlation shows how it relates to them."""),
        code("""
real_pc = [c for c in o["log"].index[o["log"].stage_dropped == "5_not_macro_balance"]
           if ("per capita" in names[c].lower() or "per person employed" in names[c].lower()) and "constant" in names[c].lower() and "energy" not in names[c].lower()]
r_ = lambda s: float(np.corrcoef(ehi, s.reindex(ehi.index))[0, 1])
o_pc = PCAQ.run(wide, names, extra=real_pc); o_un = PCAQ.run(wide, names, without=[c for c in o["x"] if c.startswith("SL.UEM")] + ["SL.UEM.TOTL.MA.ZS", "SL.UEM.TOTL.FE.ZS", "SL.UEM.1524.ZS", "SL.UEM.1524.FE.ZS", "SL.UEM.1524.MA.ZS"])
sf_cols = o["log"].index[o["log"].stage_dropped.isin(["", "5_not_macro_balance", "6_pruned_r>0.95"])]
x_all, _, _ = PCAQ.screen(wide); x_sf = x_all[PCAQ.prune(x_all[sf_cols], names)]
sf_pc1 = PCAQ.run_pca(x_sf)[1].PC1
pov_code = "SI.POV.NAHC"; pov = wide.loc[2000:2024, pov_code].dropna()
chk = {"r with the 0.90 run": r_(o90["index"]), "r with real per-capita levels added": r_(o_pc["index"]), "r without unemployment": r_(o_un["index"]),
       "smallest r of loadings, one year left out": PCAQ.leave_one_year_out(o["x"], o["loadings"].PC1), "r after removing trends": PCAQ.detrended_r(o["x"], ehi),
       "r of the index with the year": float(np.corrcoef(ehi, ehi.index)[0, 1]), "|r| with the year, scale-free screen only": float(abs(np.corrcoef(sf_pc1, sf_pc1.index)[0, 1])),
       f"r with poverty ({len(pov)} survey years)": float(pov.corr(ehi.reindex(pov.index))), "r with real GDP per person": r_(wide["NY.GDP.PCAP.KD"]),
       "r with the development index": r_(dv)}
display(o["anchors"].assign(name=lambda d: d.indicator_code.map(names)))
ca, rem = o["loadings"].PC1["BN.CAB.XOKA.GD.ZS"], o["loadings"].PC1["BX.TRF.PWKR.DT.GD.ZS"]
print(f"loading of the current account: {ca:+.3f}; of remittances (% of GDP): {rem:+.3f}"); pd.Series(chk).round(3)
"""),
        md("## Chart 5 · Cross-check: hierarchical clustering of the kept indicators"),
        code("""
from scipy.cluster.hierarchy import dendrogram
fig, ax = plt.subplots(figsize=(11, 4.8))
dendrogram(o["Z"], truncate_mode="lastp", p=30, ax=ax, link_color_func=lambda _: style.PAKISTAN,
           leaf_font_size=8, show_contracted=True)
cut = sorted(o["Z"][:, 2])[-(o["clusters"].nunique() - 1)]
ax.axhline(cut, color=style.DIVERGING["neg"], ls="--", lw=1)
ax.text(ax.get_xlim()[1], cut, f" cut: {o['clusters'].nunique()} clusters", va="bottom", ha="right", fontsize=8)
ax.grid(False)
n_cl_subset = o["clusters"][o["subset"]].nunique()
C.finish(fig, ax, f"Ward clustering finds {o['clusters'].nunique()} indicator families; the compact subset covers {n_cl_subset} of them",
         "Ward linkage distance", C.src("wb") + f" Distance = √(2(1−r)); last 30 merges shown (leaf labels = cluster sizes). "
         f"Agreement with dominant-PC grouping: ARI = {o['ari']:.2f}.", xlabel="Indicator groups")
f5 = C.save(fig, "07_q7_dendrogram")
"""),
        md("## The compact, uncorrelated subset"),
        code("""
sub = pd.DataFrame({"indicator_code": o["subset"], "name": [names[c] for c in o["subset"]],
                    "pc": [o["loadings"].loc[c].abs().iloc[:k].idxmax() for c in o["subset"]],
                    "cluster": o["clusters"][o["subset"]].values})
max_r = o["x"][o["subset"]].corr().abs().where(~np.eye(len(o["subset"]), dtype=bool)).max().max()
print(f"max |r| within subset = {max_r:.2f}"); sub
"""),
        md("## Results → `results.json`"),
        code("""
an = o["anchors"].set_index("indicator_code"); dan = dev["anchors"].set_index("indicator_code").r_with_index
res = {"n_indicators_input": R(int(n0), "indicators", "WB Pakistan all-indicators file"),
       "n_after_coverage": R(int(n1), "indicators", "≥80% 2000–2024"), "n_after_edge": R(int(n2), "indicators", "interior interpolation only"),
       "n_after_nzv": R(int(n3), "indicators", "variance screen"), "n_after_scale_free": R(int(n4), "indicators", "no amounts, counts or price levels"),
       "n_after_macro": R(int(n5), "indicators", "growth rates, inflation, unemployment, ratios to macro totals"), "n_kept_r095": R(int(n6), "indicators", "|r| ≤ 0.95"),
       "n_kept_r090": R(int(o90["x"].shape[1]), "indicators", "|r| ≤ 0.90 sensitivity"),
       "n_imputed_cells": R(len(o["imputations"]), "cells", "Secondary_Files/audit_logs/pca_imputation_log.csv"),
       "pc1_var_pct": R(evr[0] * 100, "%", "PCA"), "pc2_var_pct": R(evr[1] * 100, "%", "PCA"), "pc3_var_pct": R(evr[2] * 100, "%", "PCA"),
       "pc1_var_pct_r090": R(o90["evr"][0] * 100, "%", "PCA sensitivity"),
       "n_pcs_90pct": R(int(k), "PCs", "cumulative ≥ 90%"), "n_pcs_90pct_r090": R(int(o90["k"]), "PCs", "sensitivity"),
       "compact_subset": R(o["subset"], "indicator codes", "one per leading PC, |r| ≤ 0.7"),
       "compact_subset_max_r": R(max_r, "|r|", "within subset"),
       "compact_subset_overlap_r090": R(len(set(o["subset"]) & set(o90["subset"])), "indicators", "shared with 0.90 run"),
       "ehi_first_year": R(int(ehi.index.min()), "year", "EHI"), "ehi_last_year": R(int(ehi.index.max()), "year", "EHI"),
       "ehi_years_up": R(n_up, "years", "EHI rose vs previous year"), "ehi_2000": R(ehi.iloc[0], "0–100", "EHI"), "ehi_latest": R(ehi.iloc[-1], "0–100", "EHI"),
       "ehi_peak_year": R(int(ehi.idxmax()), "year", "EHI = 100"), "ehi_low_year": R(int(ehi.idxmin()), "year", "EHI = 0"),
       "ehi_lowest_years": R(low3, "years", "three lowest EHI values"),
       "ehi_anchor_loadings": R({c: float(v) for c, v in an.loading.items()}, "loading on PC1", "expected signs in src/pca.py ANCHORS"),
       "ehi_r_growth": R(an.r_with_index["NY.GDP.MKTP.KD.ZG"], "r", "anchor, expected +"), "ehi_r_inflation": R(an.r_with_index["FP.CPI.TOTL.ZG"], "r", "anchor, expected −"),
       "ehi_r_unemployment": R(an.r_with_index["SL.UEM.TOTL.ZS"], "r", "anchor, expected −"), "ehi_r_reserves": R(an.r_with_index["FI.RES.TOTL.MO"], "r", "anchor, expected +"),
       "ehi_r_extdebt": R(an.r_with_index["DT.DOD.DECT.GN.ZS"], "r", "anchor, expected −"), "ehi_r_debt_service": R(an.r_with_index["DT.TDS.DECT.EX.ZS"], "r", "anchor, expected −"),
       "ehi_n_debt_inflation": R(len(bad), "indicators", "debt and inflation measures in the PCA"), "ehi_n_debt_inflation_neg": R(n_bad_neg, "indicators", "of these, negative loading"),
       "ehi_loading_current_account": R(ca, "loading on PC1", "not an anchor: no clear direction in Pakistan"),
       "ehi_loading_remit_gdp": R(rem, "loading on PC1", "co-movement, not a cause"),
       "ehi_corr_r095_r090": R(chk["r with the 0.90 run"], "r", "EHI robustness"), "ehi_corr_with_percapita": R(chk["r with real per-capita levels added"], "r", f"{len(real_pc)} real per-capita levels added"),
       "ehi_corr_no_unemployment": R(chk["r without unemployment"], "r", "EHI robustness"), "ehi_loo_min_r": R(chk["smallest r of loadings, one year left out"], "|r|", "leave one year out"),
       "ehi_detrended_r": R(chk["r after removing trends"], "|r|", "index vs PC1 of de-trended indicators"), "ehi_r_year": R(chk["r of the index with the year"], "r", "how much is trend"),
       "scale_free_only_r_year": R(chk["|r| with the year, scale-free screen only"], "|r|", f"PC1 of {x_sf.shape[1]} scale-free indicators without step 5"),
       "ehi_r_poverty": R(float(pov.corr(ehi.reindex(pov.index))), "r", pov_code + ", survey years only"), "ehi_n_poverty": R(len(pov), "years", pov_code),
       "ehi_r_gdppc": R(chk["r with real GDP per person"], "r", "NY.GDP.PCAP.KD, not in the index"),
       "dev_n_kept": R(int(dev["x"].shape[1]), "indicators", "|r| ≤ 0.95, levels included"), "dev_pc1_var_pct": R(dev["evr"][0] * 100, "%", "PCA of levels"),
       "dev_years_up": R(n_up_dev, "years", "development index rose vs previous year"), "dev_2000": R(dv.iloc[0], "0–100", "development index"), "dev_latest": R(dv.iloc[-1], "0–100", "development index"),
       "dev_r_year": R(float(np.corrcoef(dv, dv.index)[0, 1]), "r", "development index vs year"),
       "dev_r_gdppc": R(dan["NY.GDP.PCAP.KD"], "r", "orientation anchor"), "dev_r_life_exp": R(dan["SP.DYN.LE00.IN"], "r", "orientation anchor"),
       "dev_r_u5_mortality": R(dan["SH.DYN.MORT"], "r", "orientation anchor"),
       "n_clusters": R(int(o["clusters"].nunique()), "clusters", "Ward"), "cluster_pc_ari": R(o["ari"], "ARI", "clusters vs dominant PC"),
       "subset_clusters_covered": R(int(n_cl_subset), "clusters", "compact subset"),
       "figures": R([f1, f2, f3, f4, f5], "paths", "this notebook")}
RS.save_section("q7", res); pd.Series({k_: v["value"] for k_, v in res.items()})
"""),
        md("## Answer (Q7), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k_: v["value"] for k_, v in RS.load()["q7"].items()}
Markdown(f'''
**Answer.** Yes. Of {q["n_indicators_input"]:,} indicators, {q["n_after_coverage"]} have ≥80% coverage for 2000–2024 and
{q["n_after_nzv"]} are complete and vary ({q["n_imputed_cells"]} cells interpolated and logged). {q["n_after_scale_free"]} of them are free of
scale, {q["n_after_macro"]} are macro balances, and pruning near-duplicates (|r| > 0.95) leaves **{q["n_kept_r095"]}** ({q["n_kept_r090"]} at 0.90).
PC1 explains **{q["pc1_var_pct"]:.0f}%** of their variance and {q["n_pcs_90pct"]} components reach 90%. One representative per leading
component gives a **compact subset of {len(q["compact_subset"])} indicators** with max |r| = {q["compact_subset_max_r"]:.2f}.

The **Economic Health Index** is highest in {q["ehi_peak_year"]} and lowest in {q["ehi_low_year"]}; its three lowest years are
{", ".join(map(str, q["ehi_lowest_years"]))}. It rose in {q["ehi_years_up"]} of {q["ehi_last_year"] - q["ehi_first_year"]} years. All six anchors load as
expected: GDP growth (r = {q["ehi_r_growth"]:+.2f}) and reserves ({q["ehi_r_reserves"]:+.2f}) up; inflation ({q["ehi_r_inflation"]:+.2f}), unemployment
({q["ehi_r_unemployment"]:+.2f}), external debt ({q["ehi_r_extdebt"]:+.2f}) and debt service ({q["ehi_r_debt_service"]:+.2f}) down.
{q["ehi_n_debt_inflation_neg"]} of {q["ehi_n_debt_inflation"]} debt and inflation measures have a negative loading.

**Robustness.** r = {q["ehi_corr_r095_r090"]:.3f} with the 0.90 run, {q["ehi_corr_with_percapita"]:.3f} with real per-capita levels added,
{q["ehi_corr_no_unemployment"]:.3f} without unemployment. After removing straight-line trends the correlation is {q["ehi_detrended_r"]:.2f}: the index
also falls over time (r with the year {q["ehi_r_year"]:+.2f}), so part of it, but not all, is trend.

**The long-run development index** (PC1 of {q["dev_n_kept"]} indicators with levels) rose in {q["dev_years_up"]} years and moves with GDP per person
(r = {q["dev_r_gdppc"]:+.2f}). Pakistan became richer per person while its macro balances became weaker.

**What the index does not say.** It measures macro stability, not living standards: across {q["ehi_n_poverty"]} survey years it even moves
*with* poverty (r = {q["ehi_r_poverty"]:+.2f}), because poverty fell over the same period. The current account has no clear loading
({q["ehi_loading_current_account"]:+.3f}): the deficit shrinks when imports collapse. Remittances (% of GDP) load negatively
({q["ehi_loading_remit_gdp"]:+.2f}) because their share grew while the balances weakened; this is co-movement, not a cause.

**Cross-check.** Ward clustering finds {q["n_clusters"]} indicator families; the compact subset covers
{q["subset_clusters_covered"]} of them. Agreement between clusters and dominant PCs is low (ARI = {q["cluster_pc_ari"]:.2f}),
so the subset is *one* reasonable summary, not the only one.

**Caveats.** n = 25 years and {q["n_kept_r095"]} indicators (curse of dimensionality): loadings beyond PC2–PC3 are unstable. The
screens are documented rules, but they are choices. The index is relative (0 = worst year in the sample, 100 = best). The ILO unemployment series jumps in 2012.
''')
"""),
    ]
