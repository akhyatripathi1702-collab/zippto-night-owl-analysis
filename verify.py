"""Independent pandas re-computation of the 12 answers from the raw CSV (no shared SQL)."""
import pandas as pd
r = pd.read_csv("orders.csv")
cs = 0.22
utc = r.created_at.str.endswith("Z")
r["ts"] = pd.to_datetime(r.created_at.str.rstrip("Z"), format="ISO8601") + pd.to_timedelta(utc.astype(int)*330, unit="min")
x = r.drop_duplicates("order_id"); dups = len(r)-len(x)
x = x[~x.is_test]
ref = x[x.status == "REFUNDED"]; ref = (-ref.gmv).groupby(ref.order_id.str[:-2]).sum()
d = x[x.status == "DELIVERED"].copy()
d["ref"] = d.order_id.map(ref).fillna(0)
s = pd.read_csv("stores.csv"); d["city"] = d.store_id.map(s.set_index("store_id").city)
print(1, len(d))
p = d[d.ts >= "2026-09-28"].copy(); p["night"] = p.ts.dt.hour < 4
print(2, (p.gmv-p.ref).groupby(p.city).sum().sort_values(ascending=False).round(2).to_dict())
print(3, round(100*p.night.mean(), 2))
print(4, p.groupby("night").gmv.mean().round(2).to_dict())
print(5, (100*(p.delivered_minutes <= p.promised_minutes).groupby(p.night).mean()).round(2).to_dict())
rc = pd.read_csv("cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
p["c"] = cs*(p.gmv-p.discount)+p.delivery_fee-p.ts.dt.hour.map(rc)-7
store = s[s.night_enabled].city.value_counts()*56*2300
n = p[p.night]
print(6, {"night": round((n.c.sum()-store.sum())/len(n), 2), "day": round(p[~p.night].c.mean(), 2)})
print(7, ((n.groupby("city").c.sum()-store)/n.city.value_counts()).sort_values().round(2).to_dict())
k = n.customer_id.value_counts(); print(8, round(100*(k >= 2).mean(), 2))
print(9, (100*p.groupby("night").ref.sum()/p.groupby("night").gmv.sum()).round(3).to_dict())
print(10, dups); print(11, int(utc.sum()))
e = pd.read_csv("experiment_assignment.csv")
v = e.customer_id.map(k).fillna(0).groupby(e.experiment_group).mean()
print(12, v.round(4).to_dict(), round(100*(v.free_delivery/v.control-1), 2))
