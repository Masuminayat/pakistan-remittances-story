"""Q4: sensitivity of remittances to PKR depreciation and CPI inflation.

All series are growth rates (log-differences), never raw levels, to avoid spurious correlation between trending
series. YoY (12-month) log-differences overlap, so plain Pearson p-values overstate significance; every inference
uses OLS with Newey–West (HAC) standard errors. Correlation is not causation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def _ols_hac(y: pd.Series, X: pd.DataFrame, lags: int):
    d = pd.concat([y, X], axis=1).dropna()
    return sm.OLS(d.iloc[:, 0], sm.add_constant(d.iloc[:, 1:])).fit(cov_type="HAC", cov_kwds={"maxlags": lags}), len(d)


def ccf_table(y: pd.Series, x: pd.Series, lags=range(0, 7), hac_lags: int = 12, controls: pd.DataFrame | None = None):
    """corr(y_t, x_{t−k}) for k in lags: Pearson r + naive p, and the HAC p-value of the slope of y on x_{t−k}
    (with optional controls such as month dummies). Positive k = x leads y."""
    rows = []
    for k in lags:
        xk = x.shift(k).rename("x")
        d = pd.concat([y.rename("y"), xk], axis=1).dropna()
        r, p = stats.pearsonr(d.y, d.x)
        X = xk.to_frame() if controls is None else pd.concat([xk, controls], axis=1)
        m, n = _ols_hac(y, X, hac_lags)
        rows.append({"lag": k, "r": r, "p_naive": p, "slope": m.params["x"], "p_hac": m.pvalues["x"], "n": n})
    return pd.DataFrame(rows).set_index("lag")


def rolling_corr(y: pd.Series, x: pd.Series, window: int = 36) -> pd.Series:
    """Rolling Pearson correlation (complete windows only)."""
    d = pd.concat([y, x], axis=1).dropna()
    return d.iloc[:, 0].rolling(window).corr(d.iloc[:, 1])


def gap_test(y: pd.Series, fx: pd.Series, cpi: pd.Series, start: str, end: str, hac_lags: int = 12):
    """y = a + b·fx + c·cpi + d·GAP + e·GAP·fx: did remittance growth deviate during the FX-gap window?
    Returns the fitted model and the frame used."""
    d = pd.concat([y.rename("remit"), fx.rename("fx"), cpi.rename("cpi")], axis=1).dropna()
    d["gap"] = ((d.index >= start) & (d.index <= end)).astype(float)
    d["gap_x_fx"] = d.gap * d.fx
    m = sm.OLS(d.remit, sm.add_constant(d[["fx", "cpi", "gap", "gap_x_fx"]])).fit(
        cov_type="HAC", cov_kwds={"maxlags": hac_lags})
    return m, d


def gap_average(model, frame: pd.DataFrame) -> dict:
    """Average effect inside the window: d + e·mean(fx in the window), with its HAC p-value and 95% interval.

    The coefficient d alone is the effect at ZERO depreciation, which never occurred in the window (the rupee was falling
    fast), so d must not be read as the shortfall of the period."""
    mean_fx = frame.loc[frame.gap == 1, "fx"].mean()
    t = model.t_test([1.0 * (n == "gap") + mean_fx * (n == "gap_x_fx") for n in model.params.index])
    low, high = t.conf_int()[0]
    return {"avg": t.effect.item(), "avg_p": t.pvalue.item(), "avg_low": low, "avg_high": high, "mean_fx": mean_fx,
            "months": int(frame.gap.sum())}


def annual_peer_corr(panel: pd.DataFrame, ycol: str, xcol: str) -> pd.DataFrame:
    """Per-country Pearson r (and p) between annual growth series; plus the pooled estimate."""
    rows = []
    for iso, g in panel.dropna(subset=[ycol, xcol]).groupby("iso3"):
        r, p = stats.pearsonr(g[ycol], g[xcol])
        rows.append({"iso3": iso, "r": r, "p": p, "n": len(g)})
    g = panel.dropna(subset=[ycol, xcol])
    r, p = stats.pearsonr(g[ycol], g[xcol])
    rows.append({"iso3": "POOLED", "r": r, "p": p, "n": len(g)})
    return pd.DataFrame(rows).set_index("iso3")
