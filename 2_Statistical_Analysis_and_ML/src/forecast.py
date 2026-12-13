"""Monthly remittance forecasts: SARIMA and Prophet (both required by the proposal), ETS and a simple benchmark.

* Target: total workers' remittances, US$ mn, on a log (or Box-Cox) scale; forecasts are medians after transforming back.
* SARIMA and Prophet use the calendar-known regressors from Q3: share of the month's days in the 30 days before / after
  Eid-ul-Fitr and Eid-ul-Adha (Umm al-Qura). ETS has no regressors, so one ETS variant is fitted on logs after an Eid
  correction estimated on the training data only.
* Every candidate passes the same two tests: (1) a 24-month hold-out (fit to T−24); (2) a rolling origin: fit to a past
  month, forecast the next 12, move on three months (from Dec 2017). Measures: MAPE, RMSE, mean error (bias), coverage.
* Rule, fixed before the results were seen: the lowest `score` wins, score = mean over the two tests of
  (MAPE + |mean percentage error|). A model that is always too low is punished twice. The same rule picks the best variant
  inside each family and the preferred model.
* SARIMA orders: AIC on the data before the hold-out with stationary, invertible models. The earlier search allowed non-stationary
  models; these drop more months from the likelihood when they have more terms, so their AIC values were not comparable.
* Intervals: all models were too sure of themselves in the rolling test, so the band widths are calibrated (split conformal):
  multiplied by the factor that would have covered 80% / 95% of the rolling errors. For the hold-out test the
  factor uses only windows that end before the hold-out.
* Final: refit on all data and forecast to the end of dim_date (Jun 2028) with 80% and 95% intervals.
"""
from __future__ import annotations

import itertools
import logging
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from joblib import Parallel, delayed
from scipy.stats import boxcox_normmax
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

from .features import islamic_events
from .seasonality import post_holiday_share, pre_holiday_share

REG = ["pre_fitr", "pre_adha", "post_fitr", "post_adha"]
BANDS = [("80", 0.80), ("95", 0.95)]
# name -> (Box-Cox instead of log, d, D, trend term); "c" with one difference = drift
SARIMA_SPECS = {"SARIMA, two differences (first version)": (False, 1, 1, "n"), "SARIMA, two differences, Box-Cox": (True, 1, 1, "n"),
                "SARIMA, seasonal difference + drift": (False, 0, 1, "c"), "SARIMA with drift": (False, 1, 0, "c")}
FIRST_VERSION = "SARIMA, two differences (first version)"
PROPHET_GRID = [(log, {"changepoint_range": cr, "changepoint_prior_scale": cps})
                for log in (True, False) for cr in (0.8, 0.95) for cps in (0.05, 0.3)]


def holiday_frame(index: pd.DatetimeIndex, window: int = 30) -> pd.DataFrame:
    """Eid regressors for any monthly index (past or future)."""
    ev = islamic_events(index.min().year - 1, index.max().year + 1)
    out = pd.DataFrame(index=index)
    for k, col in [("fitr", "eid_fitr"), ("adha", "eid_adha")]:
        out[f"pre_{k}"] = pre_holiday_share(index, ev[col], window).values
        out[f"post_{k}"] = post_holiday_share(index, ev[col], window).values
    return out


def future_index(y: pd.Series, h: int) -> pd.DatetimeIndex:
    """The h months after the last month of y."""
    return pd.date_range(y.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")


def _frame(index, mid, bands: dict) -> pd.DataFrame:
    out = pd.DataFrame({"yhat": np.asarray(mid)}, index=index)
    for tag, (lo, hi) in bands.items():
        out[f"lo{tag}"], out[f"hi{tag}"] = np.asarray(lo), np.asarray(hi)
    return out


# ----------------------------------------------------------------------------------------------------------- SARIMA
def _boxcox(v, lam: float):
    return np.log(v) if abs(lam) < 1e-6 else (v ** lam - 1) / lam


def _inverse(z, lam: float):
    return np.exp(z) if abs(lam) < 1e-6 else np.maximum(z * lam + 1, 1e-9) ** (1 / lam)


def fit_sarima(y: pd.Series, spec: str, order) -> tuple:
    """SARIMAX(p,d,q)(P,D,Q)12 with the Eid regressors; returns (fitted model, Box-Cox lambda; 0 = log)."""
    bc, d, D, trend = SARIMA_SPECS[spec]
    p, q, P, Q = order
    lam = float(boxcox_normmax(y.values, method="mle")) if bc else 0.0
    z = _boxcox(y, lam)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return sm.tsa.SARIMAX(z, exog=holiday_frame(z.index), order=(p, d, q), seasonal_order=(P, D, Q, 12), trend=trend,
                              enforce_stationarity=True, enforce_invertibility=True).fit(disp=False, maxiter=200), lam


def _aic(y: pd.Series, spec: str, order) -> float:
    try:
        return float(fit_sarima(y, spec, order)[0].aic)
    except Exception:  # noqa: BLE001  (orders that do not converge are skipped, not fatal)
        return np.inf


def select_orders(y: pd.Series) -> dict:
    """AIC grid over p, q ∈ {0,1,2} and P, Q ∈ {0,1} for each spec. All models of one spec use the same months, so AIC is
    comparable inside a spec (never between specs: they difference the data in another way)."""
    grid = [(k, o) for k in SARIMA_SPECS for o in itertools.product([0, 1, 2], [0, 1, 2], [0, 1], [0, 1])]
    aic = Parallel(n_jobs=-1, max_nbytes=None)(delayed(_aic)(y, k, o) for k, o in grid)
    out = {}
    for k in SARIMA_SPECS:
        out[k] = min((a, o) for (s, o), a in zip(grid, aic) if s == k)[1]
    return out


def sarima_forecast(y: pd.Series, h: int, spec: str, order) -> pd.DataFrame:
    """Median forecast and 80/95% intervals on the original scale."""
    m, lam = fit_sarima(y, spec, order)
    idx = future_index(y, h)
    fc = m.get_forecast(steps=h, exog=holiday_frame(idx))
    ci = {t: fc.conf_int(alpha=1 - c) for t, c in BANDS}
    return _frame(idx, _inverse(fc.predicted_mean.values, lam),
                  {t: (_inverse(c.iloc[:, 0].values, lam), _inverse(c.iloc[:, 1].values, lam)) for t, c in ci.items()})


# -------------------------------------------------------------------------------------------------------------- ETS
def ets_forecast(y: pd.Series, h: int, eid: bool = True, damped: bool = False) -> pd.DataFrame:
    """Holt-Winters as a state-space model on logs (= multiplicative seasonality and errors on the US$ scale)."""
    z, idx = np.log(y), future_index(y, h)
    past, fut = 0.0, 0.0
    if eid:                                                     # Eid effects from monthly changes, training data only
        X = holiday_frame(z.index).diff().iloc[1:]
        M = pd.get_dummies(z.index[1:].month, prefix="m").astype(float).set_index(X.index)
        beta = sm.OLS(z.diff().iloc[1:], pd.concat([X, M], axis=1)).fit().params[REG]
        past, fut = holiday_frame(z.index)[REG] @ beta, (holiday_frame(idx)[REG] @ beta).values
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = ETSModel((z - past).asfreq("MS"), error="add", trend="add", damped_trend=damped, seasonal="add",
                     seasonal_periods=12).fit(disp=False)
        pr = m.get_prediction(start=idx[0], end=idx[-1])
    ci = {t: pr.pred_int(alpha=1 - c) for t, c in BANDS}
    return _frame(idx, np.exp(pr.predicted_mean.values + fut),
                  {t: (np.exp(c.iloc[:, 0].values + fut), np.exp(c.iloc[:, 1].values + fut)) for t, c in ci.items()})


# ---------------------------------------------------------------------------------------------------------- Prophet
def prophet_forecast(y: pd.Series, h: int, log: bool = True, params: dict | None = None, seed: int = 42) -> pd.DataFrame:
    """Prophet with yearly seasonality and Eid regressors, on ln(y) (additive) or on US$ with multiplicative seasonality.
    The intervals come from predictive samples."""
    import cmdstanpy  # noqa: F401  (imported first, or it would create its logger again)
    from prophet import Prophet
    logging.getLogger("cmdstanpy").disabled = True                     # setLevel is reset when the sampler starts
    logging.getLogger("prophet").setLevel(logging.ERROR)
    f, inv, mode = (np.log, np.exp, "additive") if log else (np.asarray, np.asarray, "multiplicative")
    idx = future_index(y, h)
    df = pd.DataFrame({"ds": y.index, "y": f(y.values)}).join(holiday_frame(y.index).reset_index(drop=True))
    m = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False, seasonality_mode=mode,
                uncertainty_samples=1000, **(params or {}))
    for r in REG:
        m.add_regressor(r, mode=mode)
    np.random.seed(seed)
    m.fit(df, seed=seed)
    smp = inv(m.predictive_samples(pd.DataFrame({"ds": idx}).join(holiday_frame(idx).reset_index(drop=True)))["yhat"])
    q = lambda c: np.percentile(smp, c, axis=1)
    return _frame(idx, q(50), {"80": (q(10), q(90)), "95": (q(2.5), q(97.5))})


def seasonal_naive(y_level: pd.Series, h: int) -> pd.Series:
    """Benchmark: value 12 months earlier × trailing 12-month growth of the 12-month sum."""
    g = y_level.iloc[-12:].sum() / y_level.iloc[-24:-12].sum()
    idx = pd.date_range(y_level.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")
    base = [y_level.iloc[-12 + (i % 12)] * g ** (1 + i // 12) for i in range(h)]
    return pd.Series(base, index=idx)


def candidates(orders: dict) -> dict:
    """name -> (family, function(y, h)). Every model that is compared."""
    out = {k: ("SARIMA", lambda y, h, k=k: sarima_forecast(y, h, k, orders[k])) for k in SARIMA_SPECS}
    out["ETS (Holt-Winters)"] = ("ETS", lambda y, h: ets_forecast(y, h, eid=False))
    out["ETS after Eid correction"] = ("ETS", lambda y, h: ets_forecast(y, h))
    out["ETS after Eid correction, damped trend"] = ("ETS", lambda y, h: ets_forecast(y, h, damped=True))
    for log, prm in PROPHET_GRID:
        name = f"Prophet, {'log' if log else 'multiplicative'}, range {prm['changepoint_range']}, prior {prm['changepoint_prior_scale']}"
        out[name] = ("Prophet", lambda y, h, log=log, prm=prm: prophet_forecast(y, h, log, prm))
    out["Seasonal naive"] = ("Seasonal naive", lambda y, h: seasonal_naive(y, h).to_frame("yhat"))
    return out


# ------------------------------------------------------------------------------------------------- tests and calibration
def metrics(actual: pd.Series, f: pd.DataFrame) -> dict:
    """Accuracy and bias. `bias_pct` < 0 = forecasts too low. `actual` has the same rows as `f`."""
    a, e = actual.values, f.yhat.values - actual.values
    out = {"mape_pct": np.mean(np.abs(e) / a) * 100, "rmse_usd_mn": np.sqrt(np.mean(e ** 2)), "bias_pct": np.mean(e / a) * 100,
           "mean_error_usd_mn": np.mean(e), "too_low": int((e < 0).sum()), "n": len(a)}
    for t, _ in BANDS:
        out[f"coverage{t}_pct"] = (np.mean((a >= f[f"lo{t}"]) & (a <= f[f"hi{t}"])) * 100) if f"lo{t}" in f else np.nan
    return {k: v if isinstance(v, int) else float(v) for k, v in out.items()}


def rolling(y: pd.Series, fn, first="2017-12-01", step: int = 3, h: int = 12) -> pd.DataFrame:
    """Rolling-origin forecasts: one row per origin and month, with the actual value."""
    rows = []
    for o in pd.date_range(first, y.index[-1 - h], freq=f"{step}MS"):
        g = fn(y.loc[:o], h)
        rows.append(g.assign(origin=o, actual=y.loc[g.index].values))
    return pd.concat(rows).rename_axis("month").reset_index()


def band_factors(r: pd.DataFrame) -> dict:
    """Split-conformal factors: error ÷ half-width of the band on the log scale, at the 80% / 95% quantile."""
    out = {}
    for t, c in BANDS:
        up = r.actual > r.yhat
        half = np.where(up, np.log(r[f"hi{t}"] / r.yhat), np.log(r.yhat / r[f"lo{t}"]))
        out[t] = float(np.quantile(np.abs(np.log(r.actual / r.yhat)) / half, c, method="higher"))
    return out


def calibrate(f: pd.DataFrame, k: dict) -> pd.DataFrame:
    """Multiply the log half-widths of both bands by their factor; the 95% band is never inside the 80% band."""
    out = f.copy()
    for t, _ in BANDS:
        out[f"lo{t}"] = f.yhat * (f[f"lo{t}"] / f.yhat) ** k[t]
        out[f"hi{t}"] = f.yhat * (f[f"hi{t}"] / f.yhat) ** k[t]
    out["lo95"], out["hi95"] = out[["lo80", "lo95"]].min(axis=1), out[["hi80", "hi95"]].max(axis=1)
    return out


def run(remit: pd.Series, start: str = "2012-01-01", holdout: int = 24, end: str = "2028-06-01") -> dict:
    """Compare all candidates, pick the best of each family and the preferred model, then forecast to `end`."""
    y = remit.loc[start:].dropna().asfreq("MS")
    tr, te = y.iloc[:-holdout], y.iloc[-holdout:]
    orders = select_orders(tr)
    cand, rows, holds, rolls = candidates(orders), [], {}, {}
    both = Parallel(n_jobs=-1, max_nbytes=None)(delayed(lambda fn: (fn(tr, holdout), rolling(y, fn)))(fn) for _, fn in cand.values())
    for (name, (family, fn)), (holds[name], rolls[name]) in zip(cand.items(), both):
        h, r = metrics(te, holds[name]), metrics(rolls[name].actual, rolls[name])
        row = {"candidate": name, "family": family, **{f"holdout_{k}": v for k, v in h.items()}, **{f"rolling_{k}": v for k, v in r.items()}}
        row["score"] = (h["mape_pct"] + abs(h["bias_pct"]) + r["mape_pct"] + abs(r["bias_pct"])) / 2
        rows.append(row)
    table = pd.DataFrame(rows)
    best = {f: g.sort_values("score").candidate.iloc[0] for f, g in table.groupby("family")}
    table["is_family_best"] = table.candidate.isin(best.values())
    h_out = len(pd.date_range(y.index[-1], end, freq="MS")) - 1
    met, bt, fc, factors = {}, {}, {}, {}
    for f, name in best.items():
        roll, raw = rolls[name], holds[name]
        if "lo80" in raw:
            before = roll[roll.origin + pd.DateOffset(months=12) < te.index[0]]           # windows that end before the hold-out
            raw_cov = {f"coverage{t}_raw_pct": metrics(te, raw)[f"coverage{t}_pct"] for t, _ in BANDS}
            bt[f] = calibrate(raw, band_factors(before))
            factors[f] = band_factors(roll)
        else:
            bt[f], raw_cov = raw, {}
        r = metrics(roll.actual, roll)
        met[f] = {**metrics(te, bt[f]), **raw_cov, **{f"rolling_{k}": r[k] for k in ("mape_pct", "rmse_usd_mn", "bias_pct", "coverage80_pct", "coverage95_pct", "n")},
                  "score": float(table.set_index("candidate").score[name]), "candidate": name}
        if f in ("SARIMA", "Prophet"):
            fc[f] = calibrate(cand[name][1](y, h_out), factors[f])
    preferred = min(met, key=lambda f: met[f]["score"])
    # the step at the start of the forecast: first forecast month against the last known month, old and new SARIMA
    old = cand[FIRST_VERSION][1](y, 1).yhat.iloc[0]
    nxt = future_index(y, 1)[0].month
    past = (y / y.shift(1) - 1)[y.index.month == nxt].iloc[-5:] * 100
    step = {"first_version": float(old / y.iloc[-1] - 1) * 100, "final": float(fc["SARIMA"].yhat.iloc[0] / y.iloc[-1] - 1) * 100,
            "usual": float(past.mean()), "usual_min": float(past.min()), "usual_max": float(past.max())}
    # why the first version was too low: growth of each 12-month block of the hold-out
    base, growth = tr.iloc[-12:].sum(), {}
    for k, f in {"first_version": holds[FIRST_VERSION].yhat, "final": holds[best["SARIMA"]].yhat, "actual": te}.items():
        growth[k] = (float(f.iloc[:12].sum() / base - 1) * 100, float(f.iloc[12:24].sum() / f.iloc[:12].sum() - 1) * 100)
    growth["start_gap"] = float((holds[FIRST_VERSION].yhat.iloc[:6] / holds[best["SARIMA"]].yhat.iloc[:6] - 1).mean() * 100)
    final = fit_sarima(y, best["SARIMA"], orders[best["SARIMA"]])[0]
    return {"orders": orders, "best": best, "table": table, "metrics": met, "preferred": preferred, "factors": factors, "step": step, "growth": growth, "bt": bt, "actual": y,
            "fc": fc, "sarima_model": final, "train_start": y.index[0], "train_end": y.index[-1], "holdout_start": te.index[0],
            "n_origins": int(rolls[best["SARIMA"]].origin.nunique()), "first_origin": rolls[best["SARIMA"]].origin.min()}


def full_order(spec: str, order) -> list[int]:
    """(p,d,q,P,D,Q) of a spec and its (p,q,P,Q)."""
    _, d, D, _ = SARIMA_SPECS[spec]
    return [order[0], d, order[1], order[2], D, order[3]]


def to_fact(o: dict) -> pd.DataFrame:
    """fact_forecast: one row per month × model × run (backtest / forecast), plus the actuals."""
    rows = []
    for run_, d in [("backtest", {k: v for k, v in o["bt"].items() if k != "ETS"}), ("forecast", o["fc"])]:
        for model, f in d.items():
            g = f.copy()
            g["model"], g["run"] = model, run_
            rows.append(g)
    f = pd.concat(rows).rename_axis("month").reset_index()
    f["actual_usd_mn"] = f.month.map(o["actual"])
    act = o["actual"].loc["2018-01-01":].rename("actual_usd_mn").rename_axis("month").reset_index()
    act["model"], act["run"] = "Actual", "actual"
    f = pd.concat([f, act], ignore_index=True)
    f["date_key"] = f.month.dt.year * 100 + f.month.dt.month
    f = f.rename(columns={"yhat": "yhat_usd_mn", "lo80": "lo80_usd_mn", "hi80": "hi80_usd_mn", "lo95": "lo95_usd_mn",
                          "hi95": "hi95_usd_mn"})
    cols = ["date_key", "month", "model", "run", "actual_usd_mn", "yhat_usd_mn", "lo80_usd_mn", "hi80_usd_mn",
            "lo95_usd_mn", "hi95_usd_mn"]
    return f[cols].sort_values(["run", "model", "month"]).reset_index(drop=True)
