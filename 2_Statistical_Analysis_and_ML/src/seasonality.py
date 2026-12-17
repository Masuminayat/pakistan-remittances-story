"""Q3: seasonality of Pakistan's remittances and the Ramadan/Eid effect.

Design (documented in 5_Report_and_Presentation/methodology.md):
* Detrending: y_t = 100·ln(R_t) − 100·ln(centred 2×12 moving average) (≈ % deviation from trend).
* Moving-holiday regressors (X-13 Easter-effect style): share of the month's days that fall in the `window` days
  before Eid-ul-Fitr / Eid-ul-Adha (Umm al-Qura dates). Eid moves ~11 days earlier every Gregorian year, so over
  20+ years it passes through every calendar month; this separates the Eid effect from the fixed month effect.
* OLS of y on 11 calendar-month dummies + the two holiday shares, Newey–West (HAC, 12 lags) standard errors.
  β is the % deviation for a month whose days are *all* in the pre-Eid window.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.seasonal import STL

from .features import islamic_events

HOLIDAYS = {"pre_fitr": "eid_fitr", "pre_adha": "eid_adha"}


def pre_holiday_share(months: pd.DatetimeIndex, dates: pd.Series, window: int = 30) -> pd.Series:
    """Share of each month's days lying in [date − window, date − 1] for any holiday date."""
    days = pd.Series(0.0, index=months)
    for d in dates:
        for day in pd.date_range(d - pd.Timedelta(days=window), d - pd.Timedelta(days=1), freq="D"):
            m = pd.Timestamp(day.year, day.month, 1)
            if m in days.index:
                days[m] += 1
    return days / months.days_in_month.values


def post_holiday_share(months: pd.DatetimeIndex, dates: pd.Series, window: int = 30) -> pd.Series:
    """Share of each month's days lying in [date, date + window − 1] (the weeks after Eid)."""
    shifted = pd.Series(dates) + pd.Timedelta(days=window)
    return pre_holiday_share(months, shifted, window)


def detrend(s: pd.Series) -> pd.Series:
    """100 × log deviation from the centred 2×12 moving average (NaN at both ends)."""
    ls = 100 * np.log(s)
    ma = ls.rolling(12, center=True).mean().rolling(2).mean().shift(-1)
    return ls - ma


def design(remit: pd.Series, start: str, end: str | None = None, window: int = 30) -> pd.DataFrame:
    """Regression frame: detrended y, month dummies, pre-Eid shares, Eid-in-month flags."""
    s = remit.asfreq("MS")
    y = detrend(s)
    idx = s.index
    ev = islamic_events(idx.min().year - 1, idx.max().year + 1)
    df = pd.DataFrame({"y": y, "month_num": idx.month}, index=idx)
    for k, col in HOLIDAYS.items():
        df[k] = pre_holiday_share(idx, ev[col], window)
        df[k.replace("pre_", "post_")] = post_holiday_share(idx, ev[col], window)
    df = df.loc[start:end].dropna()
    return df


def strongest_month_before_eid(df: pd.DataFrame) -> tuple[int, int]:
    """(years whose strongest month is a month before an Eid, complete years). A month counts as "before an Eid" when at least
    half of its days lie in the 30 days before Eid-ul-Fitr or Eid-ul-Adha."""
    before = (df[["pre_fitr", "pre_adha"]] >= 0.5).any(axis=1)
    years = df.y.groupby(df.index.year).agg(["size", "idxmax"]).query("size == 12")
    return int(before.loc[years["idxmax"]].sum()), len(years)


def fit(df: pd.DataFrame, regressors=("pre_fitr", "pre_adha"), hac_lags: int = 12):
    """OLS with month dummies (Jan = reference) + regressors; HAC standard errors."""
    X = pd.get_dummies(df.month_num, prefix="m", drop_first=True, dtype=float)
    X[list(regressors)] = df[list(regressors)]
    X = sm.add_constant(X)
    return sm.OLS(df.y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})


def effects_table(model, regressors=("pre_fitr", "pre_adha")) -> pd.DataFrame:
    """β, 95% CI, p-value and implied % effect (exp(β/100) − 1) for the holiday regressors."""
    ci = model.conf_int()
    rows = []
    for r in regressors:
        b = model.params[r]
        rows.append({"regressor": r, "beta_logpts": b, "ci_low": ci.loc[r, 0], "ci_high": ci.loc[r, 1],
                     "p_value": model.pvalues[r], "effect_pct": (np.exp(b / 100) - 1) * 100,
                     "effect_low_pct": (np.exp(ci.loc[r, 0] / 100) - 1) * 100,
                     "effect_high_pct": (np.exp(ci.loc[r, 1] / 100) - 1) * 100})
    return pd.DataFrame(rows).set_index("regressor")


def seasonal_index(df: pd.DataFrame) -> pd.DataFrame:
    """Average detrended deviation by calendar month (raw: Eid effects included), with 95% CI."""
    g = df.groupby("month_num").y
    out = pd.DataFrame({"mean": g.mean(), "sd": g.std(), "n": g.size()})
    out["ci95"] = 1.96 * out.sd / np.sqrt(out.n)
    return out


def stl(remit: pd.Series, start: str):
    """Robust STL (period 12) on 100·ln(remittances)."""
    s = 100 * np.log(remit.asfreq("MS").loc[start:].dropna())
    return STL(s, period=12, robust=True).fit()


def around_eid(monthly: pd.DataFrame, dates: pd.DataFrame) -> pd.DataFrame:
    """Return paired calendar-month profiles for complete fiscal years since July 2005.

    Fit robust STL on monthly log transfers starting in January 2003, retaining
    observations on both sides of the reporting window. The trend plus the
    usual seasonal component is the normal month. Convert the remainder back
    to a percentage of this baseline. Align five Gregorian months to each Eid,
    even when they cross a fiscal boundary. Average repeat festivals within
    the same fiscal year before averaging years, so every year has equal weight.
    Unlike the 30-day regression, this describes whole observed calendar months.
    """
    total = monthly.set_index("month").remit_total_usd_mn.dropna().sort_index()
    data = total.loc["2003-01":].asfreq("MS")
    if data.isna().any() or (data <= 0).any():
        raise ValueError("Eid profiles require consecutive positive monthly totals")
    fit_stl = STL(np.log(data), period=12, seasonal=25, robust=True).fit()
    adjusted = 100 * np.expm1(fit_stl.resid)
    complete = dates[dates.date.isin(total.index)].groupby("fy_end_year").size()
    rows = []
    for year in complete[(complete == 12) & (complete.index >= 2006)].index:
        for kind, label in (("fitr", "Eid-ul-Fitr"), ("adha", "Eid-ul-Adha")):
            events = dates.loc[(dates.fy_end_year == year) & dates[f"eid_{kind}_in_month"], "date"]
            windows = [pd.date_range(d - pd.DateOffset(months=2), periods=5, freq="MS") for d in events]
            if not windows or any(not w.isin(adjusted.index).all() for w in windows):
                continue
            values = np.mean([adjusted.loc[w].to_numpy() for w in windows], axis=0)
            for offset, period in enumerate(("2 months before", "1 month before", "Eid month",
                                             "1 month after", "2 months after"), start=-2):
                rows.append((year, label, offset, period, len(windows), values[offset + 2]))
    columns = ["fy_end_year", "festival", "month_offset", "eid_period", "event_count", "vs_normal_pct"]
    result = pd.DataFrame(rows, columns=columns)
    return result[result.groupby("fy_end_year").festival.transform("nunique") == 2].reset_index(drop=True)
