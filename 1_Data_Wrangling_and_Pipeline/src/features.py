"""Feature engineering: calendar/Hijri features, growth rates, rolling sums, concentration, composites.

Every derived attribute is documented in 5_Report_and_Presentation/data_dictionary.md (generated from DERIVED_DOCS below).
"""
from __future__ import annotations

import calendar

import numpy as np
import pandas as pd
from hijridate import Gregorian, Hijri

# ---------------------------------------------------------------------------------------------------------------
# Islamic calendar (Umm al-Qura tables via hijridate). Pakistan's moon-sighting can differ by ±1 day from these
# dates; at monthly grain this only matters when an Eid falls on the 1st/last day of a month (see brain).
# ---------------------------------------------------------------------------------------------------------------

def islamic_events(start_year: int, end_year: int) -> pd.DataFrame:
    """Gregorian dates of Ramadan 1, Eid-ul-Fitr (1 Shawwal) and Eid-ul-Adha (10 Dhu al-Hijja) per Hijri year."""
    h0 = Gregorian(start_year, 1, 1).to_hijri().year - 1
    h1 = Gregorian(end_year, 12, 31).to_hijri().year + 1
    rows = []
    for hy in range(h0, h1 + 1):
        r1 = Hijri(hy, 9, 1).to_gregorian()
        fitr = Hijri(hy, 10, 1).to_gregorian()
        adha = Hijri(hy, 12, 10).to_gregorian()
        rows.append({"hijri_year": hy, "ramadan_start": pd.Timestamp(r1.year, r1.month, r1.day),
                     "eid_fitr": pd.Timestamp(fitr.year, fitr.month, fitr.day),
                     "eid_adha": pd.Timestamp(adha.year, adha.month, adha.day)})
    ev = pd.DataFrame(rows)
    ev["ramadan_end"] = ev.eid_fitr - pd.Timedelta(days=1)
    return ev


def hijri_month_features(months: pd.DatetimeIndex) -> pd.DataFrame:
    """Per Gregorian month: Ramadan day count/share, Eid flags and dates, month-before-Eid flags, days to next Eid."""
    ev = islamic_events(months.min().year - 1, months.max().year + 1)
    ram_days = pd.Series(0, index=months, dtype=int)
    for r in ev.itertuples():
        for d in pd.date_range(r.ramadan_start, r.ramadan_end, freq="D"):
            m = pd.Timestamp(d.year, d.month, 1)
            if m in ram_days.index:
                ram_days[m] += 1
    out = pd.DataFrame(index=months)
    out["ramadan_days"] = ram_days
    out["ramadan_share"] = ram_days / months.days_in_month
    for name in ("eid_fitr", "eid_adha"):
        dates = pd.Series(ev[name].values)
        month_of = dates.dt.to_period("M").dt.to_timestamp()
        out[f"{name}_in_month"] = months.isin(month_of)
        out[f"{name}_date"] = pd.Series(dates.values, index=month_of.values).groupby(level=0).first().reindex(months)
        prev_month = (month_of - pd.offsets.MonthBegin(1))
        out[f"month_before_{name}"] = months.isin(prev_month)
        nxt = []
        for m in months:
            later = dates[dates >= m]
            nxt.append(int((later.min() - m).days) if len(later) else np.nan)
        out[f"days_to_next_{name}"] = nxt
    out["eid_any_in_month"] = out.eid_fitr_in_month | out.eid_adha_in_month
    out["month_before_any_eid"] = out.month_before_eid_fitr | out.month_before_eid_adha
    return out


# ---------------------------------------------------------------------------------------------------------------
# Growth / rolling helpers (monthly series indexed by first-of-month)
# ---------------------------------------------------------------------------------------------------------------

def pct_change(s: pd.Series, periods: int) -> pd.Series:
    """Percentage change over `periods`; NaN where the base is 0 or missing (no division by zero)."""
    base = s.shift(periods)
    return ((s / base.where(base != 0)) - 1) * 100


def dlog(s: pd.Series, periods: int) -> pd.Series:
    """100 × log-difference over `periods` (≈ % growth; additive, used for correlations in Q4)."""
    return 100 * (np.log(s.where(s > 0)) - np.log(s.where(s > 0).shift(periods)))


def rolling_sum_complete(s: pd.Series, window: int = 12) -> pd.Series:
    """Rolling sum that is NaN unless all `window` months are present."""
    return s.rolling(window, min_periods=window).sum()


def fytd(s: pd.Series, fy_end_year: pd.Series) -> pd.Series:
    """Fiscal-year-to-date cumulative sum (Pakistan FY Jul–Jun)."""
    return s.groupby(fy_end_year.values).cumsum()


def hhi(shares_pct: pd.Series) -> float:
    """Herfindahl–Hirschman index on percentage shares (0–10,000)."""
    return float((shares_pct ** 2).sum())


# ---------------------------------------------------------------------------------------------------------------
# WEO composite (IMF aggregation method, Database Appendix p. 8–9)
# ---------------------------------------------------------------------------------------------------------------
PPP_WEIGHTED_ARITH = ["NGDP_RPCH"]                      # domestic growth rates: PPP-GDP weights
PPP_WEIGHTED_LOG = ["PCPIPCH"]                          # EMDE inflation: log differences, PPP-GDP weights
USD_SUM_RATIOS = ["GGXCNL_NGDP", "GGXWDG_NGDP", "BCA_NGDPD"]   # fiscal/external: sums in US$ → ratio to US$ GDP
SUMS = ["PPPGDP", "LP", "NGDPD"]


def weo_composite(weo: pd.DataFrame, members: list[str], entity_id: str = "PEER_COMPOSITE") -> pd.DataFrame:
    """PPP-GDP-weighted composite of `members`, following the WEO aggregation conventions.

    * NGDP_RPCH: Σ w_i g_i with w_i = PPPGDP_i / Σ PPPGDP (same year)
    * PCPIPCH : 100 × (exp(Σ w_i ln(1 + π_i/100)) − 1)
    * fiscal / current-account ratios: Σ (ratio_i × NGDPD_i) / Σ NGDPD_i (US$ sums; flows at average rates)
    * PPPGDP, LP, NGDPD: sums; PPPPC = Σ PPPGDP / Σ LP (× 1,000 because PPPGDP is in billions and LP in millions)
    A year is computed only when every member has the value and its weight (100% weight coverage ≥ WEO's 90% rule).
    is_projection (per indicator) = any member's own series OR the weight series it uses (PPPGDP / NGDPD / LP) is a
    projection in that year (e.g. India's LP is an estimate after FY2012/13, so composite LP/PPPPC are flagged).
    """
    w = weo[weo.entity_id.isin(members)]
    v = w.pivot_table(index=["year", "entity_id"], columns="indicator_id", values="value")
    pr = w.pivot_table(index="year", columns="indicator_id", values="is_projection", aggfunc="max").astype(bool)
    weight_of = {**{i: ["PPPGDP"] for i in PPP_WEIGHTED_ARITH + PPP_WEIGHTED_LOG},
                 **{i: ["NGDPD"] for i in USD_SUM_RATIOS}, "PPPPC": ["PPPGDP", "LP"]}

    def is_proj(ind, year):
        cols = [c for c in [ind] + weight_of.get(ind, []) if c in pr.columns]
        return bool(pr.loc[year, cols].any()) if year in pr.index and cols else False
    out = []
    for year, g in v.groupby(level=0):
        g = g.droplevel(0)
        if len(g) < len(members):
            continue
        res = {}
        ppp = g["PPPGDP"]
        if ppp.notna().all():
            wts = ppp / ppp.sum()
            for ind in PPP_WEIGHTED_ARITH:
                if g[ind].notna().all():
                    res[ind] = float((wts * g[ind]).sum())
            for ind in PPP_WEIGHTED_LOG:
                if g[ind].notna().all():
                    res[ind] = float(100 * (np.exp((wts * np.log1p(g[ind] / 100)).sum()) - 1))
        if g["NGDPD"].notna().all():
            for ind in USD_SUM_RATIOS:
                if g[ind].notna().all():
                    res[ind] = float((g[ind] * g["NGDPD"]).sum() / g["NGDPD"].sum())
        for ind in SUMS:
            if g[ind].notna().all():
                res[ind] = float(g[ind].sum())
        if "PPPGDP" in res and "LP" in res:
            res["PPPPC"] = res["PPPGDP"] / res["LP"] * 1000
        for ind, val in res.items():
            out.append({"entity_id": entity_id, "indicator_id": ind, "year": int(year), "value": val,
                        "is_projection": is_proj(ind, year)})
    return pd.DataFrame(out)


DERIVED_DOCS = {
    "yoy_pct": "Year-on-year % change vs the same month a year earlier: (x_t / x_{t−12} − 1) × 100; NaN if base is 0/missing.",
    "mom_pct": "Month-on-month % change: (x_t / x_{t−1} − 1) × 100.",
    "roll12_usd_mn": "Sum of the last 12 months (NaN until 12 months are available).",
    "fytd_usd_mn": "Cumulative sum from July of the current Pakistan fiscal year.",
    "share_of_cash_pct": "Corridor value / SBP cash total × 100 (top-level corridors sum to 100%).",
    "top3_share_pct": "Sum of the three largest top-level corridor shares (%).",
    "hhi": "Herfindahl–Hirschman index Σ share_i² over top-level corridors (shares in %; 0–10,000). 'Other countries' "
           "is treated as one corridor; the Jul 2018 split of 3 new corridors mechanically lowers HHI.",
    "pkr_depr_mom_pct": "PKR depreciation vs US$, month-on-month: (PKR/USD_t / PKR/USD_{t−1} − 1) × 100 (+ = weaker PKR).",
    "pkr_depr_yoy_pct": "PKR depreciation vs US$, year-on-year (+ = weaker PKR).",
    "remit_total_pkr_bn": "Total remittances converted to PKR billion at the monthly average PKR/USD rate.",
    "remit_real_pkr_bn_fy2016": "remit_total_pkr_bn deflated by the chained CPI index (FY2015-16 = 100): constant FY2015-16 PKR.",
    "remit_dlog12": "100 × ln(x_t / x_{t−12}) for total US$ remittances (log-difference growth, used in Q4).",
    "fx_dlog12": "100 × ln(PKR/USD_t / PKR/USD_{t−12}).",
    "cpi_dlog12": "100 × ln(CPI index_t / index_{t−12}).",
    "ramadan_days / ramadan_share": "Days of Ramadan falling in the month (Umm al-Qura via hijridate) and that count / days in month.",
    "eid_fitr_in_month / eid_adha_in_month": "Month contains 1 Shawwal / 10 Dhu al-Hijja.",
    "month_before_eid_*": "The month immediately before the Eid month.",
    "days_to_next_eid_*": "Days from the 1st of the month to the next Eid date (0 if Eid is on the 1st).",
}
