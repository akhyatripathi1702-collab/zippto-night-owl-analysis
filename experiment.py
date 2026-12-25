"""Experiment readout (M4), pricing scenarios and bonus analyses. Run after run.py."""
import duckdb, numpy as np, pandas as pd
from scipy import stats
o = pd.read_parquet("orders_clean.parquet")
e = pd.read_csv("experiment_assignment.csv"); c = pd.read_csv("customers.csv")
u = e.merge(c, on="customer_id").set_index("customer_id")
F, C = "free_delivery", "control"
post = o[o.since_launch]; night = post[post.is_night]; pre = o[~o.since_launch]
def per_user(df, col=None):
    g = df.groupby("customer_id")
    return (g.size() if col is None else g[col].sum()).reindex(u.index, fill_value=0).astype(float)
def welch(x):
    f, k = x[u.experiment_group == F], x[u.experiment_group == C]
    d = f.mean() - k.mean(); se = np.sqrt(f.var()/len(f) + k.var()/len(k))
    lift = f.mean()/k.mean() - 1 if k.mean() else np.nan
    lse = (f.mean()/k.mean())*np.sqrt(f.var()/len(f)/f.mean()**2 + k.var()/len(k)/k.mean()**2) if k.mean() and f.mean() else np.nan
    return dict(free=f.mean(), control=k.mean(), diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se,
                lift_pct=100*lift, lift_low=100*(lift-1.96*lse), lift_high=100*(lift+1.96*lse),
                p=2*stats.norm.sf(abs(d/se)) if se else 1.0)

# 1. Randomisation
rows = []
n = u.experiment_group.value_counts()
rows.append(("Sample ratio (50/50)", n[F], n[C], stats.chisquare([n[F], n[C]]).pvalue))
ct = pd.crosstab(u.city, u.experiment_group)
rows.append(("City mix (chi-square)", np.nan, np.nan, stats.chi2_contingency(ct)[1]))
u["tenure"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(u.signup_date)).dt.days
pn, pg = per_user(pre), per_user(pre, "gmv")
for name, x in [("Tenure days", u.tenure), ("Pre-launch orders/user", pn), ("Pre-launch GMV/user", pg),
                ("Pre-launch conversion", (pn > 0).astype(float))]:
    r = welch(x); rows.append((name, r["free"], r["control"], r["p"]))
bal = pd.DataFrame(rows, columns=["check", "free_delivery", "control", "p_value"])
bal.to_csv("exp_balance.csv", index=False)

# 2. Effects (intention to treat: every assigned user counts)
nn = per_user(night)
night = night.assign(contrib=night.net_revenue - night.rider_cost - night.packaging_cost)
post = post.assign(contrib=post.net_revenue - post.rider_cost - post.packaging_cost)
m = {"Night conversion (share ordering at night)": (nn > 0).astype(float),
     "Night orders per assigned user (frequency)": nn,
     "Night contribution per user before store cost (Rs)": per_user(night, "contrib"),
     "Day orders per user (habit / cannibalisation)": per_user(post[~post.is_night]),
     "All orders per user": per_user(post),
     "All contribution per user before store cost (Rs)": per_user(post, "contrib")}
eff = [dict(metric=k, **welch(v)) for k, v in m.items()]
# Ratio metrics: delta method, clustered by user
def ratio(col, label):
    out = {}
    for g in (F, C):
        idx = u.index[u.experiment_group == g]
        y = per_user(night, col).loc[idx]; x = nn.loc[idx]; r = y.sum()/x.sum()
        out[g] = (r, ((y - r*x).var()/len(x))/x.mean()**2)
    d = out[F][0]-out[C][0]; se = np.sqrt(out[F][1]+out[C][1]); l = out[F][0]/out[C][0]-1
    lse = (1+l)*np.sqrt(out[F][1]/out[F][0]**2+out[C][1]/out[C][0]**2)
    return dict(metric=label, free=out[F][0], control=out[C][0], diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se,
                lift_pct=100*l, lift_low=100*(l-1.96*lse), lift_high=100*(l+1.96*lse), p=2*stats.norm.sf(abs(d/se)))
eff.insert(2, ratio("gmv", "Night AOV (Rs GMV)"))
eff.insert(3, ratio("contrib", "Night contribution per night order before store cost (Rs)"))
eff = pd.DataFrame(eff); eff.to_csv("exp_effects.csv", index=False)

# 3. Novelty
wk = []
for w in range(9, 17):
    x = per_user(night[night.week == w]); wk.append(dict(week=w, **welch(x)))
wk = pd.DataFrame(wk); wk.to_csv("exp_weekly.csv", index=False)
decay = welch(per_user(night[night.week.isin([9, 10])]) - per_user(night[night.week.isin([15, 16])]))
late = welch(per_user(night[night.week >= 13]))
pd.DataFrame([dict(test="drop (wk9-10 minus wk15-16), free vs control", **decay),
              dict(test="lift in weeks 13-16", **late)]).to_csv("exp_novelty.csv", index=False)

# 4. Pricing / footprint scenarios, per store-night. Demand = each arm's observed orders scaled to all users.
s = []
for g, label in [(C, "Rs 25 fee for everyone"), (F, "Free delivery for everyone")]:
    a = night[night.experiment_group == g]
    for weeks, wl in [(range(9, 17), "weeks 9-16"), (range(13, 17), "weeks 13-16")]:
        b = a[a.week.isin(weeks)]
        for city, x in b.groupby("city"):
            share = n[g]/n.sum()
            per = len(x)/share/(4*7*len(weeks)); cm = x.contrib.mean()
            s.append(dict(policy=label, window=wl, city=city, orders_per_store_night=per, contribution_per_order=cm,
                          breakeven_orders=2300/cm, profit_per_store_night=per*cm-2300))
s = pd.DataFrame(s); s.to_csv("scenarios.csv", index=False)

# 5. Bonus: do night users order more in the day? (observational difference-in-differences)
adopt = pd.Series(np.where(nn > 0, "night adopters", "never ordered at night"), index=u.index)
d_pre = per_user(o[~o.since_launch & (o.hr >= 4)]); d_post = per_user(o[o.since_launch & (o.hr >= 4)])
did = pd.DataFrame({"group": adopt, "pre_day": d_pre, "post_day": d_post, "change": d_post-d_pre}).groupby("group").agg(
    users=("change", "size"), pre_day=("pre_day", "mean"), post_day=("post_day", "mean"), change=("change", "mean"))
did.to_csv("bonus_day_orders.csv")
a, b = (d_post-d_pre)[adopt == "night adopters"], (d_post-d_pre)[adopt != "night adopters"]
dd = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
pd.DataFrame([dict(did=dd, ci_low=dd-1.96*se, ci_high=dd+1.96*se)]).to_csv("bonus_did.csv", index=False)

# 6. Bonus: 4-week night demand forecast with a 2-week holdout
day = night.groupby(night.ts_ist.dt.normalize()).size().asfreq("D", fill_value=0)
def fc(train, idx, method):
    t = np.arange(len(train)); dow = train.index.dayofweek
    if method == "last-28-day weekday average":
        r = train.iloc[-28:]; return r.groupby(r.index.dayofweek).mean().reindex(idx.dayofweek).values
    X = np.column_stack([t] + [(dow == i).astype(float) for i in range(7)])
    beta = np.linalg.lstsq(X, np.log(train.values), rcond=None)[0]
    tf = np.arange(len(train), len(train)+len(idx))
    return np.exp(np.column_stack([tf] + [(idx.dayofweek == i).astype(float) for i in range(7)]) @ beta)
tr, te = day[:-14], day[-14:]
mape = {k: float(np.mean(np.abs(fc(tr, te.index, k)-te.values)/te.values)*100)
        for k in ["last-28-day weekday average", "log trend + weekday"]}
best = min(mape, key=mape.get)
idx = pd.date_range(day.index[-1]+pd.Timedelta(days=1), periods=28)
pred = fc(day, idx, best)
q = np.quantile(np.abs(fc(tr, te.index, best)/te.values-1), 0.9)
pd.DataFrame({"date": idx, "forecast": pred, "low": pred*(1-q), "high": pred*(1+q)}).to_csv("forecast.csv", index=False)
pd.DataFrame([dict(method=k, holdout_mape_pct=v, chosen=k == best) for k, v in mape.items()]).to_csv("forecast_backtest.csv", index=False)

pd.set_option("display.width", 250)
for name, df in [("balance", bal), ("effects", eff), ("weekly", wk), ("decay", pd.DataFrame([decay, late])), ("scen", s), ("did", did)]:
    print("==", name); print(df.round(4).to_string())
print(mape, best, "4wk total", pred.sum(), "dd", dd, dd-1.96*se, dd+1.96*se)

# 7. Robustness: regression adjustment for pre-launch behaviour, tenure and city (imbalance check)
import statsmodels.api as sm
X = pd.DataFrame({"free": (u.experiment_group == F).astype(float), "pre_orders": pn, "pre_conv": (pn > 0).astype(float),
                  "tenure": u.tenure.astype(float)}).join(pd.get_dummies(u.city, drop_first=True, dtype=float))
X = sm.add_constant(X)
adj = []
for k, v in m.items():
    r = sm.OLS(v, X).fit(cov_type="HC1"); lo, hi = r.conf_int().loc["free"]
    adj.append(dict(metric=k, adjusted_diff=r.params["free"], ci_low=lo, ci_high=hi, p=r.pvalues["free"]))
adj = pd.DataFrame(adj); adj.to_csv("exp_adjusted.csv", index=False)
print("== adjusted"); print(adj.round(4).to_string())
rep = [(g, 100*(nn[(u.experiment_group == g) & (nn > 0)] >= 2).mean()) for g in (F, C)]
pd.DataFrame(rep, columns=["group", "night_repeat_pct"]).to_csv("exp_repeat.csv", index=False); print(rep)
