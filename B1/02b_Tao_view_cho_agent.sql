

-- 1 dòng = 1 KHÁCH HÀNG THẬT có ít nhất 1 đơn hợp lệ → agent Retention
CREATE OR REPLACE VIEW workspace.olist.v_customer_summary
COMMENT 'Mỗi dòng là 1 khách hàng thật (customer_unique_id) có ít nhất 1 đơn hợp lệ. Đơn hợp lệ = không phải canceled, unavailable.'
AS
WITH valid_orders AS (
  SELECT
    c.customer_unique_id,
    c.customer_state,
    o.order_id,
    o.order_purchase_timestamp,
    ROW_NUMBER() OVER (PARTITION BY c.customer_unique_id
                       ORDER BY o.order_purchase_timestamp, o.order_id) AS rn
  FROM workspace.olist.orders o
  JOIN workspace.olist.customers c ON o.customer_id = c.customer_id
  WHERE o.order_status NOT IN ('canceled', 'unavailable')
),
spent AS (
  SELECT c.customer_unique_id, SUM(i.price) AS total_spent
  FROM workspace.olist.orders o
  JOIN workspace.olist.customers c   ON o.customer_id = c.customer_id
  JOIN workspace.olist.order_items i ON o.order_id = i.order_id
  WHERE o.order_status = 'delivered'
  GROUP BY c.customer_unique_id
)
SELECT
  v.customer_unique_id,
  MAX(CASE WHEN v.rn = 1 THEN v.customer_state END)           AS first_order_state,
  MAX(CASE WHEN v.rn = 1 THEN v.order_purchase_timestamp END) AS first_order_ts,
  MAX(CASE WHEN v.rn = 2 THEN v.order_purchase_timestamp END) AS second_order_ts,
  COUNT(*)                                                    AS valid_orders,
  COALESCE(MAX(s.total_spent), 0)                             AS total_spent
FROM valid_orders v
LEFT JOIN spent s ON v.customer_unique_id = s.customer_unique_id
GROUP BY v.customer_unique_id;

-- 1 dòng = 1 REVIEW x 1 NGÀNH HÀNG → agent Customer Experience
CREATE OR REPLACE VIEW workspace.olist.v_review_category
COMMENT 'Mỗi dòng là 1 review của 1 đơn, ứng với 1 ngành hàng trong đơn. Chỉ dùng khi phân tích điểm đánh giá theo ngành hàng.'
AS
SELECT DISTINCT
  r.review_id,
  r.order_id,
  r.review_score,
  COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category
FROM workspace.olist.order_reviews r
JOIN workspace.olist.order_items i ON r.order_id = i.order_id
JOIN workspace.olist.products p    ON i.product_id = p.product_id
LEFT JOIN workspace.olist.category_translation t
       ON p.product_category_name = t.product_category_name;

-- 1 dòng = 1 REVIEW x 1 SELLER → agent Seller
CREATE OR REPLACE VIEW workspace.olist.v_seller_review
COMMENT 'Mỗi dòng là 1 review của 1 đơn, ứng với 1 người bán trong đơn. Dùng để tính điểm của người bán.'
AS
SELECT DISTINCT
  r.review_id,
  r.order_id,
  i.seller_id,
  r.review_score
FROM workspace.olist.order_reviews r
JOIN workspace.olist.order_items i ON r.order_id = i.order_id;

-- ---------------------------------------------------------------------
-- KIỂM TRA: cả 3 dòng phải trả về 0 dòng trùng
-- ---------------------------------------------------------------------
SELECT 'v_customer_summary' AS view_name,
       COUNT(*) - COUNT(DISTINCT customer_unique_id) AS duplicate_rows
FROM workspace.olist.v_customer_summary
UNION ALL
SELECT 'v_review_category', COUNT(*) - COUNT(DISTINCT CONCAT_WS('~', review_id, order_id, category))
FROM workspace.olist.v_review_category
UNION ALL
SELECT 'v_seller_review', COUNT(*) - COUNT(DISTINCT CONCAT_WS('~', review_id, order_id, seller_id))
FROM workspace.olist.v_seller_review;
