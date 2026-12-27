-- =====================================================================
-- Databricks AI/BI Dashboard SQL Datasets
-- Dashboard: Olist E-Commerce & CX Case Study (3 Pages, 14 Datasets)
-- Schema: workspace.olist
-- =====================================================================

-- ---------------------------------------------------------------------
-- PAGE 1: 1. Sales Overview
-- ---------------------------------------------------------------------

-- [Dataset 1] ds_kpi_sales
WITH sales AS (
  SELECT
    COUNT(DISTINCT o.order_id)                          AS total_orders,
    ROUND(SUM(i.price), 2)                              AS total_revenue,
    ROUND(SUM(i.price) / COUNT(DISTINCT o.order_id), 2) AS aov
  FROM workspace.olist.orders o
  JOIN workspace.olist.order_items i ON o.order_id = i.order_id
  WHERE o.order_status = 'delivered'
),
ret AS (
  SELECT
    COUNT(*)                                                 AS total_customers,
    ROUND(100.0 * COUNT_IF(valid_orders >= 2) / COUNT(*), 2) AS repeat_rate_pct
  FROM workspace.olist.v_customer_summary
)
SELECT s.*, r.total_customers, r.repeat_rate_pct
FROM sales s
CROSS JOIN ret r;

-- [Dataset 2] ds_sales_monthly (Monthly Delivered Orders)
SELECT
  CAST(DATE_TRUNC('MONTH', o.order_purchase_timestamp) AS DATE) AS order_month,
  COUNT(DISTINCT o.order_id)                                    AS orders,
  ROUND(SUM(i.price), 2)                                        AS revenue
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i ON o.order_id = i.order_id
WHERE o.order_status = 'delivered'
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
GROUP BY 1
ORDER BY 1;

-- [Dataset 3] ds_top_categories
SELECT
  COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
  COUNT(DISTINCT o.order_id)                                                    AS orders,
  ROUND(SUM(i.price), 2)                                                        AS revenue
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i               ON o.order_id = i.order_id
JOIN workspace.olist.products p                  ON i.product_id = p.product_id
LEFT JOIN workspace.olist.category_translation t ON p.product_category_name = t.product_category_name
WHERE o.order_status = 'delivered'
GROUP BY 1
ORDER BY revenue DESC
LIMIT 10;

-- [Dataset 4] ds_payment_mix
SELECT
  payment_type,
  COUNT(DISTINCT order_id)                                               AS orders,
  ROUND(SUM(payment_value), 2)                                           AS payment_value,
  ROUND(100.0 * SUM(payment_value) / SUM(SUM(payment_value)) OVER (), 1) AS pct_value
FROM workspace.olist.order_payments
GROUP BY 1
ORDER BY payment_value DESC;


-- ---------------------------------------------------------------------
-- PAGE 2: 2. Logistics & CX
-- ---------------------------------------------------------------------

-- [Dataset 5] ds_kpi_cx_logistics
WITH cx AS (
  SELECT
    ROUND(100.0 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1)          AS bad_review_pct,
    COUNT_IF(is_bad AND order_status = 'delivered' AND chua_nhan_hang) AS delivered_not_received
  FROM workspace.olist.review_reasons
),
logi AS (
  SELECT
    ROUND(100.0 * AVG(CASE WHEN CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS late_delivery_pct,
    ROUND(AVG(DATEDIFF(DAY, CAST(order_purchase_timestamp AS DATE), CAST(order_delivered_customer_date AS DATE))), 1)                             AS avg_delivery_days
  FROM workspace.olist.orders
  WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
)
SELECT c.bad_review_pct, l.late_delivery_pct, l.avg_delivery_days, c.delivered_not_received
FROM cx c
CROSS JOIN logi l;

-- [Dataset 6] ds_bad_by_delay
SELECT
  CASE
    WHEN days_late <= 0 THEN '1. Đúng hạn'
    WHEN days_late <= 3 THEN '2. Trễ 1–3 ngày'
    WHEN days_late <= 7 THEN '3. Trễ 4–7 ngày'
    ELSE '4. Trễ trên 7 ngày'
  END                                                       AS muc_do_tre,
  COUNT(*)                                                  AS so_review,
  ROUND(100.0 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1) AS pct_xau
FROM workspace.olist.review_reasons
WHERE order_status = 'delivered' AND days_late IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- [Dataset 7] ds_bad_reasons
SELECT
  main_reason,
  owner_team,
  COUNT(*)                                           AS so_review,
  ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM workspace.olist.review_reasons
WHERE is_bad AND has_comment
GROUP BY 1, 2
ORDER BY so_review DESC;

-- [Dataset 8] ds_state_cx
SELECT
  customer_state,
  COUNT(*)                                                  AS so_review,
  ROUND(100.0 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1) AS pct_xau,
  ROUND(100.0 * AVG(is_late), 1)                            AS pct_giao_tre
FROM workspace.olist.review_reasons
GROUP BY 1
HAVING COUNT(*) >= 300
ORDER BY pct_xau DESC
LIMIT 12;

-- [Dataset 9] ds_multi_seller_cx
SELECT
  CASE WHEN n_sellers >= 2 THEN 'Nhiều shop (2+)' ELSE '1 shop' END AS loai_don,
  COUNT(*)                                                          AS so_review,
  ROUND(100.0 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1)         AS pct_xau
FROM workspace.olist.review_reasons
WHERE n_sellers IS NOT NULL
GROUP BY 1
ORDER BY pct_xau DESC;


-- ---------------------------------------------------------------------
-- PAGE 3: 3. Retention & Sellers
-- ---------------------------------------------------------------------

-- [Dataset 10] ds_kpi_retention_seller
WITH ret AS (
  SELECT
    COUNT(*)                                                                                     AS total_customers,
    ROUND(100.0 * COUNT_IF(valid_orders >= 2) / COUNT(*), 2)                                     AS repeat_rate_pct,
    ROUND(MEDIAN(DATEDIFF(DAY, CAST(first_order_ts AS DATE), CAST(second_order_ts AS DATE))), 0) AS median_days_to_2nd
  FROM workspace.olist.v_customer_summary
),
sel AS (
  SELECT COUNT(DISTINCT i.seller_id) AS active_sellers
  FROM workspace.olist.order_items i
  JOIN workspace.olist.orders o ON i.order_id = o.order_id
  WHERE o.order_status = 'delivered'
)
SELECT r.total_customers, r.repeat_rate_pct, r.median_days_to_2nd, s.active_sellers
FROM ret r
CROSS JOIN sel s;

-- [Dataset 11] ds_cohort_180d
SELECT
  CAST(DATE_TRUNC('MONTH', first_order_ts) AS DATE)                                            AS cohort_month,
  COUNT(*)                                                                                     AS new_customers,
  COUNT_IF(second_order_ts <= first_order_ts + INTERVAL 180 DAYS)                              AS returned_180d,
  ROUND(100.0 * COUNT_IF(second_order_ts <= first_order_ts + INTERVAL 180 DAYS) / COUNT(*), 2) AS return_rate_180d_pct
FROM workspace.olist.v_customer_summary
WHERE first_order_ts >= '2017-01-01' AND first_order_ts < '2018-03-01'
GROUP BY 1
ORDER BY 1;

-- [Dataset 12] ds_repeat_vs_once
SELECT
  CASE WHEN valid_orders >= 2 THEN 'Mua lại (2+ đơn)' ELSE 'Mua 1 lần' END AS nhom_khach,
  COUNT(*)                   AS so_khach,
  ROUND(AVG(total_spent), 2) AS chi_tieu_tb
FROM workspace.olist.v_customer_summary
GROUP BY 1
ORDER BY chi_tieu_tb DESC;

-- [Dataset 13] ds_top_sellers_rev
WITH seller_rev AS (
  SELECT i.seller_id, COUNT(DISTINCT i.order_id) AS orders, SUM(i.price) AS revenue
  FROM workspace.olist.order_items i
  JOIN workspace.olist.orders o ON i.order_id = o.order_id
  WHERE o.order_status = 'delivered'
  GROUP BY 1
),
seller_score AS (
  SELECT seller_id, AVG(review_score) AS avg_score
  FROM workspace.olist.v_seller_review
  GROUP BY 1
)
SELECT
  LEFT(sr.seller_id, 8)  AS seller_code,
  s.seller_city,
  s.seller_state,
  sr.orders,
  ROUND(sr.revenue, 2)   AS revenue,
  ROUND(ss.avg_score, 2) AS avg_score
FROM seller_rev sr
JOIN workspace.olist.sellers s ON sr.seller_id = s.seller_id
LEFT JOIN seller_score ss      ON sr.seller_id = ss.seller_id
ORDER BY sr.revenue DESC
LIMIT 10;

-- [Dataset 14] ds_worst_sellers
SELECT
  LEFT(v.seller_id, 8)                                                   AS seller_code,
  s.seller_city,
  s.seller_state,
  COUNT(*)                                                               AS reviews,
  ROUND(AVG(v.review_score), 2)                                          AS avg_score,
  ROUND(100.0 * AVG(CASE WHEN v.review_score <= 2 THEN 1 ELSE 0 END), 1) AS bad_review_pct
FROM workspace.olist.v_seller_review v
JOIN workspace.olist.sellers s ON v.seller_id = s.seller_id
GROUP BY v.seller_id, s.seller_city, s.seller_state
HAVING COUNT(*) >= 50
ORDER BY bad_review_pct DESC
LIMIT 10;
