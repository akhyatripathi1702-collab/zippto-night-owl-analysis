-- name: Q1 Delivered orders after cleaning (16 weeks)
SELECT count(*) AS delivered_orders FROM orders_clean;
-- name: Q2 Net GMV by city since launch
SELECT rank() OVER (ORDER BY sum(gmv-refund) DESC) AS rank, city, round(sum(gmv-refund),2) AS net_gmv
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rank;
-- name: Q3 Night share of orders since launch (%)
SELECT round(100.0*count(*) FILTER (is_night)/count(*),2) AS night_share_pct FROM orders_clean WHERE since_launch;
-- name: Q4 Average order value since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q5 On-time % since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*avg(on_time::INT),2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q6 Contribution margin per order since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(sum(margin)/count(*),2) AS margin_per_order
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q7 City with most negative margin per night order
SELECT city, round(sum(margin)/count(*),2) AS night_margin_per_order
FROM orders_clean WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- name: Q8 Night repeat rate (%)
WITH c AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)
SELECT round(100.0*count(*) FILTER (n>=2)/count(*),2) AS night_repeat_pct, count(*) AS night_customers FROM c;
-- name: Q9 Refund rate (% of GMV) since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100*sum(refund)/sum(gmv),3) AS refund_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: Q10 Duplicate order rows removed
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- name: Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- name: Q12 Night orders per assigned user since launch
WITH u AS (
  SELECT e.experiment_group g, e.customer_id, count(o.order_id) n
  FROM experiment e LEFT JOIN orders_clean o ON o.customer_id=e.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1,2),
a AS (SELECT g, avg(n) r FROM u GROUP BY 1)
SELECT round(f.r,4) AS free_delivery, round(c.r,4) AS control, round(100*(f.r/c.r-1),2) AS lift_pct
FROM a f JOIN a c ON f.g='free_delivery' AND c.g='control';
