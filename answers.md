# Answer table

## Q1 Delivered orders after cleaning (16 weeks)

| delivered_orders   |
|:-------------------|
| 316981             |

```sql
SELECT count(*) AS delivered_orders FROM orders_clean;
```

## Q2 Net GMV by city since launch

| rank   | city      | net_gmv     |
|:-------|:----------|:------------|
| 1      | Bengaluru | 32123771.74 |
| 2      | Mumbai    | 29164027.49 |
| 3      | Gurugram  | 17017372.66 |
| 4      | Hyderabad | 16815852.52 |

```sql
SELECT rank() OVER (ORDER BY sum(gmv-refund) DESC) AS rank, city, round(sum(gmv-refund),2) AS net_gmv
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rank;
```

## Q3 Night share of orders since launch (%)

| night_share_pct   |
|:------------------|
| 16.89             |

```sql
SELECT round(100.0*count(*) FILTER (is_night)/count(*),2) AS night_share_pct FROM orders_clean WHERE since_launch;
```

## Q4 Average order value since launch

| period   | aov    |
|:---------|:-------|
| night    | 475.08 |
| day      | 575.3  |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5 On-time % since launch

| period   | on_time_pct   |
|:---------|:--------------|
| night    | 80.31         |
| day      | 66.58         |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*avg(on_time::INT),2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6 Contribution margin per order since launch

| period   | margin_per_order   |
|:---------|:-------------------|
| night    | -21.52             |
| day      | 97.17              |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(sum(margin)/count(*),2) AS margin_per_order
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q7 City with most negative margin per night order

| city      | night_margin_per_order   |
|:----------|:-------------------------|
| Hyderabad | -52.14                   |
| Gurugram  | -50.65                   |
| Mumbai    | -9.41                    |
| Bengaluru | -1.77                    |

```sql
SELECT city, round(sum(margin)/count(*),2) AS night_margin_per_order
FROM orders_clean WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
```

## Q8 Night repeat rate (%)

| night_repeat_pct   | night_customers   |
|:-------------------|:------------------|
| 85.72              | 8968.0            |

```sql
WITH c AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)
SELECT round(100.0*count(*) FILTER (n>=2)/count(*),2) AS night_repeat_pct, count(*) AS night_customers FROM c;
```

## Q9 Refund rate (% of GMV) since launch

| period   | refund_pct   |
|:---------|:-------------|
| night    | 2.719        |
| day      | 1.81         |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*sum(refund)/sum(gmv),3) AS refund_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10 Duplicate order rows removed

| duplicate_rows_removed   |
|:-------------------------|
| 3702                     |

```sql
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11 Raw rows stamped in UTC

| utc_rows   |
|:-----------|
| 102224     |

```sql
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
```

## Q12 Night orders per assigned user since launch

| free_delivery   | control   | lift_pct   |
|:----------------|:----------|:-----------|
| 0.7467          | 0.6501    | 14.85      |

```sql
WITH u AS (
  SELECT e.experiment_group g, e.customer_id, count(o.order_id) n
  FROM experiment e LEFT JOIN orders_clean o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1,2),
a AS (SELECT g, avg(n) r FROM u GROUP BY 1)
SELECT round(f.r,4) AS free_delivery, round(c.r,4) AS control, round(100*(f.r/c.r-1),2) AS lift_pct
FROM a f JOIN a c ON f.g='free_delivery' AND c.g='control';
```
