"""Builds cfo_memo.pdf (1 page) and report.pdf from the CSV outputs."""
import pandas as pd, re, html, textwrap
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph as P, Spacer, Table, PageBreak, Preformatted

st = getSampleStyleSheet()
st["BodyText"].fontSize = 10.5; st["BodyText"].leading = 13.5
st["Code"].fontSize = 7.5; st["Code"].leading = 9
B = lambda t: P(t, st["BodyText"]); H = lambda t: P(t, st["Heading2"]); H3 = lambda t: P(t, st["Heading3"])
def T(rows, widths=None, size=8.5):
    cell = st["BodyText"].clone("c", fontSize=size, leading=size+2)
    t = Table([[P(str(v), cell) for v in r] for r in rows], colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle([("GRID", (0,0), (-1,-1), .4, colors.grey), ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e8ecf5")),
                ("VALIGN", (0,0), (-1,-1), "TOP")])
    return t
def doc(name, story):
    SimpleDocTemplate(name, pagesize=A4, leftMargin=45, rightMargin=45, topMargin=40, bottomMargin=40, title=name).build(story)

sc = pd.read_csv("scenarios.csv")
def total(window, cities):   # 8-week profit at the Rs 25 fee, 4 night stores per city, 56 nights
    x = sc[(sc.window == window) & sc.policy.str.startswith("Rs 25") & sc.city.isin(cities)]
    return x.profit_per_store_night.sum()*4*56/1e5
ALL = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]; KEEP = ALL[:2]

memo = [P("To: CFO, Zippto. Night delivery, weeks 9-16 (28 Sep - 22 Nov 2026)", st["Heading3"]),
 H("Decision: nights lose money as run today. End free delivery, pause Gurugram and Hyderabad, keep Bengaluru and Mumbai on an 8-week test."),
 B("Night orders lost <b>Rs 21.52 each (Rs 6.3 lakh in 8 weeks)</b>. Day orders earned Rs 97.17 each. Before the Rs 2,300 store-night cost, a night order earns Rs 48.71."),
 H3("Evidence"),
 B("<b>1. Volume per store is too low in two cities.</b> At the Rs 25 night fee a store needs about 37 orders a night to break even. Free-delivery-off demand is about 42 in Bengaluru, 36 in Mumbai and 21 in Gurugram and Hyderabad. Actual margin per night order: Bengaluru -Rs 1.77, Mumbai -Rs 9.41, Gurugram -Rs 50.65, Hyderabad -Rs 52.14."),
 B("<b>2. Free delivery does not pay.</b> It raised night orders per user by 14.9% (95% CI 10.0 to 19.7) but cut contribution per night order from Rs 62 to Rs 37. Night contribution per user, before store cost, fell 31% (CI 28 to 34)."),
 B("<b>3. The lift fades, and we see no daytime habit.</b> The order lift was 37% in week 9 and 0% in week 16 (-7% to +7%). Day orders per user moved +1.0% (CI -0.8 to +2.7), which is not distinguishable from zero."),
 H3("Plan"),
 B(f"(a) Charge Rs 25 for all night orders now. (b) Pause nights in Gurugram and Hyderabad. (c) Keep Bengaluru and Mumbai, and stop any city that averages under 37 orders per store-night over the next 8 weeks. "
   f"On weeks 9-16 demand, 8 weeks of (a) alone would give Rs {total('weeks 9-16', ALL):.1f} lakh; (a) with (b) gives Rs {total('weeks 9-16', KEEP):+.1f} lakh, against Rs -6.3 lakh actual. That is close to break-even, not a profit engine."),
 H3("Risks"),
 B("- <b>Thin margin:</b> Mumbai sits at break-even, and Bengaluru is only about 5 orders per store-night above it."),
 B("- <b>Growth's case:</b> 88% of free-delivery night users ordered twice or more, against 83% in control. This compares only people who chose to order at night, and 8 weeks cannot show long-term retention."),
 B("- <b>Refunds</b> are higher at night (2.7% of GMV vs 1.8%). The cost sheet excludes them from margin; deducting them takes night margin to -Rs 34.44."),
 B("- <b>Assumptions:</b> Rs 25 is the only night fee tested. The estimate assumes control behaviour holds when everyone pays, and that closing two cities does not cost daytime customers."),
]
doc("cfo_memo.pdf", list(memo))

f = lambda v, d=2: f"{v:,.{d}f}"
ic = pd.read_csv("issue_counts.csv", index_col=0).rows
log = pd.read_csv("cleaning_log.csv")
story = [P("Zippto Night Owl: are late-night orders making or losing money?", st["Title"]),
 B("<b>Answer:</b> losing. -Rs 21.52 contribution per night order against +Rs 97.17 per day order since launch. See the CFO memo (section 6) for the decision."),
 H("1. Data quality (M1)"),
 T([["Issue", "Rows affected", "Fix and why"],
  ["Duplicate order_id rows (copies differ only in city spelling or source time zone)", "3,702 extra rows (3,477 delivered, 123 refund, 102 cancelled); only 1,133 are identical in every column", "One row per order_id, app copy preferred. Deduplicating on whole rows would miss most."],
  ["UTC and IST mixed: legacy_pos stamps UTC (trailing Z), app stamps IST", f"{ic.utc_rows:,} raw rows; {ic.date_changed_by_utc_fix:,} change date and {ic.night_flag_wrong_without_fix:,} change night/day flag", "Add 5h30 to Z rows before any night or launch filter. Check: no 00:00-04:00 orders exist before launch after the fix."],
  ["City spellings (13 variants)", f"{ic.city_variant_rows:,} raw rows", "Explicit mapping to 4 cities. Check: every order's city matches its store's city."],
  ["Test orders (C_TEST_QA, GMV Rs 1, is_test)", f"{ic.test_rows_raw} raw rows ({ic.test_rows_after_dedup} after dedup)", "Removed."],
  ["Refunds as negative rows (order_id ending -R)", f"{ic.refund_rows_raw:,} raw rows (10,005 after dedup and test removal)", "Attached to the parent order; all match a delivered order. Period and night flag follow the parent."],
  ["Cancelled orders", f"{ic.cancelled_rows_raw:,} raw rows", "Excluded (no delivery)."],
  ["Missing delivery minutes", "18,921 raw rows", "All are cancelled or refund rows; no delivered order is affected."],
  ["Missing promo code", "280,899 raw rows", "Means no promo; left blank."]], [165, 135, 205]),
 Spacer(1, 8), T([["Step", "Change", "Rows after"]] + [[r.step, f"{r.change:,}", f"{r.rows_after:,}"] for r in log.itertuples()], [230, 80, 80]),
 H("2. Unit economics (M2)"),
 B("Net revenue = 22% x (GMV - discount) + delivery fee. Margin = net revenue - rider cost (by IST hour) - Rs 7 packaging - night store cost. Store cost is Rs 2,300 x 16 stores x 56 nights = Rs 20,60,800, including empty store-nights, spread over night orders by city-week.")]
bu = pd.read_csv("build_up.csv").set_index("period")
story += [T([["Per order, since launch (Rs)", "Night", "Day"]] + [[lbl, f(bu.loc["night", c]), f(bu.loc["day", c])] for lbl, c in
    [("GMV", "gmv"), ("Discount", "discount"), ("22% goods margin", "goods_margin"), ("Delivery fee", "delivery_fee"), ("Net revenue", "net_revenue"),
     ("Rider", "rider"), ("Packaging", "packaging"), ("Night store cost", "store"), ("Contribution margin", "margin"), ("Margin if refunds are also deducted", "margin_if_refunds_deducted")]], [220, 90, 90])]
hb = pd.read_csv("by_hour_band_city.csv").pivot(index="hour_band", columns="city", values="margin")
story += [H3("Margin per order by hour band and city (Rs)"), T([["Hour band"] + list(hb.columns)] + [[i[2:]] + [f(v) for v in r] for i, r in hb.iterrows()], [110, 85, 85, 85, 85]),
 H3("Night stores"), B("Night contribution before store cost is similar everywhere (about Rs 46-51 per order). The difference is volume: about 45 orders per store-night in Bengaluru, 40 in Mumbai, 23 in Gurugram and Hyderabad.")]

story += [H("3. The 12 questions (M3)"), T([["#", "Question", "Answer"],
 [1, "Delivered orders after cleaning", "316,981"],
 [2, "Net GMV by city since launch", "1. Bengaluru Rs 3,21,23,771.74; 2. Mumbai Rs 2,91,64,027.49; 3. Gurugram Rs 1,70,17,372.66; 4. Hyderabad Rs 1,68,15,852.52"],
 [3, "Night share of orders", "16.89%"], [4, "AOV night / day", "Rs 475.08 / Rs 575.30"], [5, "On-time night / day", "80.31% / 66.58%"],
 [6, "Contribution margin per order night / day", "-Rs 21.52 / Rs 97.17"], [7, "Worst city, night margin per order", "Hyderabad (-Rs 52.14)"],
 [8, "Night repeat rate", "85.72%"], [9, "Refund rate night / day", "2.719% / 1.810%"], [10, "Duplicate rows removed", "3,702"],
 [11, "Raw rows stamped UTC", "102,224"], [12, "Night orders per assigned user", "free 0.7467, control 0.6501, lift +14.85%"]], [25, 190, 290]),
 B("The query for each answer is in the appendix. All 12 were re-computed independently in pandas (verify.py) and match.")]

def tab(file, cols, names, widths, fmt):
    d = pd.read_csv(file)
    return T([names] + [[fmt.get(c, str)(r[c]) for c in cols] for _, r in d.iterrows()], widths, 8)
p4 = lambda v: "<0.0001" if v < 1e-4 else f"{v:.4f}"
story += [H("4. Experiment readout (M4)"), H3("Randomisation check"),
 tab("exp_balance.csv", ["check", "free_delivery", "control", "p_value"], ["Check", "Free", "Control", "p"], [180, 90, 90, 60],
     {"free_delivery": lambda v: "" if pd.isna(v) else f"{v:,.3f}", "control": lambda v: "" if pd.isna(v) else f"{v:,.3f}", "p_value": p4}),
 B("Sample ratio and city mix are consistent with random assignment. Two checks fail: tenure (3 days shorter in free delivery) and pre-launch conversion (+1.0 point). Both are small, but with 42,000 users they are unlikely to be chance alone given only six tests. Regression adjustment for pre-launch orders, conversion, tenure and city leaves the conclusions unchanged (table below)."),
 H3("Effects since launch (all assigned users; 95% CI)"),
 T([["Metric", "Free", "Control", "Difference (95% CI)", "Lift %", "p"]] + [[r.metric, f(r.free,3), f(r.control,3), f"{r['diff']:.3f} ({r.ci_low:.3f} to {r.ci_high:.3f})", f(r.lift_pct,1), p4(r.p)]
    for _, r in pd.read_csv("exp_effects.csv").iterrows()], [165, 50, 50, 135, 40, 45], 8),
 H3("Adjusted differences"),
 tab("exp_adjusted.csv", ["metric", "adjusted_diff", "ci_low", "ci_high", "p"], ["Metric", "Adjusted diff", "Low", "High", "p"], [230, 75, 60, 60, 55],
     {"adjusted_diff": lambda v: f(v,3), "ci_low": lambda v: f(v,3), "ci_high": lambda v: f(v,3), "p": p4}),
 H3("Novelty effect: night orders per user by week"),
 tab("exp_weekly.csv", ["week", "free", "control", "lift_pct", "lift_low", "lift_high"], ["Week", "Free", "Control", "Lift %", "Low", "High"], [50, 70, 70, 60, 60, 60],
     {"week": lambda v: int(v), "free": lambda v: f(v,4), "control": lambda v: f(v,4), "lift_pct": lambda v: f(v,1), "lift_low": lambda v: f(v,1), "lift_high": lambda v: f(v,1)}),
 B("The gap between arms fell by 0.044 orders per user (95% CI 0.033 to 0.056) from weeks 9-10 to weeks 15-16. Weeks 13-16 pooled still show +7.5% (CI 2.3 to 12.7), so the effect is shrinking and may not be zero for good; one week at 0% is not proof of that."),
 H3("Limits"), B("The fee is bundled with exposure to the offer, only Rs 0 and Rs 25 were tested, users in one city could affect each other through rider capacity, and p-values are not corrected for multiple metrics.")]

did = pd.read_csv("bonus_did.csv").iloc[0]; bt = pd.read_csv("forecast_backtest.csv"); fc = pd.read_csv("forecast.csv"); best = bt[bt.chosen].iloc[0]
story += [H("5. Dashboard and bonus"), B("Dashboard (M5): Streamlit app (app.py); link in the repository README. Filters: city, hour band, week, experiment group. Drill-down: city, store, hour, week, orders."),
 B(f"<b>Do night users order more in the day?</b> Day orders per night adopter changed by {did.did:+.3f} relative to non-adopters (95% CI {did.ci_low:.3f} to {did.ci_high:.3f}), comparing 8 weeks before and after. No increase. This is observational; the randomised comparison of arms also shows no significant day effect."),
 B(f"<b>4-week night demand forecast:</b> {fc.forecast.sum():,.0f} orders (about {fc.forecast.mean():,.0f} a day) under the current half-free policy, from a {best.method} with {best.holdout_mape_pct:.1f}% error on a 2-week holdout. It assumes no trend or holidays; the late-December period is outside the data."),
 PageBreak(), H("6. CFO memo (M6)")] + memo[1:]
story += [H("7. AI judgment (M7)"),
 B("<b>Where AI helped:</b> an AI assistant (Claude) profiled the raw files, wrote the SQL cleaning pipeline, experiment statistics, dashboard and this report draft."),
 B("<b>How it was checked:</b> the 12 answers were recomputed in separate pandas code; row counts reconcile at each cleaning step; run.py stops if night orders appear before launch, if a city disagrees with its store, or if allocated store cost differs from Rs 20,60,800; the dashboard's night margin matches the answer table."),
 B("<b>One place it was wrong:</b> its first city clean-up, a quick pandas replacement during profiling, left 'bengaluru' and 'hyderabad' unmapped (19,267 delivered orders). Comparing order city with store city exposed it. The final pipeline uses an explicit case-insensitive mapping and asserts that the two cities agree."),
 PageBreak(), H("Appendix: queries for the 12 answers"), B("These run on the tables built by 01_clean.sql.")]
for name, q in re.findall(r"^-- name: ([^\n]+)\n(.*?)(?=^-- name:|\Z)", open("02_answers.sql").read(), re.M | re.S):
    story += [H3(html.escape(name)), Preformatted("\n".join(textwrap.fill(l, 100, subsequent_indent="    ") for l in q.strip().split("\n")), st["Code"])]
doc("report.pdf", story)
