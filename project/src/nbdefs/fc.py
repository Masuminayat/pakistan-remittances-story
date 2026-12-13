"""08_forecast: SARIMA and Prophet monthly forecasts of remittances with confidence intervals."""
from ..nb import code, md


def cells():
    return [
        md("""
# 08 · Forecast: remittances to June 2028 (SARIMA and Prophet)
**Goal (proposal, layer 2):** forecast monthly workers' remittances with **SARIMA and Prophet**, with confidence
intervals, to the end of FY2027-28.

**Method (`src/forecast.py`).** Training from Jan 2012 (post-GFC regime), log or Box-Cox scale. The models use the calendar-known **Eid
regressors** from Q3 (share of the month's days in the 30 days before/after each Eid), so the ~11-day yearly drift of Eid is built in.

| Family | Variants compared |
|---|---|
| **SARIMA** | two differences on logs (our first version) · the same on a Box-Cox scale · seasonal difference + drift · one difference + **drift** |
| **ETS** | Holt-Winters on logs · after an Eid correction · with a damped trend |
| **Prophet** | log target or multiplicative seasonality, each with four settings of trend flexibility |
| Benchmark | seasonal naive: last year's month × recent growth |

* **Two tests for each variant:** (1) a 24-month hold-out; (2) a rolling origin: forecast 12 months from 32 different starting months since Dec 2017.
* **Measures:** MAPE, RMSE, mean error (**bias**), coverage of the 80% and 95% intervals.
* **Rule, fixed before the results:** lowest *score* = mean over the two tests of MAPE + |bias|. A model that is always too low pays twice.
* **SARIMA orders:** AIC on the data before the hold-out, stationary and invertible models only, so that all AIC values use the same months.
* **Intervals are calibrated:** every model's band was too narrow in the rolling test. The widths are multiplied by the factor that would have
  covered 80% (95%) of the rolling errors. For the hold-out the factor uses only windows that end before it.
* **Final:** refit on all data to Oct 2026; forecast Nov 2026–Jun 2028.

**Limits of the comparison.** The hold-out helps to choose, so its error is a little optimistic. Only 24 months with one common starting point are not
independent tests; the rolling test is the stronger evidence for typical errors, and it includes COVID-19 and the 2022–23 crisis.

**Course link:** time-series forecasting display: actual vs projected clearly separated, uncertainty as bands (Lecture 13).
"""),
        code("""
from src import forecast as FC
from src.common import write_table
remit = P("fact_pk_monthly").set_index("month").remit_total_usd_mn.dropna()
o = FC.run(remit)
met = pd.DataFrame(o["metrics"]).T
best = o["preferred"]; ORDER = FC.full_order(o["best"]["SARIMA"], o["orders"][o["best"]["SARIMA"]])
print("SARIMA:", o["best"]["SARIMA"], ORDER, "| Prophet:", o["best"]["Prophet"], "| ETS:", o["best"]["ETS"])
tab = o["table"].sort_values("score")
tab[["candidate", "holdout_mape_pct", "holdout_bias_pct", "holdout_rmse_usd_mn", "holdout_too_low", "holdout_coverage80_pct", "holdout_coverage95_pct",
     "rolling_mape_pct", "rolling_bias_pct", "rolling_rmse_usd_mn", "rolling_coverage80_pct", "rolling_coverage95_pct", "score"]].round(1)
"""),
        md("## Chart 1 · All candidates: error and bias in both tests"),
        code("""
MCOL = {"SARIMA": style.COUNTRY_COLORS["PEER_COMPOSITE"], "Prophet": style.COUNTRY_COLORS["LKA"], "ETS": style.COUNTRY_COLORS["BGD"], "Seasonal naive": style.CONTEXT_GREY}
t = tab[::-1].reset_index(drop=True)
fig, axs = plt.subplots(1, 2, figsize=(13, 6), sharey=True)
for a, m_, lab_ in zip(axs, ["mape_pct", "bias_pct"], ["Average error (MAPE), %", "Bias (mean % error): below 0 = forecasts too low"]):
    for i, r_ in t.iterrows():
        a.plot([r_[f"holdout_{m_}"], r_[f"rolling_{m_}"]], [i, i], color=style.INK["grid"], lw=2, zorder=1)
        a.scatter(r_[f"holdout_{m_}"], i, color=MCOL[r_.family], s=48, zorder=3)
        a.scatter(r_[f"rolling_{m_}"], i, facecolor="white", edgecolor=MCOL[r_.family], s=48, lw=1.8, zorder=2)
    a.set_xlabel(lab_); a.grid(axis="x", visible=True); a.grid(axis="y", visible=False)
axs[1].axvline(0, color=style.INK["primary"], lw=0.8); axs[0].set_xlim(0, None)
axs[0].set_yticks(range(len(t))); axs[0].set_yticklabels([("● " if r_.is_family_best else "") + r_.candidate for _, r_ in t.iterrows()], fontsize=8)
a0 = axs[0]; a0.scatter([], [], color=style.INK["secondary"], s=48, label="24-month hold-out"); a0.scatter([], [], facecolor="white", edgecolor=style.INK["secondary"], s=48, lw=1.8, label=f"rolling, {o['n_origins']} starts")
a0.legend(fontsize=8, loc="upper right")
fv = tab.set_index("candidate").loc[FC.FIRST_VERSION]
fig.suptitle(f"{o['best'][best]} has the smallest error and bias together; our first version was too low in {int(fv.holdout_too_low)} of {int(fv.holdout_n)} test months",
             x=0.01, ha="left", fontweight="bold", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.94))
style.source_note(fig, C.src("sbp") + " Sorted by score = mean over both tests of MAPE + |bias|. ● before the name = best of its family.")
f4 = C.save(fig, "08_forecast_candidates")
"""),
        md("## Chart 2 · Back-test on the last 24 months (best of each family)"),
        code("""
fig, ax = plt.subplots(figsize=(10.5, 4.6))
act = o["actual"].loc[o["holdout_start"] - pd.DateOffset(months=24):]
ax.plot(act.index, act, color=style.PAKISTAN, lw=2.4, label="Actual")
for k, b in o["bt"].items():
    ax.plot(b.index, b.yhat, color=MCOL[k], lw=2 if k == best else 1.4, ls="--" if k != "Seasonal naive" else ":",
            label=f"{k} (MAPE {met.loc[k, 'mape_pct']:.1f}%, bias {met.loc[k, 'bias_pct']:+.1f}%)")
    if k == best: ax.fill_between(b.index, b.lo80, b.hi80, color=MCOL[k], alpha=0.15, lw=0)
ax.axvline(o["holdout_start"], color=style.INK["axis"], lw=0.8, ls="--")
ax.text(o["holdout_start"], 0.97, " hold-out", transform=ax.get_xaxis_transform(), va="top", fontsize=8, color=style.INK["secondary"])
ax.legend(fontsize=8.5, loc="upper left"); C.year_axis(ax, 1)
C.finish(fig, ax, f"{best} tracked the last 24 months best (MAPE {met.loc[best, 'mape_pct']:.1f}% vs {met.loc['Seasonal naive', 'mape_pct']:.1f}% "
         f"for the naive benchmark); it was too low in {int(met.loc[best, 'too_low'])} of {int(met.loc[best, 'n'])} months",
         "Workers' remittances, US$ mn", C.src("sbp") + f" Band = calibrated 80% interval of {best}; models fitted only on data before the hold-out.")
f1 = C.save(fig, "08_forecast_backtest")
"""),
        md("## Chart 3 · Forecast to June 2028 (one panel per model)"),
        code("""
hist = o["actual"].loc["2022-01-01":]
fig, axs = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True)
for a, k in zip(axs, ["SARIMA", "Prophet"]):
    f = o["fc"][k]
    a.plot(hist.index, hist, color=style.PAKISTAN, lw=2.2, label="Actual")
    a.fill_between(f.index, f.lo95, f.hi95, color=MCOL[k], alpha=0.15, lw=0, label="95% interval")
    a.fill_between(f.index, f.lo80, f.hi80, color=MCOL[k], alpha=0.3, lw=0, label="80% interval")
    a.plot(f.index, f.yhat, color=MCOL[k], lw=2, ls="--", label=f"{k} forecast")
    a.axvspan(f.index[0], f.index[-1], color=style.INK["grid"], alpha=0.35, lw=0, zorder=0)
    a.text(f.index[0], 0.97, " forecast", transform=a.get_xaxis_transform(), va="top", fontsize=8, color=style.INK["secondary"])
    a.set_title(f"{k}" + (" (preferred: lowest error and bias)" if k == best else ""), loc="left", fontsize=10)
    a.legend(fontsize=8, loc="upper left"); C.year_axis(a, 1)
axs[0].set_ylabel("Workers' remittances, US$ mn")
dd = P("dim_date").set_index("date")
def fy_total(k, fy):
    months = dd[dd.fy_end_year == fy].index
    act_ = o["actual"].reindex(months).dropna(); fc_ = o["fc"][k].yhat.reindex(months).dropna()
    return act_.sum() + fc_.sum(), len(act_), len(fc_)
fy27 = {k: fy_total(k, 2027) for k in ["SARIMA", "Prophet"]}; fy28 = {k: fy_total(k, 2028) for k in ["SARIMA", "Prophet"]}
fy26 = o["actual"].reindex(dd[dd.fy_end_year == 2026].index).sum()
fig.suptitle(f"{best} projects FY2026-27 at US$ {fy27[best][0]/1000:.1f} bn and FY2027-28 at US$ {fy28[best][0]/1000:.1f} bn "
             f"(FY2025-26 actual: {fy26/1000:.1f} bn)", x=0.01, ha="left", fontweight="bold", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.93))
style.source_note(fig, C.src("sbp") + " Forecasts by this project (not official). FY2026-27 = 4 actual months (Jul–Oct 2026) + 8 forecast "
                  "months. Shaded = forecast period; bands = 80% / 95% intervals.")
f2 = C.save(fig, "08_forecast_fan")
"""),
        md("## Chart 4 · Back-test accuracy"),
        code("""
fig, ax = plt.subplots(figsize=(8, 3.4))
m_ = met.sort_values("mape_pct")
ax.barh(m_.index, m_.mape_pct, color=[MCOL[k] for k in m_.index], height=0.6)
for i, v in enumerate(m_.mape_pct): ax.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=9)
ax.invert_yaxis(); ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True); ax.set_xlim(0, m_.mape_pct.max() * 1.2)
beat = [k for k in m_.index if m_.mape_pct[k] < m_.mape_pct["Seasonal naive"]]
C.finish(fig, ax, f"{m_.index[0]} has the lowest error; {len(beat)} of {len(m_) - 1} model families beat the naive benchmark", "",
         C.src("sbp") + f" Hold-out {o['holdout_start']:%b %Y}–{o['train_end']:%b %Y} (24 months); best variant of each family.",
         xlabel="Mean absolute percentage error, %")
f3 = C.save(fig, "08_forecast_accuracy")
"""),
        md("## Export `fact_forecast` and results"),
        code("""
ff = FC.to_fact(o); write_table(ff, "fact_forecast", PROCESSED)
write_table(met.drop(columns="candidate").astype(float).join(met.candidate).rename_axis("model").reset_index().assign(is_preferred=lambda d: d.model == best),
            "analysis_forecast_accuracy", PROCESSED)
write_table(o["table"], "analysis_forecast_candidates", PROCESSED)
res = {"train_start": R(o["train_start"], "date", "SBP"), "train_end": R(o["train_end"], "date", "SBP"),
       "holdout_start": R(o["holdout_start"], "date", "24-month hold-out"),
       "sarima_order": R(ORDER, "(p,d,q,P,D,Q)", "AIC grid, s = 12"), "sarima_variant": R(o["best"]["SARIMA"], "variant", "lowest score in its family"),
       "prophet_variant": R(o["best"]["Prophet"], "variant", "lowest score in its family"), "ets_variant": R(o["best"]["ETS"], "variant", "lowest score in its family"),
       "n_candidates": R(len(o["table"]), "models", "all variants and the benchmark"), "n_rolling_origins": R(o["n_origins"], "origins", "every 3 months, 12 months ahead"),
       "first_rolling_origin": R(o["first_origin"], "date", "rolling test"),
       "first_version_mape_pct": R(fv.holdout_mape_pct, "%", "hold-out"), "first_version_bias_pct": R(fv.holdout_bias_pct, "%", "hold-out, mean % error"),
       "first_version_too_low": R(int(fv.holdout_too_low), "months of 24", "hold-out"), "first_version_rolling_mape_pct": R(fv.rolling_mape_pct, "%", "rolling test"),
       "first_version_start_gap_pct": R(o["growth"]["start_gap"], "%", "first version vs final model, first 6 hold-out months"),
       **{f"growth_y{i + 1}_{k}_pct": R(o["growth"][k][i], "%", "hold-out, 12-month blocks") for k in ("first_version", "final", "actual") for i in (0, 1)},
       "step_first_version_pct": R(o["step"]["first_version"], "%", "first forecast month vs last actual month"), "step_final_pct": R(o["step"]["final"], "%", "first forecast month vs last actual month"),
       "step_usual_pct": R(o["step"]["usual"], "%", "mean change between these two months, last 5 years"), "step_usual_min_pct": R(o["step"]["usual_min"], "%", "last 5 years"),
       "step_usual_max_pct": R(o["step"]["usual_max"], "%", "last 5 years"),
       "preferred_model": R(best, "model", "lowest MAPE + |bias| over both tests"),
       "fy2026_actual_usd_mn": R(fy26, "US$ mn", "SBP FY2025-26")}
for k in met.index:
    kk = k.lower().replace(" ", "_")
    res[f"{kk}_mape_pct"] = R(met.loc[k, "mape_pct"], "%", "24-month hold-out")
    res[f"{kk}_rmse_usd_mn"] = R(met.loc[k, "rmse_usd_mn"], "US$ mn", "24-month hold-out")
    res[f"{kk}_bias_pct"] = R(met.loc[k, "bias_pct"], "%", "hold-out, mean % error; negative = too low")
    res[f"{kk}_too_low"] = R(int(met.loc[k, "too_low"]), "months of 24", "hold-out months with a forecast below the actual value")
    res[f"{kk}_rolling_mape_pct"] = R(met.loc[k, "rolling_mape_pct"], "%", "rolling test")
    res[f"{kk}_rolling_bias_pct"] = R(met.loc[k, "rolling_bias_pct"], "%", "rolling test"); res[f"{kk}_score"] = R(met.loc[k, "score"], "points", "MAPE + |bias|, mean of both tests")
    if k != "Seasonal naive":
        for c in ("80", "95"):
            res[f"{kk}_coverage{c}_pct"] = R(met.loc[k, f"coverage{c}_pct"], "%", f"hold-out months inside the calibrated {c}% band")
            res[f"{kk}_coverage{c}_raw_pct"] = R(met.loc[k, f"coverage{c}_raw_pct"], "%", f"hold-out months inside the model's own {c}% band")
            res[f"{kk}_rolling_coverage{c}_pct"] = R(met.loc[k, f"rolling_coverage{c}_pct"], "%", f"rolling test, model's own {c}% band")
            res[f"{kk}_band_factor{c}"] = R(o["factors"][k][c], "×", "width factor for the final forecast")
    if k in o["fc"]:
        res[f"{kk}_fy2027_usd_mn"] = R(fy27[k][0], "US$ mn", f"{fy27[k][1]} actual + {fy27[k][2]} forecast months")
        res[f"{kk}_fy2028_usd_mn"] = R(fy28[k][0], "US$ mn", f"{fy28[k][2]} forecast months")
        f = o["fc"][k]
        res[f"{kk}_jun2028_yhat_usd_mn"] = R(f.yhat.iloc[-1], "US$ mn", "point forecast")
        res[f"{kk}_jun2028_lo95_usd_mn"] = R(f.lo95.iloc[-1], "US$ mn", "95% interval"); res[f"{kk}_jun2028_hi95_usd_mn"] = R(f.hi95.iloc[-1], "US$ mn", "95% interval")
res["forecast_end"] = R(o["fc"]["SARIMA"].index[-1], "date", "end of dim_date")
res["figures"] = R([f1, f2, f3, f4], "paths", "this notebook")
RS.save_section("forecast", res); pd.Series({k: v["value"] for k, v in res.items()})
"""),
        md("## Answer, generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["forecast"].items()}
Markdown(f'''
**Answer.** We compared {q["n_candidates"]} models on a 24-month hold-out ({pd.Timestamp(q["holdout_start"]):%b %Y}–{pd.Timestamp(q["train_end"]):%b %Y}) and
on {q["n_rolling_origins"]} rolling starts. The preferred model is **{q["preferred_model"]}** ({q[q["preferred_model"].lower() + "_variant"]}, order {tuple(q["sarima_order"])}): MAPE
**{q["sarima_mape_pct"]:.1f}%** and bias {q["sarima_bias_pct"]:+.1f}% in the hold-out. Best Prophet: {q["prophet_mape_pct"]:.1f}% ({q["prophet_bias_pct"]:+.1f}%), best ETS:
{q["ets_mape_pct"]:.1f}% ({q["ets_bias_pct"]:+.1f}%), naive benchmark: {q["seasonal_naive_mape_pct"]:.1f}% ({q["seasonal_naive_bias_pct"]:+.1f}%).
In the rolling test, which includes COVID-19 and the 2022–23 crisis, a typical error is larger: SARIMA {q["sarima_rolling_mape_pct"]:.1f}%, Prophet
{q["prophet_rolling_mape_pct"]:.1f}%, ETS {q["ets_rolling_mape_pct"]:.1f}%. There the SARIMA variants are close to each other (first version: {q["first_version_rolling_mape_pct"]:.1f}%), so
the hold-out and its bias decide between them.

**Why the first version was too low.** It was below the actual value in {q["first_version_too_low"]} of 24 months (bias {q["first_version_bias_pct"]:+.1f}%). It took two differences and had no
growth term of its own, and it used one average monthly pattern for all years. After the jump of spring 2024 it started {abs(q["first_version_start_gap_pct"]):.0f}% below the
final model, and then grew too slowly ({q["growth_y1_first_version_pct"]:.0f}% and {q["growth_y2_first_version_pct"]:.0f}% in the two years; actual {q["growth_y1_actual_pct"]:.0f}% and
{q["growth_y2_actual_pct"]:.0f}%; final model {q["growth_y1_final_pct"]:.0f}% and {q["growth_y2_final_pct"]:.0f}%). The same cause made the line step down at the start of the forecast:
{q["step_first_version_pct"]:.1f}% against {q["step_final_pct"]:.1f}% now. A drop in this month is normal: in the last five years it was {abs(q["step_usual_max_pct"]):.1f}% to {abs(q["step_usual_min_pct"]):.1f}%.

**Intervals.** The models' own 80% bands held only {q["sarima_rolling_coverage80_pct"]:.0f}% (SARIMA) and {q["prophet_rolling_coverage80_pct"]:.0f}% (Prophet) of the rolling months, so we
widened them by a factor of {q["sarima_band_factor80"]:.1f} and {q["prophet_band_factor80"]:.1f}. With this correction they hold {q["sarima_coverage80_pct"]:.0f}% and {q["prophet_coverage80_pct"]:.0f}% of the hold-out months:
wide for a calm period, but honest about crises.

**Forecast.** SARIMA projects **FY2026-27 at US$ {q["sarima_fy2027_usd_mn"]/1000:.1f} bn** (Prophet {q["prophet_fy2027_usd_mn"]/1000:.1f} bn) and
**FY2027-28 at US$ {q["sarima_fy2028_usd_mn"]/1000:.1f} bn** (Prophet {q["prophet_fy2028_usd_mn"]/1000:.1f} bn), vs
{q["fy2026_actual_usd_mn"]/1000:.1f} bn actual in FY2025-26. For Jun 2028 SARIMA's 95% interval is
US$ {q["sarima_jun2028_lo95_usd_mn"]:,.0f}–{q["sarima_jun2028_hi95_usd_mn"]:,.0f} mn.

**Caveats.** The hold-out helped to choose the model, so its error is slightly optimistic. FY totals are sums of monthly medians
(intervals are not additive across months). The forecast assumes that the average growth since 2012 continues and that no new exchange-rate gap or policy
shock occurs. These are project forecasts, not official projections.
''')
"""),
    ]
