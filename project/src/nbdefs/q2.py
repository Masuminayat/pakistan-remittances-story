"""02_q2_corridors: which host countries dominate, and how has concentration shifted?"""
from ..nb import code, md


def cells():
    return [
        md("""
# 02 · Q2: Host corridors and concentration
**Question (proposal Q2):** which host-country corridors supply Pakistan's remittances (SBP monthly data), and how
has their concentration shifted over time?

**Method.** Only the SBP *top-level* corridors are used (they sum exactly to the cash total, tested every month), so
nothing is double counted. Shares by fiscal year; concentration as the **top-3 share** and the
**Herfindahl–Hirschman index** HHI = Σ shareᵢ² (shares in %, 0–10,000; < 1,500 unconcentrated, 1,500–2,500 moderate,
> 2,500 high, the usual competition-policy reading). Two structural breaks are marked: **Jul 2018** (Malaysia, South
Africa and South Korea split out of "Other countries") and **Jul 2019** (corridors assigned by *country of remitter*
instead of country of the remitting bank/exchange company).

**Course link:** part-to-whole over time (stacked area, Lecture 13), small multiples instead of dual axes (Lecture 12),
aggregation as data reduction (Lecture 5).
"""),
        code("""
fr = P("fact_remit_fy").merge(P("dim_fy")[["fy_end_year", "fy_label"]])
top = fr[fr.is_top_level & fr.is_complete_fy].copy()
named = style.CORRIDOR_ORDER
top["corr7"] = top.corridor.where(top.corridor.isin(named), "All other corridors")
sh = top.pivot_table(index="fy_end_year", columns="corr7", values="share_of_cash_pct", aggfunc="sum").fillna(0)
sh = sh[[c for c in named if c in sh.columns] + ["All other corridors"]]
usd = top.pivot_table(index="fy_end_year", columns="corridor", values="value_usd_mn", aggfunc="sum")
conc = P("fact_remit_concentration_fy").merge(P("dim_fy")[["fy_end_year", "fy_label"]])
conc = conc[conc.is_complete_fy].set_index("fy_end_year")
lab = P("dim_fy").set_index("fy_end_year").fy_label
last = int(sh.index.max()); base = 2001
sh.loc[[base, 2011, 2019, last]].round(1)
"""),
        md("## Chart 1 · Largest corridors in the latest fiscal year"),
        code("""
latest = top[top.fy_end_year == last].sort_values("value_usd_mn")
fig, ax = plt.subplots(figsize=(9, 5.2))
cols = [style.CORRIDOR_COLORS.get(c, style.OTHER_GREY) for c in latest.corridor]
ax.barh(latest.corridor, latest.value_usd_mn / 1000, color=cols, height=0.7)
for y, (v, s) in enumerate(zip(latest.value_usd_mn, latest.share_of_cash_pct)):
    ax.text(v / 1000 + 0.15, y, f"{v/1000:.1f} bn  ({s:.1f}%)", va="center", fontsize=8)
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.set_xlim(0, latest.value_usd_mn.max() / 1000 * 1.25)
t3 = latest.nlargest(3, "value_usd_mn")
C.finish(fig, ax, f"{lab[last]}: {', '.join(t3.corridor)} supplied {t3.share_of_cash_pct.sum():.0f}% of remittances",
         "", C.src("sbp") + f" Top-level SBP corridors, {lab[last]}.", xlabel="Workers' remittances, US$ billion (share of total)")
f1 = C.save(fig, "02_q2_corridor_ranking")
"""),
        md("## Chart 2 · Shares over time (100% stacked area)"),
        code("""
s = sh.loc[base:]
fig, ax = plt.subplots(figsize=(10.5, 5.2))
colors = [style.CORRIDOR_COLORS.get(c, style.OTHER_GREY) for c in s.columns]
ax.stackplot(s.index, s.T.values, colors=colors, edgecolor="white", linewidth=0.6)
cum = s.cumsum(axis=1)
for c in s.columns:
    mid = cum[c].iloc[-1] - s[c].iloc[-1] / 2
    if s[c].iloc[-1] > 2.5:
        ax.text(last + 0.35, mid, f"{c} {s[c].iloc[-1]:.0f}%", va="center", fontsize=8)
ax.set_xlim(base, last + 4.2); ax.set_ylim(0, 100); ax.grid(False)
xt = list(range(base, last + 1, 3)); ax.set_xticks(xt); ax.set_xticklabels([lab[y] for y in xt], rotation=45, ha="right", fontsize=8)
for x, t in [(2019, "Jul 2018: 3 corridors split out"), (2020, "Jul 2019: country-of-remitter basis")]:
    ax.axvline(x, color=style.INK["primary"], lw=0.8, ls="--")
    ax.text(x, 3, t + " ", rotation=90, ha="right", va="bottom", fontsize=7.5, color=style.INK["primary"],
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
eu_d = (s.loc[last, ["UK", "EU"]].sum() - s.loc[base, ["UK", "EU"]].sum())
gulf_d = (s.loc[last, ["Saudi Arabia", "UAE", "Other GCC"]].sum() - s.loc[base, ["Saudi Arabia", "UAE", "Other GCC"]].sum())
g_up = (s.iloc[-1] - s.loc[base]).drop("All other corridors").idxmax()
g_dn = (s.iloc[-1] - s.loc[base]).drop("All other corridors").idxmin()
C.finish(fig, ax, f"Europe (UK + EU) gained {eu_d:+.0f} pp of share since {lab[base]}; the Gulf (Saudi, UAE, Other GCC) "
         f"{gulf_d:+.0f} pp", "Share of total remittances, %", C.src("sbp") +
         " 'All other' = remaining top-level corridors incl. 'Other countries'.", xlabel="Pakistan fiscal year")
f2 = C.save(fig, "02_q2_shares_area")
"""),
        md("## Chart 3 · Concentration since FY1972-73: top-3 share and HHI (two panels, one scale each)"),
        code("""
cc = conc.loc[1973:]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10.5, 6.4), sharex=True)
a1.plot(cc.index, cc.top3_share_pct, color=style.PAKISTAN, lw=2.2)
a2.plot(cc.index, cc.hhi, color=style.PAKISTAN, lw=2.2)
for b in (1500, 2500):
    a2.axhline(b, color=style.INK["axis"], lw=0.8, ls=":")
a2.text(2003, 1500, " 1,500: moderately concentrated", fontsize=7.5, va="bottom", color=style.INK["secondary"])
a2.text(2003, 2500, " 2,500: highly concentrated", fontsize=7.5, va="bottom", color=style.INK["secondary"])
pk_h = cc.hhi.idxmax()
a2.annotate(f"peak {cc.hhi[pk_h]:,.0f} ({lab[pk_h]}, Saudi Arabia {cc.top_corridor_share_pct[pk_h]:.0f}%)",
            (pk_h, cc.hhi[pk_h]), xytext=(10, -4), textcoords="offset points", fontsize=8)
for a in (a1, a2):
    C.year_events(a, [(2019, "Jul 2018 split"), (2020, "Jul 2019 basis")], y=0.97, fontsize=7)
a1.set_ylabel("Top-3 share, %"); a2.set_ylabel("HHI (0–10,000)")
xt = list(range(1973, last + 1, 4)); a2.set_xticks(xt); a2.set_xticklabels([lab[y] for y in xt], rotation=45, ha="right", fontsize=8)
a1.set_title(f"Concentration fell from HHI {cc.hhi[pk_h]:,.0f} ({lab[pk_h]}) to {cc.hhi[last]:,.0f} ({lab[last]}): "
             f"top-3 share {cc.top3_share_pct[pk_h]:.0f}% → {cc.top3_share_pct[last]:.0f}%", loc="left")
style.source_note(fig, C.src("sbp") + " Top-level corridors; HHI = Σ share² (shares in %).")
f3 = C.save(fig, "02_q2_concentration")
"""),
        md("## Chart 4 · Who gained and who lost share (dumbbell)"),
        code("""
d = pd.DataFrame({"base": sh.loc[base], "last": sh.loc[last]}).drop(["All other corridors", "Malaysia"]).sort_values("last")
chg = (d["last"] - d.base).sort_values()
gain_txt = ", ".join(f"{c} {v:+.0f}" for c, v in chg[chg > 1].sort_values(ascending=False).items())
loss_txt = ", ".join(f"{c} {v:+.0f}" for c, v in chg[chg < -1].items())
fig, ax = plt.subplots(figsize=(9, 4.8))
for i, (c, r) in enumerate(d.iterrows()):
    ax.plot([r.base, r["last"]], [i, i], color=style.INK["axis"], lw=2, zorder=1)
    ax.scatter(r.base, i, s=55, color="white", edgecolor=style.CORRIDOR_COLORS[c], lw=2, zorder=2)
    ax.scatter(r["last"], i, s=60, color=style.CORRIDOR_COLORS[c], zorder=3)
    ax.text(max(r.base, r["last"]) + 0.8, i, f"{r.base:.1f}% → {r['last']:.1f}%", va="center", fontsize=8)
ax.set_yticks(range(len(d))); ax.set_yticklabels(d.index); ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
ax.set_xlim(0, d.values.max() * 1.3)
ax.text(0.99, 0.03, f"○ {lab[base]}   ● {lab[last]}", transform=ax.transAxes, ha="right", fontsize=8.5)
C.finish(fig, ax, f"Share gains (pp): {gain_txt}; losses: {loss_txt}", "",
         C.src("sbp") + f" {lab[base]} (○) vs {lab[last]} (●). Malaysia omitted (reported separately only from Jul 2018).", xlabel="Share of total remittances, %")
f4 = C.save(fig, "02_q2_share_dumbbell")
"""),
        md("## Results → `reports/results.json`"),
        code("""
res = {"latest_fy_label": R(lab[last], "label", "SBP"), "base_fy_label": R(lab[base], "label", "SBP")}
for i, r in enumerate(latest.sort_values("value_usd_mn", ascending=False).head(5).itertuples(), 1):
    res[f"rank{i}_corridor"] = R(r.corridor, "name", "SBP top-level corridors, latest FY")
    res[f"rank{i}_usd_mn"] = R(r.value_usd_mn, "US$ mn", "SBP"); res[f"rank{i}_share_pct"] = R(r.share_of_cash_pct, "%", "SBP")
for c in named:
    res[f"share_{c.replace(' ', '_').lower()}_base_pct"] = R(sh.loc[base, c], "%", f"SBP {lab[base]}")
    res[f"share_{c.replace(' ', '_').lower()}_latest_pct"] = R(sh.loc[last, c], "%", f"SBP {lab[last]}")
res.update({
  "top3_latest_pct": R(conc.top3_share_pct[last], "%", "fact_remit_concentration_fy"),
  "top3_base_pct": R(conc.top3_share_pct[base], "%", "fact_remit_concentration_fy"),
  "hhi_latest": R(conc.hhi[last], "index 0–10,000", "fact_remit_concentration_fy"),
  "hhi_base": R(conc.hhi[base], "index 0–10,000", "fact_remit_concentration_fy"),
  "hhi_peak": R(cc.hhi.max(), "index", "since FY1972-73"), "hhi_peak_fy": R(lab[pk_h], "label", "SBP"),
  "hhi_min": R(cc.hhi.min(), "index", "since FY1972-73"), "hhi_min_fy": R(lab[cc.hhi.idxmin()], "label", "SBP"),
  "top_corridor_latest": R(conc.top_corridor[last], "name", "SBP"),
  "biggest_share_gainer": R(g_up, "name", f"{lab[base]} → {lab[last]}"),
  "biggest_share_loser": R(g_dn, "name", f"{lab[base]} → {lab[last]}"),
  "gcc_share_latest_pct": R(sh.loc[last, ["Saudi Arabia", "UAE", "Other GCC"]].sum(), "%", "SBP: Saudi + UAE + Other GCC"),
  "gcc_share_base_pct": R(sh.loc[base, ["Saudi Arabia", "UAE", "Other GCC"]].sum(), "%", "SBP"),
  "europe_share_change_pp": R(eu_d, "pp", f"SBP UK + EU, {lab[base]} → {lab[last]}"),
  "gulf_share_change_pp": R(gulf_d, "pp", f"SBP Saudi + UAE + Other GCC, {lab[base]} → {lab[last]}"),
  "figures": R([f1, f2, f3, f4], "paths", "this notebook"),
})
RS.save_section("q2", res); pd.Series({k: v["value"] for k, v in res.items()})
"""),
        md("## Answer (Q2), generated from the numbers above"),
        code("""
from IPython.display import Markdown
q = {k: v["value"] for k, v in RS.load()["q2"].items()}
Markdown(f'''
**Answer.** In {q['latest_fy_label']} the largest corridors were **{q['rank1_corridor']}** (US$ {q['rank1_usd_mn']/1000:.1f} bn,
{q['rank1_share_pct']:.1f}%), **{q['rank2_corridor']}** ({q['rank2_share_pct']:.1f}%) and **{q['rank3_corridor']}**
({q['rank3_share_pct']:.1f}%); together the top three supplied {q['top3_latest_pct']:.0f}%. The Gulf (Saudi Arabia + UAE +
Other GCC) supplied {q['gcc_share_latest_pct']:.0f}% (vs {q['gcc_share_base_pct']:.0f}% in {q['base_fy_label']}). Between
{q['base_fy_label']} and {q['latest_fy_label']} the biggest share gain was **{q['biggest_share_gainer']}** and the biggest loss
**{q['biggest_share_loser']}**. Concentration is far lower than in the 1970s–80s Gulf boom: HHI peaked at {q['hhi_peak']:,.0f}
in {q['hhi_peak_fy']} and is {q['hhi_latest']:,.0f} now ("moderately concentrated" band starts at 1,500).

**Caveats.** (1) The Jul 2018 split of three corridors out of "Other countries" mechanically lowers HHI slightly.
(2) From Jul 2019 SBP assigns flows by country of the remitter, not of the sending institution; flows routed via
UAE exchange houses before then may have been booked to the UAE, so pre/post-2019 UAE and USA shares are not fully
comparable. (3) "Other countries" is one corridor in the HHI even though it pools many hosts.
''')
"""),
    ]
