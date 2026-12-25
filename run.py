"""Build the cleaned data and every table. Usage: python run.py (needs orders.csv)."""
import duckdb, re, pathlib, zipfile, pandas as pd
if not pathlib.Path("orders.csv").exists():
    zipfile.ZipFile(next(pathlib.Path(".").glob("orders*.zip"))).extract("orders.csv")
con = duckdb.connect()
con.execute(pathlib.Path("01_clean.sql").read_text())

def named(path):
    parts = re.split(r"^-- name: (.+)$", pathlib.Path(path).read_text(), flags=re.M)[1:]
    return [(n.strip(), q.strip()) for n, q in zip(parts[::2], parts[1::2])]

one = lambda q: con.execute(q).fetchone()[0]
md = ["# Answer table\n"]
for name, q in named("02_answers.sql"):
    df = con.execute(q).df()
    md.append(f"## {name}\n\n{df.to_markdown(index=False, disable_numparse=True)}\n\n```sql\n{q}\n```\n")
    print(name, "\n", df.to_string(index=False))
pathlib.Path("answers.md").write_text("\n".join(md))
for name, q in named("03_unit_economics.sql"):
    df = con.execute(q).df(); df.to_csv(f"{name}.csv", index=False)
    if name != "by_hour_band_city": print(name, "\n", df.round(2).to_string(index=False))

# Reconciliation log (M1)
n = {t: one(f"select count(*) from {t}") for t in ["typed", "dedup", "nontest", "base", "orders_clean"]}
ref = one("select count(*) from nontest where status='REFUNDED'")
can = one("select count(*) from nontest where status='CANCELLED'")
steps = [("Raw rows", 0, n["typed"]),
         ("Remove duplicate order_id rows", n["dedup"] - n["typed"], n["dedup"]),
         ("Remove test orders", n["nontest"] - n["dedup"], n["nontest"]),
         ("Move refund rows onto parent order", -ref, n["nontest"] - ref),
         ("Exclude cancelled orders", -can, n["base"])]
pd.DataFrame(steps, columns=["step", "change", "rows_after"]).to_csv("cleaning_log.csv", index=False)
print(pd.read_csv("cleaning_log.csv").to_string(index=False))

issues = {
 "utc_rows": one("select count(*) from raw where created_at like '%Z'"),
 "city_variant_rows": one("select count(*) from raw where city not in ('Bengaluru','Mumbai','Gurugram','Hyderabad')"),
 "test_rows_raw": one("select count(*) from typed where is_test"),
 "test_rows_after_dedup": one("select count(*) from dedup where is_test"),
 "refund_rows_raw": one("select count(*) from typed where status='REFUNDED'"),
 "cancelled_rows_raw": one("select count(*) from typed where status='CANCELLED'"),
 "dup_delivered": one("select count(*) from (select order_id, count(*)-1 x from typed where status='DELIVERED' group by 1 having x>0)"),
 "dup_exact": one("select count(*) - count(distinct r) from (select raw as r from raw)"),
 "date_changed_by_utc_fix": one("select count(*) from raw r where created_at like '%Z' and cast(substr(created_at,1,10) as date) <> cast(cast(replace(replace(created_at,'T',' '),'Z','') as timestamp)+interval '330 minutes' as date)"),
 "night_flag_wrong_without_fix": one("select count(*) from raw where created_at like '%Z' and (cast(substr(created_at,12,2) as int)<4) <> (hour(cast(replace(replace(created_at,'T',' '),'Z','') as timestamp)+interval '330 minutes')<4)"),
}
pd.Series(issues).to_csv("issue_counts.csv", header=["rows"]); print(issues)

# Checks
assert one("select count(*) from orders_clean where city is null or experiment_group is null") == 0
assert n["base"] == n["orders_clean"]
assert one("select count(*) from orders_clean o join stores s using(store_id) where o.city<>s.city") == 0
assert one("select count(*) from orders_clean where is_night and not since_launch") == 0
assert one("select count(*) from orders_clean o join stores s using(store_id) where o.is_night and not s.night_enabled") == 0
assert abs(one("select sum(store_cost) from orders_clean") - 16*56*2300) < 1
assert one("select count(*) from refunds r anti join orders_clean o using(order_id)") == 0

con.execute("""copy (select order_id, customer_id, store_id, city, ts_ist, week, hr, is_night, since_launch,
  experiment_group, gmv::float gmv, discount::float discount, delivery_fee::float delivery_fee, refund::float refund,
  net_revenue::float net_revenue, rider_cost::float rider_cost, packaging_cost::float packaging_cost,
  store_cost::float store_cost, margin::float margin, on_time, promo_code from orders_clean order by ts_ist)
  to 'orders_clean.parquet' (format parquet, compression zstd)""")
print("All checks passed.")
