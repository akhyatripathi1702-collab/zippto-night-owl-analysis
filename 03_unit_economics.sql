-- name: by_hour_band_city
SELECT city,
  CASE WHEN hr<4 THEN '1 Night 00-04' WHEN hr<6 THEN '2 Early 04-06' WHEN hr<12 THEN '3 Morning 06-12'
       WHEN hr<17 THEN '4 Afternoon 12-17' WHEN hr<22 THEN '5 Evening 17-22' ELSE '6 Late 22-24' END AS hour_band,
  count(*) orders, avg(gmv) gmv, avg(discount) discount, avg(net_revenue) net_revenue, avg(rider_cost) rider,
  avg(packaging_cost) packaging, avg(store_cost) store, avg(margin) margin
FROM orders_clean WHERE since_launch GROUP BY ALL ORDER BY 1,2;
-- name: build_up
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END period, count(*) orders, avg(gmv) gmv, avg(discount) discount,
  avg(net_revenue-delivery_fee) goods_margin, avg(delivery_fee) delivery_fee, avg(net_revenue) net_revenue,
  avg(rider_cost) rider, avg(packaging_cost) packaging, avg(store_cost) store, avg(margin) margin,
  avg(margin-refund) margin_if_refunds_deducted, sum(margin) total_margin
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: night_by_store
SELECT s.city, s.store_id, count(o.order_id)/56.0 orders_per_night,
  sum(o.net_revenue-o.rider_cost-o.packaging_cost) - 56*2300 AS total_margin,
  avg(o.net_revenue-o.rider_cost-o.packaging_cost) contribution_before_store
FROM stores s JOIN orders_clean o ON o.store_id=s.store_id AND o.is_night AND o.since_launch
GROUP BY ALL ORDER BY 1,2;
-- name: night_weekly
SELECT week, count(*) orders, count(*)/(16*7.0) per_store_night, avg(margin) margin,
  avg(net_revenue-rider_cost-packaging_cost) before_store
FROM orders_clean WHERE since_launch AND is_night GROUP BY 1 ORDER BY 1;
