import pandas as pd, plotly.express as px, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
BANDS = ["00-04 Night", "04-06", "06-12", "12-17", "17-22", "22-24"]

@st.cache_data
def load():
    d = pd.read_parquet("orders_clean.parquet")
    d["hour_band"] = pd.cut(d.hr, [-1, 3, 5, 11, 16, 21, 23], labels=BANDS).astype(str)
    return d
d = load()

st.title("Zippto Night Owl: do late-night orders make money?")
st.caption("Cleaned, delivered orders. Night = 00:00-04:00 IST. Night delivery launched 28 Sep 2026 (week 9).")
sb = st.sidebar
city = sb.multiselect("City", sorted(d.city.unique()), placeholder="All cities")
band = sb.multiselect("Hour band", BANDS, placeholder="All hours")
weeks = sb.slider("Week", 1, 16, (9, 16))
grp = sb.multiselect("Experiment group", sorted(d.experiment_group.unique()), placeholder="Both groups")
f = d[d.week.between(*weeks)]
if city: f = f[f.city.isin(city)]
if band: f = f[f.hour_band.isin(band)]
if grp: f = f[f.experiment_group.isin(grp)]
if f.empty:
    st.info("No orders match these filters."); st.stop()

def kpis(x):
    n = x.groupby("customer_id").size()
    return {"Orders": len(x), "GMV (Rs)": x.gmv.sum(), "AOV (Rs)": x.gmv.mean(), "Margin/order (Rs)": x.margin.mean(),
            "Repeat rate %": 100*(n >= 2).mean(), "On-time %": 100*x.on_time.mean()}

def show(x, label):
    st.subheader(label)
    k = kpis(x); cols = st.columns(6)
    for col, (name, v) in zip(cols, k.items()):
        col.metric(name, f"{v:,.0f}" if name in ("Orders", "GMV (Rs)", "AOV (Rs)") else f"{v:,.1f}")

show(f, "Selection")
for flag, label in [(True, "Night"), (False, "Day")]:
    x = f[f.is_night == flag]
    if len(x): show(x, label)
st.caption("Margin = 22% x (GMV - discount) + delivery fee - rider - packaging - night store cost. Store cost includes empty "
           "store-nights and is spread over the night orders of each city-week, so hour and group filters take a pro-rata share. "
           "Repeat rate = customers with 2+ orders within the selection. Refunds are not deducted from margin.")

def table(x, by):
    g = x.groupby(by)
    t = g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"), margin_per_order=("margin", "mean"),
              total_margin=("margin", "sum"), on_time_pct=("on_time", "mean"))
    t["on_time_pct"] *= 100
    c = x.groupby(by + ["customer_id"]).size()
    t["repeat_pct"] = (c >= 2).groupby(level=list(range(len(by)))).mean()*100
    return t.round(2).reset_index()

tab1, tab2, tab3, tab4 = st.tabs(["Trends", "Drill-down", "Experiment", "Scenarios and forecast"])
with tab1:
    t = table(f.assign(period=f.is_night.map({True: "night", False: "day"})), ["week", "period"])
    for col, title in [("margin_per_order", "Margin per order (Rs)"), ("orders", "Orders"), ("aov", "AOV (Rs)"),
                       ("on_time_pct", "On-time %"), ("repeat_pct", "Repeat rate % (within week)")]:
        st.plotly_chart(px.line(t, x="week", y=col, color="period", markers=True, title=title), width="stretch")
    st.plotly_chart(px.bar(table(f, ["hour_band", "city"]), x="hour_band", y="margin_per_order", color="city",
                           barmode="group", title="Margin per order by hour band and city"), width="stretch")
with tab2:
    st.write("Choose a city, then a store, to drill into its hours and weeks.")
    st.dataframe(table(f, ["city"]), hide_index=True, width="stretch")
    c1 = st.selectbox("City to open", sorted(f.city.unique()))
    x = f[f.city == c1]
    st.dataframe(table(x, ["store_id"]), hide_index=True, width="stretch")
    s = st.selectbox("Store to open", sorted(x.store_id.unique()))
    y = x[x.store_id == s]
    st.write("By hour"); st.dataframe(table(y, ["hr"]), hide_index=True, width="stretch")
    st.write("By week"); st.dataframe(table(y, ["week"]), hide_index=True, width="stretch")
    st.write("Latest 500 orders"); st.dataframe(y.tail(500).drop(columns=["hour_band"]), hide_index=True)
with tab3:
    st.caption("Full experiment since launch (sidebar filters do not apply here). Every assigned user is counted.")
    w = pd.read_csv("exp_weekly.csv")
    fig = px.line(w, x="week", y="lift_pct", markers=True, title="Night orders per user: free-delivery lift % (95% CI)")
    fig.update_traces(error_y=dict(type="data", symmetric=False, array=w.lift_high-w.lift_pct, arrayminus=w.lift_pct-w.lift_low))
    fig.add_hline(y=0, line_dash="dash"); st.plotly_chart(fig, width="stretch")
    st.write("Effects"); st.dataframe(pd.read_csv("exp_effects.csv").round(4), hide_index=True)
    st.write("Randomisation checks"); st.dataframe(pd.read_csv("exp_balance.csv").round(4), hide_index=True)
    st.write("Adjusted for pre-launch behaviour"); st.dataframe(pd.read_csv("exp_adjusted.csv").round(4), hide_index=True)
with tab4:
    s = pd.read_csv("scenarios.csv")
    st.plotly_chart(px.bar(s[s.window == "weeks 13-16"], x="city", y="profit_per_store_night", color="policy", barmode="group",
                           title="Profit per store-night (Rs), weeks 13-16 demand"), width="stretch")
    st.dataframe(s.round(1), hide_index=True)
    fc = pd.read_csv("forecast.csv", parse_dates=["date"])
    st.plotly_chart(px.line(fc, x="date", y=["forecast", "low", "high"], title="Night orders per day: 4-week forecast (current policy)"),
                    width="stretch")
    st.write("Bonus: day orders of night adopters vs others (observational)")
    st.dataframe(pd.read_csv("bonus_day_orders.csv").round(3), hide_index=True)
