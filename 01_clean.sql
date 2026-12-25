-- Cleaning pipeline (DuckDB). Run from the repo root via `python run.py`.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('stores.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('customers.csv', header=true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE cost AS SELECT * FROM read_json_auto('cost_sheet.json');

-- 1. Types, one timezone (legacy_pos stamps UTC with a trailing Z; app is IST), one spelling per city
CREATE OR REPLACE TABLE typed AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL '330 minutes'
       ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
  source_system, status,
  CAST(gmv AS DECIMAL(12,2)) AS gmv, CAST(discount AS DECIMAL(12,2)) AS discount,
  CAST(delivery_fee AS DECIMAL(12,2)) AS delivery_fee, promo_code,
  CAST(promised_minutes AS DOUBLE) AS promised_minutes, CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
  lower(is_test)='true' AS is_test
FROM raw;

-- 2. One row per order_id (copies differ only in city spelling / source timezone; app copy preferred)
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM typed QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system, ts_ist) = 1;

-- 3. Remove test orders
CREATE OR REPLACE TABLE nontest AS SELECT * FROM dedup WHERE NOT is_test;

-- 4. Refund rows (order_id suffixed -R, negative GMV) become a column on the parent order
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund FROM nontest WHERE status='REFUNDED' GROUP BY 1;

-- 5. Delivered orders with costs
CREATE OR REPLACE TABLE base AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist, o.gmv, o.discount, o.delivery_fee, o.promo_code,
  coalesce(r.refund,0) AS refund,
  (o.delivered_minutes <= o.promised_minutes) AS on_time,
  hour(o.ts_ist) AS hr, hour(o.ts_ist) < 4 AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) // 7 + 1 AS week,
  c.gross_margin_on_goods*(o.gmv-o.discount) + o.delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost, c.packaging_cost_per_order AS packaging_cost,
  e.experiment_group
FROM nontest o
CROSS JOIN cost c
JOIN rider_cost rc ON rc.hour = hour(o.ts_ist)
LEFT JOIN refunds r ON r.order_id=o.order_id
LEFT JOIN experiment e ON e.customer_id=o.customer_id
WHERE o.status='DELIVERED';

-- 6. Night store cost: every night-enabled store, every night since launch, orders or not.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, d::DATE AS night, date_diff('day', DATE '2026-08-03', d::DATE)//7+1 AS week,
       c.night_store_cost_per_store_per_night_inr AS store_cost
FROM stores s CROSS JOIN cost c
CROSS JOIN range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL 1 DAY) t(d)
WHERE s.night_enabled;

-- Spread each city-week's store cost (including empty store-nights) over that city-week's night orders
CREATE OR REPLACE TABLE orders_clean AS
WITH pool AS (SELECT city, week, sum(store_cost) AS pool FROM store_nights GROUP BY 1,2),
     n AS (SELECT city, week, count(*) AS n FROM base WHERE is_night AND since_launch GROUP BY 1,2)
SELECT b.*,
  CASE WHEN b.is_night AND b.since_launch THEN pool.pool/n.n ELSE 0 END AS store_cost,
  b.net_revenue - b.rider_cost - b.packaging_cost
    - CASE WHEN b.is_night AND b.since_launch THEN pool.pool/n.n ELSE 0 END AS margin
FROM base b LEFT JOIN pool USING (city, week) LEFT JOIN n USING (city, week);
