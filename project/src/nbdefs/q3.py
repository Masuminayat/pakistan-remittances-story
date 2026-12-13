"""03_q3_seasonality: monthly seasonality and the Ramadan / Eid effect."""
from ..nb import code, md


def cells():
    return [
        md("""
# 03 · Q3: Seasonality and the Ramadan / Eid effect
**Question (proposal Q3):** is there a monthly seasonal pattern in Pakistan's remittances, and do Ramadan,
Eid-ul-Fitr and Eid-ul-Adha raise inflows?

**Method.**
1. **Detrend:** y = 100·ln(remittances) − 100·ln(centred 2×12 moving average) ≈ % deviation from trend.
2. **Month-of-year index** (raw average of y by calendar month) and a **heatmap** year × month that shows the Eid
   months drifting ~11 days earlier every year.
3. **STL** (robust, period 12) to separate trend, seasonal and remainder.
4. **Eid test (regression):** y on 11 calendar-month dummies + the share of the month's days in the **30 days
   before** and the **30 days after** each Eid (X-13 moving-holiday style), Newey–West HAC standard errors (12 lags).
   Because Eid moves through every calendar month over 2005–2026, the month dummies capture the fixed calendar
   pattern and the holiday shares capture Eid. Effect = exp(β/100) − 1 for a month entirely inside the window.
5. **Robustness:** sample starts 2005 / 2010 / 2015 and windows of 15 / 30 days.
Dates are Umm al-Qura (hijridate); Pakistan's moon sighting may differ by ±1 day, immaterial at monthly grain.

**Course link:** time-series components, heatmap calendar view, seasonal small multiples (Lecture 13).
"""),
        code("""
from src import seasonality as S
remit = P("fact_pk_monthly").set_index("month").remit_total_usd_mn.dropna()
START = "2005-01-01"; REG = ("pre_fitr", "pre_adha", "post_fitr", "post_adha")
df = S.design(remit, START)
model = S.fit(df, REG)
eff = S.effects_table(model, REG)
print(f"n = {int(model.nobs)} months ({df.index.min():%b %Y}–{df.index.max():%b %Y}), R² = {model.rsquared:.3f}")
eff.round(3)
"""),
        md("## Chart 1 · Heatmap: the high months move with Eid, not with the calendar"),
        code("""
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
full = S.design(remit, START)
hm = full.assign(year=full.index.year).pivot_table(index="year", columns="month_num", values="y")
dd = P("dim_date").set_index("date")
cmap = LinearSegmentedColormap.from_list("div", [style.DIVERGING["neg"], style.DIVERGING["mid"], style.DIVERGING["pos"]])
lim = np.nanpercentile(np.abs(hm.values), 98)
fig, ax = plt.subplots(figsize=(9.5, 8))
im = ax.imshow(hm.values, cmap=cmap, norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
for i, yr in enumerate(hm.index):
    for j, mo in enumerate(hm.columns):
        d = pd.Timestamp(yr, mo, 1)
        if d in dd.index:
            tag = ("F" if dd.loc[d, "eid_fitr_in_month"] else "") + ("A" if dd.loc[d, "eid_adha_in_month"] else "")
            if tag:
                ax.text(j, i, tag, ha="center", va="center", fontsize=8, fontweight="bold", color=style.INK["primary"])
ax.set_xticks(range(12)); ax.set_xticklabels(pd.date_range("2001-01-01", periods=12, freq="MS").strftime("%b"))
ax.set_yticks(range(len(hm.index))); ax.set_yticklabels(hm.index, fontsize=8); ax.grid(False)
cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.02); cb.set_label("% deviation from 12-month trend")
top_hit, top_years = S.strongest_month_before_eid(full)
C.finish(fig, ax, f"In {top_hit} of {top_years} years the strongest month was the one before an Eid (F = Eid-ul-Fitr, A = Eid-ul-Adha)",
         "Calendar year", C.src("sbp") + " Detrended with a centred 2×12 moving average; Eid dates Umm al-Qura (hijridate).",
         xlabel="Calendar month")
f1 = C.save(fig, "03_q3_heatmap_eid")
"""),
        md("## Chart 2 · Raw month-of-year index"),
        code("""
si = S.seasonal_index(df)
fig, ax = plt.subplots(figsize=(9, 4.2))
mn = pd.date_range("2001-01-01", periods=12, freq="MS").strftime("%b")
ax.bar(mn, si["mean"], color=[style.PAKISTAN if v >= 0 else style.DIVERGING["neg"] for v in si["mean"]], width=0.7,
       yerr=si.ci95, error_kw=dict(ecolor=style.INK["secondary"], lw=1, capsize=3))
ax.axhline(0, color=style.INK["primary"], lw=0.8)
hi, lo = si["mean"].idxmax(), si["mean"].idxmin()
dim = df.index.days_in_month.to_series(index=df.index)
days_eff = ((dim[df.index.month == 2].mean() / dim.mean()) - 1) * 100       # pure day-count effect for February
C.finish(fig, ax, f"On the fixed calendar, {mn[hi-1]} is highest ({si['mean'][hi]:+.1f}%) and {mn[lo-1]} lowest "
         f"({si['mean'][lo]:+.1f}%; its shorter length alone accounts for {days_eff:.1f}%)" if lo == 2 else
         f"On the fixed calendar, {mn[hi-1]} is highest ({si['mean'][hi]:+.1f}%) and {mn[lo-1]} lowest ({si['mean'][lo]:+.1f}%)", "Average deviation from trend, % (±95% CI)",
         C.src("sbp") + f" {df.index.min():%b %Y}–{df.index.max():%b %Y}.", xlabel="Calendar month")
f2 = C.save(fig, "03_q3_month_index")
"""),
        md("## Chart 3 · STL decomposition"),
        code("""
st = S.stl(remit, START)
fig, axs = plt.subplots(4, 1, figsize=(10, 7.5), sharex=True)
for a, (name, s) in zip(axs, [("Observed, 100·ln(US$ mn)", st.observed), ("Trend", st.trend),
                              ("Seasonal (log points ≈ %)", st.seasonal), ("Remainder (log points)", st.resid)]):
    a.plot(s.index, s, color=style.PAKISTAN, lw=1.4); a.set_ylabel(name, fontsize=8)
C.events(axs[3], START, None, fontsize=7)
f_s = max(0, 1 - st.resid.var() / (st.seasonal + st.resid).var())
axs[0].set_title(f"STL: seasonality is moderate (strength {f_s:.2f} on a 0–1 scale) and its peak migrates with Eid", loc="left")
style.source_note(fig, C.src("sbp") + " Robust STL, period 12.")
f3 = C.save(fig, "03_q3_stl")
"""),
        md("## Chart 4 · Eid effects with 95% confidence intervals, across specifications"),
        code("""
rows = []
for start in ["2005-01-01", "2010-01-01", "2015-01-01"]:
    for w in (15, 30):
        m = S.fit(S.design(remit, start, window=w), REG)
        e = S.effects_table(m, REG).reset_index()
        e["spec"] = f"from {start[:4]}, {w}-day window"; rows.append(e)
rob = pd.concat(rows)
labels = {"pre_fitr": "Before Eid-ul-Fitr", "post_fitr": "After Eid-ul-Fitr", "pre_adha": "Before Eid-ul-Adha",
          "post_adha": "After Eid-ul-Adha"}
specs = rob.spec.unique(); main = f"from {START[:4]}, 30-day window"
fig, ax = plt.subplots(figsize=(10, 5.2))
for gi, reg in enumerate(["pre_fitr", "post_fitr", "pre_adha", "post_adha"]):
    for si_, sp in enumerate(specs):
        r = rob[(rob.regressor == reg) & (rob.spec == sp)].iloc[0]
        y = gi * (len(specs) + 1.5) + si_
        col = style.PAKISTAN if sp == main else style.CONTEXT_GREY
        ax.plot([r.effect_low_pct, r.effect_high_pct], [y, y], color=col, lw=2 if sp == main else 1.4)
        ax.plot(r.effect_pct, y, "o", color=col, ms=6 if sp == main else 4)
    ax.text(rob.effect_high_pct.max() + 2, gi * (len(specs) + 1.5) + len(specs) / 2 - 0.5, labels[reg], va="center", fontsize=9)
ax.axvline(0, color=style.INK["primary"], lw=0.8); ax.set_yticks([]); ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.invert_yaxis(); ax.set_xlim(rob.effect_low_pct.min() - 3, rob.effect_high_pct.max() + 22)
pf, po = eff.loc["pre_fitr"], eff.loc["post_fitr"]
C.finish(fig, ax, f"Remittances run {pf.effect_pct:+.0f}% above normal in the month before Eid-ul-Fitr and "
         f"{po.effect_pct:+.0f}% after it; same pattern for Eid-ul-Adha", "",
         C.src("sbp") + " OLS, month dummies, HAC SEs. Blue = main spec (2005+, 30-day window); grey = starts 2005/2010/2015 × 15/30-day windows "
         "(15-day windows give larger per-month effects: the spike is concentrated in the last days before Eid).",
         xlabel="Effect of a month fully inside the window, % (95% CI)")
f4 = C.save(fig, "03_q3_eid_effects")
"""),
        md("## Results → `reports/results.json`"),
        code("""
res = {"sample_start": R(df.index.min(), "date", "SBP"), "sample_end": R(df.index.max(), "date", "SBP"),
       "n_months": R(int(model.nobs), "months", "regression"), "r_squared": R(model.rsquared, "share", "regression"),
       "stl_seasonal_strength": R(f_s, "0–1", "STL (Hyndman strength)"),
       "raw_peak_month": R(mn[hi - 1], "month", "raw index"), "raw_peak_pct": R(si["mean"][hi], "%", "raw index"),
       "raw_trough_month": R(mn[lo - 1], "month", "raw index"), "raw_trough_pct": R(si["mean"][lo], "%", "raw index"),
       "feb_daycount_effect_pct": R(days_eff, "%", "Feb days / average month days − 1")}
for reg in REG:
    r = eff.loc[reg]
    for k in ["effect_pct", "effect_low_pct", "effect_high_pct", "p_value"]:
        res[f"{reg}_{k}"] = R(r[k], "%" if "pct" in k else "p", "OLS + HAC, main spec")
res["robust_pre_fitr_min_pct"] = R(rob[rob.regressor == "pre_fitr"].effect_pct.min(), "%", "6 specs")
res["robust_pre_fitr_max_pct"] = R(rob[rob.regressor == "pre_fitr"].effect_pct.max(), "%", "6 specs")
res["robust_pre_adha_min_pct"] = R(rob[rob.regressor == "pre_adha"].effect_pct.min(), "%", "6 specs")
res["robust_pre_adha_max_pct"] = R(rob[rob.regressor == "pre_adha"].effect_pct.max(), "%", "6 specs")
res["robust_max_p_pre"] = R(rob[rob.regressor.str.startswith("pre")].p_value.max(), "p", "6 specs")
res["strongest_before_eid_years"] = R(top_hit, "years", "strongest month of the year holds at least half of the 30 days before an Eid")
res["strongest_before_eid_of"] = R(top_years, "years", "complete calendar years in the detrended sample")
res["figures"] = R([f1, f2, f3, f4], "paths", "this notebook")
RS.save_section("q3", res); rob.round(3).to_csv(DOCS / "q3_eid_robustness.csv", index=False, lineterminator="\\n")
# tables used by Power BI page 5 (same numbers as the charts above)
from src.common import write_table
sm = full[["y"]].rename(columns={"y": "deviation_pct"}).rename_axis("month").reset_index()
sm.insert(0, "date_key", sm.month.dt.year * 100 + sm.month.dt.month)
write_table(sm.dropna(subset=["deviation_pct"]).reset_index(drop=True), "fact_seasonality_monthly", PROCESSED)
ee = rob[["regressor", "spec", "effect_pct", "effect_low_pct", "effect_high_pct", "p_value"]].copy().reset_index(drop=True)
ee.insert(1, "effect_label", ee.regressor.map(labels)); ee["is_main_spec"] = ee.spec == main
write_table(ee, "analysis_eid_effects", PROCESSED)
pd.Series({k: v["value"] for k, v in res.items()})
"""),
        md("## Answer (Q3), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["q3"].items()}
Markdown(f'''
**Answer.** Yes, but the seasonality follows the **Islamic calendar more than the Gregorian one**. The 30 days
before Eid-ul-Fitr are, in effect, **Ramadan**, so the "pre-Fitr" effect is the Ramadan effect. Holding the calendar
month fixed, a month that lies entirely in the 30 days **before Eid-ul-Fitr** brings {q['pre_fitr_effect_pct']:+.1f}% more
remittances than normal (95% CI {q['pre_fitr_effect_low_pct']:+.1f}% to {q['pre_fitr_effect_high_pct']:+.1f}%,
p = {q['pre_fitr_p_value']:.4f}); before **Eid-ul-Adha** {q['pre_adha_effect_pct']:+.1f}% (CI {q['pre_adha_effect_low_pct']:+.1f}% to
{q['pre_adha_effect_high_pct']:+.1f}%). The 30 days **after** each Eid are lower ({q['post_fitr_effect_pct']:+.1f}% after Fitr,
{q['post_adha_effect_pct']:+.1f}% after Adha), so much of the Eid spike is **timing** (money sent earlier for the festival),
not extra money over the year. Across six specifications the pre-Fitr effect ranges {q['robust_pre_fitr_min_pct']:+.0f}% to
{q['robust_pre_fitr_max_pct']:+.0f}% and the pre-Adha effect {q['robust_pre_adha_min_pct']:+.0f}% to {q['robust_pre_adha_max_pct']:+.0f}%
(largest p = {q['robust_max_p_pre']:.3f}). On the fixed calendar alone, {q['raw_peak_month']} is the highest month and
{q['raw_trough_month']} the lowest (February is short: {q['feb_daycount_effect_pct']:.1f}% from day count alone); the rest
of the calendar ranking mostly reflects where Eid fell in the sample years.

**Caveats.** Association, not proof of motive; the centred moving average is itself slightly affected by the Eid
spikes; 2020 (COVID) and 2022–23 (FX gap) add noise. R² = {q['r_squared']:.2f}: Eid and the calendar explain about
half of the month-to-month deviation from trend.
''')
"""),
    ]
