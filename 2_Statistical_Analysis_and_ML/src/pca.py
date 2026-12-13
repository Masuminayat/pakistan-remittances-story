"""Q7: reduce ~1,500 World Bank indicators for Pakistan to a compact, uncorrelated subset and an
Economic Health Index (EHI), plus a long-run development index for comparison.

Two indices, because they answer different questions:
 * **Economic Health Index (main):** PC1 of macro balances: growth rates, inflation and ratios to GDP, GNI, export
   earnings, reserves, imports, external debt or the labour force. It says how stable the economy was in a year.
 * **Long-run development index (secondary):** PC1 of all screened indicators, levels included. It is almost a
   straight time trend (bigger economy, longer lives, but also larger debts and higher prices), so it must not be
   called "health". It was the main index until 13 Dec 2026.

Pipeline (every step logged, see 1_Data_Wrangling_and_Pipeline/logs/pca_*.csv):
 1. coverage screen: ≥ `min_coverage` non-missing years in `years` (default 80%, 2000–2024; 2025 is sparse);
 2. interpolation **within** each series only (linear, interior gaps); series still missing at the edges are dropped
    (no extrapolation), every imputed cell is logged;
 3. near-zero variance removed (fewer than 3 distinct values or coefficient of variation < 1e-3);
 4. scale-free screen (`is_scale_free`): amounts in US$ or rupees, counts, tonnes and price-index levels removed, because
    they grow with prices and population whatever the state of the economy;
 5. macro-balance screen (`is_macro_balance`): shares of a sub-total (export mix, jobs by sector), demography, health,
    energy and real per-capita levels removed. They describe the structure or the prosperity of the country, and
    with them PC1 is again the calendar (|r| with the year 0.98). Real income enters through its growth rate;
 6. near-duplicate pruning: greedy, anchors first, then in order of an interpretability score; an indicator is kept
    only if |r| ≤ `prune_r` with every indicator already kept (sensitivity at 0.90);
 7. standardise (z-scores) and run PCA;
 8. compact subset: for each PC needed to reach `var_target`, the highest-|loading| indicator that is not
    correlated above `subset_r` with those already chosen;
 9. EHI = PC1 score, sign set by the anchors in `ANCHORS`, min–max scaled to 0–100 over the sample years;
10. cross-check: Ward hierarchical clustering of the kept indicators on correlation distance √(2(1−r)).

The current account (% of GDP) is not an anchor. A surplus is usually read as healthy, but in Pakistan the deficit
shrinks in crisis years because imports collapse, and its loading on PC1 is about zero. It stays in the PCA and the
notebook reports its loading. Poverty cannot be an anchor: only 10 survey years exist, so it fails the coverage screen.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import StandardScaler

# Economic Health Index: direction that everybody would call healthy (+1 = higher is healthier)
ANCHORS = {"NY.GDP.MKTP.KD.ZG": 1, "FP.CPI.TOTL.ZG": -1, "SL.UEM.TOTL.ZS": -1, "FI.RES.TOTL.MO": 1,
           "DT.DOD.DECT.GN.ZS": -1, "DT.TDS.DECT.EX.ZS": -1}
# Long-run development index: income and life expectancy up, child mortality down
DEV_ANCHORS = {"NY.GDP.PCAP.KD": 1, "SP.DYN.LE00.IN": 1, "SH.DYN.MORT": -1}
MACRO_PREFIXES = {"NY", "NE", "NV", "BN", "BX", "BM", "BG", "TG", "FP", "FM", "FS", "FD", "FI", "DT", "SL", "CM"}


def is_scale_free(name: str) -> bool:
    """Step 4: True for percentages, ratios, rates, growth rates, scores, years of life and real per-capita measures."""
    n = name.lower()
    if "%" in n:
        return True
    if re.search(r"current (us\$|lcu|international)|, us\$|index|conversion|exchange rate|deflator|mt co2e", n):
        return False
    return bool(re.search(r"\bper (capita|worker|person|1,000|100|hectare|unit|sq)|/capita|\bratio\b|\brate\b|months of|"
                          r"governance (estimate|score)|\(years\)", n))


def is_macro_balance(code: str, name: str) -> bool:
    """Step 5: True for growth rates, inflation, unemployment and ratios whose base is a macro total (GDP, GNI, export
    earnings, total reserves, imports, total external debt). `code` gives the World Bank topic."""
    n, topic = name.lower(), code.split(".")[0]
    if topic not in MACRO_PREFIXES:
        return False
    if topic == "SL":
        return code.startswith("SL.UEM")
    if "annual %" in n or "annual growth" in n:
        return True
    if topic == "NV":                                       # value added by sector, % of GDP = structure, not balance
        return False
    return bool(re.search(r"\(% (of )?(gdp|gni|total reserves|total external debt)|% of exports of goods, services|"
                          r"months of imports|to total reserves ratio", n))


def short_name(name: str) -> str:
    """Chart label: the World Bank name without its long standard phrases."""
    for a, b in [(" (modeled ILO estimate)", ""), ("goods, services and primary income", "goods and services"), ("annual growth as % of broad money", "yearly change, % of money"),
                 ("General government final consumption expenditure", "Government consumption"), ("Households and NPISHs Final", "Household"), (", etc.", "")]:
        name = name.replace(a, b)
    return name


def is_debt_or_inflation(code: str, name: str) -> bool:
    """Measures that must never count as "healthier when higher": external debt, debt service, bank lending to the
    government, inflation."""
    n = name.lower()
    return ("debt" in n and code.startswith("DT.")) or n.startswith(("inflation", "claims on central government"))


def interpretability(name: str) -> float:
    """Heuristic score: ratios, rates, per-capita and indices are easier to read than local-currency levels."""
    s = 0.0
    n = name.lower()
    if re.search(r"% of|\(%|annual %|percent|per capita|per 1,000|per 100|index|ratio|rate", n):
        s += 3
    if "lcu" in n:
        s -= 3
    if "current us$" in n:
        s -= 1
    if "constant" in n:
        s += 0.5
    if any(k in n for k in ["modeled ilo", "national estimate"]):
        s -= 0.5
    return s - len(name) / 200


def screen(wide: pd.DataFrame, years=(2000, 2024), min_coverage=0.8):
    """Steps 1–3. Returns (clean frame years × indicators, per-indicator log, imputation log)."""
    x = wide.loc[years[0]:years[1]]
    cov = x.notna().mean()
    log = pd.DataFrame({"coverage": cov})
    log["stage_dropped"] = np.where(cov < min_coverage, "1_coverage", "")
    keep = cov[cov >= min_coverage].index
    xi = x[keep].interpolate(limit_area="inside")
    imputed = x[keep].isna() & xi.notna()
    imp = imputed.stack()
    imp = imp[imp].reset_index()
    imp.columns = ["year", "indicator_code", "imputed"]
    imp["value_imputed"] = [xi.loc[y, c] for y, c in zip(imp.year, imp.indicator_code)]
    edge = xi.columns[xi.isna().any()]
    log.loc[edge, "stage_dropped"] = "2_edge_gap_no_extrapolation"
    xi = xi.drop(columns=edge)
    imp = imp[~imp.indicator_code.isin(edge)].drop(columns="imputed")
    sd, mu = xi.std(), xi.mean().abs()
    nzv = xi.columns[(xi.nunique() < 3) | (sd / mu.replace(0, np.nan) < 1e-3) | (sd == 0)]
    log.loc[nzv, "stage_dropped"] = "3_near_zero_variance"
    return xi.drop(columns=nzv), log, imp


def prune(x: pd.DataFrame, names: pd.Series, r_max: float = 0.95, first=()) -> list[str]:
    """Step 6: greedy pruning, `first` (the anchors) before the others, then by interpretability; returns kept codes."""
    first = list(first)
    order = [c for c in first if c in x.columns] + sorted(
        (c for c in x.columns if c not in first), key=lambda c: (-interpretability(names.get(c, c)), c))
    corr = x.corr().abs()
    kept: list[str] = []
    for c in order:
        if not kept or corr.loc[c, kept].max() <= r_max:
            kept.append(c)
    return kept


def run_pca(x: pd.DataFrame):
    """Step 7: standardise + PCA (all components)."""
    z = StandardScaler().fit_transform(x.values)
    p = PCA().fit(z)
    scores = pd.DataFrame(p.transform(z), index=x.index, columns=[f"PC{i+1}" for i in range(p.n_components_)])
    load = pd.DataFrame(p.components_.T, index=x.columns, columns=scores.columns)
    return p, scores, load


def compact_subset(x: pd.DataFrame, load: pd.DataFrame, evr: np.ndarray, var_target=0.9, subset_r=0.7) -> list[str]:
    """Step 8: one representative per leading PC, mutually |r| ≤ subset_r."""
    k = int(np.searchsorted(np.cumsum(evr), var_target) + 1)
    corr = x.corr().abs()
    chosen: list[str] = []
    for pc in load.columns[:k]:
        for c in load[pc].abs().sort_values(ascending=False).index:
            if c not in chosen and (not chosen or corr.loc[c, chosen].max() <= subset_r):
                chosen.append(c)
                break
    return chosen


def orient(pc1: pd.Series, wide: pd.DataFrame, anchors: dict[str, int]) -> tuple[pd.Series, float, pd.DataFrame]:
    """Step 9: sign by the majority of the anchors, then 0–100 min–max scaling. Returns (index, sign, anchor table)."""
    a = pd.DataFrame([{"indicator_code": c, "expected": d, "r_with_index": pc1.corr(wide.loc[pc1.index, c])}
                      for c, d in anchors.items()])
    sign = 1.0 if (np.sign(a.r_with_index) * a.expected).sum() >= 0 else -1.0
    a["r_with_index"] *= sign
    e = sign * pc1
    return (e - e.min()) / (e.max() - e.min()) * 100, sign, a


def detrended_r(x: pd.DataFrame, index: pd.Series) -> float:
    """Robustness: remove a straight line from every indicator, repeat the PCA, and correlate its PC1 with the
    de-trended index (|r|). High = the index is more than a trend."""
    t = np.arange(len(x))
    res = lambda v: v - np.polyval(np.polyfit(t, v, 1), t)
    pc1 = run_pca(x.apply(lambda c: res(c.values)))[1].PC1
    return float(abs(np.corrcoef(pc1, res(index.values))[0, 1]))


def cluster(x: pd.DataFrame, k: int):
    """Step 10: Ward clustering of indicators on correlation distance."""
    r = x.corr().clip(-1, 1)
    d = np.sqrt(np.clip(2 * (1 - r.values), 0, None))
    np.fill_diagonal(d, 0)
    Z = linkage(squareform(d, checks=False), method="ward")
    return Z, pd.Series(fcluster(Z, k, criterion="maxclust"), index=x.columns, name="cluster")


def agreement(clusters: pd.Series, load: pd.DataFrame, k: int) -> float:
    """Adjusted Rand index between clusters and each indicator's dominant PC among the first k."""
    dom = load.iloc[:, :k].abs().idxmax(axis=1).loc[clusters.index]
    return float(adjusted_rand_score(clusters, dom))


def run(wide: pd.DataFrame, names: pd.Series, years=(2000, 2024), min_coverage=0.8, prune_r=0.95,
        var_target=0.9, subset_r=0.7, kind: str = "health", extra=(), without=()) -> dict:
    """Full Q7 pipeline; returns every intermediate needed for the notebook, tests and exports.

    `kind="health"` applies steps 4 and 5 and gives the Economic Health Index; `kind="development"` skips them and gives
    the long-run index. `extra` / `without` add or remove indicator codes for the robustness checks."""
    x, log, imp = screen(wide, years, min_coverage)
    anchors, n_screened = (ANCHORS if kind == "health" else DEV_ANCHORS), x.shape[1]
    if kind == "health":
        sf = [c for c in x.columns if is_scale_free(names[c])]
        mb = [c for c in sf if is_macro_balance(c, names[c])]
        log.loc[[c for c in x.columns if c not in sf], "stage_dropped"] = "4_not_scale_free"
        log.loc[[c for c in sf if c not in mb], "stage_dropped"] = "5_not_macro_balance"
        x = x[[c for c in x.columns if (c in mb or c in extra) and c not in without]]
    kept = prune(x, names, prune_r, first=anchors if kind == "health" else ())
    log.loc[[c for c in x.columns if c not in kept], "stage_dropped"] = f"6_pruned_r>{prune_r}"
    xk = x[kept]
    p, scores, load = run_pca(xk)
    evr = p.explained_variance_ratio_
    subset = compact_subset(xk, load, evr, var_target, subset_r)
    index, sign, a = orient(scores.PC1, wide, anchors)
    scores["PC1"], load["PC1"] = scores.PC1 * sign, load.PC1 * sign          # chart signs = index direction
    a["loading"] = a.indicator_code.map(load.PC1)
    k = int(np.searchsorted(np.cumsum(evr), var_target) + 1)
    Z, cl = cluster(xk, max(k, 2))
    log["kept_final"] = log.index.isin(kept)
    log["in_compact_subset"] = log.index.isin(subset)
    log["cluster"] = cl.reindex(log.index)
    log["name"] = names.reindex(log.index)
    log["interpretability"] = [interpretability(names.get(c, c)) for c in log.index]
    return {"x": xk, "log": log, "imputations": imp, "pca": p, "scores": scores, "loadings": load, "evr": evr,
            "subset": subset, "index": index, "anchors": a, "k": k, "Z": Z, "clusters": cl,
            "ari": agreement(cl, load, max(k, 2)), "n_screened": n_screened}


def leave_one_year_out(x: pd.DataFrame, load: pd.Series) -> float:
    """Robustness: smallest |r| between the PC1 loadings and those of a PCA without one of the years."""
    return float(min(abs(np.corrcoef(run_pca(x.drop(y))[2].PC1, load)[0, 1]) for y in x.index))


def export(o: dict, dev: dict) -> dict[str, pd.DataFrame]:
    """`o` = health run, `dev` = development run. Write fact_pca_scores, pca_loadings, pca_features (processed, CSV + Parquet) and the imputation log."""
    from .common import log_missing, write_table
    from .paths import AUDIT, PROCESSED
    sc = o["scores"].iloc[:, :5].copy()
    sc.columns = [c.lower() for c in sc.columns]
    sc["ehi_0_100"] = o["index"]
    sc["dev_index_0_100"] = dev["index"].reindex(sc.index)
    sc = sc.rename_axis("year").reset_index()
    ld = o["loadings"].iloc[:, :5].rename_axis("indicator_code").reset_index().melt(
        id_vars="indicator_code", var_name="component", value_name="loading")
    ld["explained_variance_pct"] = ld.component.map(
        {f"PC{i+1}": v * 100 for i, v in enumerate(o["evr"][:5])})
    ld["abs_rank"] = ld.groupby("component").loading.transform(lambda s: s.abs().rank(ascending=False)).astype(int)
    ft = o["log"].rename_axis("indicator_code").reset_index()
    ft["cluster"] = ft.cluster.astype("Int64")
    ft["in_dev_index"] = ft.indicator_code.isin(dev["x"].columns)
    ft["coverage_pct"] = ft.pop("coverage") * 100
    ft["short_name"] = ft.name.map(short_name)
    ft = ft[["indicator_code", "name", "short_name", "coverage_pct", "stage_dropped", "kept_final", "in_compact_subset", "in_dev_index", "cluster",
             "interpretability"]].rename(columns={"name": "indicator_name"})
    evr = np.asarray(o["evr"]) * 100
    va = pd.DataFrame({"component_num": np.arange(1, len(evr) + 1), "explained_variance_pct": evr,
                       "cumulative_variance_pct": evr.cumsum()})
    va.insert(1, "component", "PC" + va.component_num.astype(str))
    out = {"fact_pca_scores": sc, "pca_loadings": ld, "pca_features": ft, "pca_variance": va}
    for k, v in out.items():
        write_table(v, k, PROCESSED)
    o["imputations"].to_csv(AUDIT / "pca_imputation_log.csv", index=False, lineterminator="\n")
    log_missing("pca_input (wb_pak_wide 2000–2024)", f"{o['imputations'].indicator_code.nunique()} indicators",
                "interior gaps only", len(o["imputations"]), "linear interpolation within series (flagged in "
                "1_Data_Wrangling_and_Pipeline/logs/pca_imputation_log.csv)", "PCA needs complete years; no extrapolation at the edges")
    log_missing("pca_input (wb_pak_wide 2000–2024)", "indicators with edge gaps",
                f"{(o['log'].stage_dropped == '2_edge_gap_no_extrapolation').sum()} indicators", 0,
                "dropped from PCA", "missing first/last years cannot be interpolated within the series")
    return out
