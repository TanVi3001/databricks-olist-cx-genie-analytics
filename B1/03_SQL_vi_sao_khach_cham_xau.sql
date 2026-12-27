-- @A1 Bao nhiêu đánh giá xấu?
-- Kết quả: 99.224 review, 14.575 xấu, 14,7%
SELECT
  COUNT(*)                                                        AS so_review,
  COUNT_IF(review_score <= 2)                                     AS review_xau,
  ROUND(100 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS pct_xau
FROM workspace.olist.order_reviews;


-- @A2 Giao trễ có đi kèm đánh giá xấu không?
-- Kết quả: giao trễ 62,4%, đúng hạn 9,3%
SELECT
  CASE WHEN CAST(o.order_delivered_customer_date AS DATE) > CAST(o.order_estimated_delivery_date AS DATE)
       THEN 'Giao trễ' ELSE 'Đúng hạn' END                         AS tinh_trang,
  COUNT(*)                                                          AS so_review,
  ROUND(100 * AVG(CASE WHEN r.review_score <= 2 THEN 1 ELSE 0 END), 1) AS pct_xau
FROM workspace.olist.order_reviews r
JOIN workspace.olist.orders o ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY 1
ORDER BY pct_xau DESC;


-- ---------------------------------------------------------------------
-- @A3 TẠO BẢNG review_base: 1 dòng = 1 review của 1 đơn
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE workspace.olist.review_base
COMMENT 'Mỗi dòng là 1 review của 1 đơn hàng, kèm thông tin giao hàng, bang của khách và tóm tắt sản phẩm trong đơn.'
AS
WITH order_info AS (
  SELECT
    i.order_id,
    COUNT(*)                    AS n_items,
    COUNT(DISTINCT i.seller_id) AS n_sellers,
    SUM(i.price)                AS order_value,
    SUM(i.freight_value)        AS freight_value,
    -- sản phẩm đắt nhất đại diện cho đơn
    MAX_BY(COALESCE(t.product_category_name_english, p.product_category_name, 'unknown'),
           STRUCT(i.price, i.order_item_id)) AS main_category,
    MAX_BY(i.seller_id, STRUCT(i.price, i.order_item_id)) AS main_seller_id
  FROM workspace.olist.order_items i
  LEFT JOIN workspace.olist.products p             ON i.product_id = p.product_id
  LEFT JOIN workspace.olist.category_translation t ON p.product_category_name = t.product_category_name
  GROUP BY i.order_id
)
SELECT
  r.review_id,
  r.order_id,
  r.review_score,
  r.review_score <= 2                                     AS is_bad,
  r.review_comment_title,
  r.review_comment_message,
  -- có chữ ở tiêu đề HOẶC nội dung
  LENGTH(TRIM(CONCAT(COALESCE(r.review_comment_title, ''),
                     COALESCE(r.review_comment_message, '')))) > 0 AS has_comment,
  r.review_creation_date,
  o.order_status,
  o.order_purchase_timestamp,
  CAST(DATE_TRUNC('MONTH', o.order_purchase_timestamp) AS DATE) AS order_month,
  -- 1 = trễ, 0 = đúng hạn, NULL = chưa có ngày nhận nên chưa biết
  CASE WHEN o.order_delivered_customer_date IS NULL THEN NULL
       WHEN CAST(o.order_delivered_customer_date AS DATE) > CAST(o.order_estimated_delivery_date AS DATE) THEN 1
       ELSE 0 END                                         AS is_late,
  DATEDIFF(DAY, CAST(o.order_estimated_delivery_date AS DATE),
                CAST(o.order_delivered_customer_date AS DATE)) AS days_late,
  c.customer_state,
  x.n_items,
  x.n_sellers,
  x.order_value,
  x.freight_value,
  x.main_category,
  x.main_seller_id
FROM workspace.olist.order_reviews r
JOIN workspace.olist.orders o         ON r.order_id = o.order_id
JOIN workspace.olist.customers c      ON o.customer_id = c.customer_id
LEFT JOIN order_info x                ON r.order_id = x.order_id;


-- @A4 Kiểm tra: phải đúng 99.224 dòng và 0 dòng trùng
SELECT
  COUNT(*)                                                        AS so_dong,
  COUNT(*) - COUNT(DISTINCT CONCAT_WS('~', review_id, order_id))  AS dong_trung
FROM workspace.olist.review_base;


-- @A5 Trễ càng lâu, khách càng giận?
SELECT
  CASE WHEN days_late <= 0 THEN '1. Đúng hạn'
       WHEN days_late <= 3 THEN '2. Trễ 1 đến 3 ngày'
       WHEN days_late <= 7 THEN '3. Trễ 4 đến 7 ngày'
       ELSE '4. Trễ trên 7 ngày' END                               AS muc_do_tre,
  COUNT(*)                                                         AS so_review,
  ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1)          AS pct_xau
FROM workspace.olist.review_base
WHERE order_status = 'delivered' AND days_late IS NOT NULL
GROUP BY 1
ORDER BY 1;


-- @A6 Đơn mua từ nhiều shop có bị chê nhiều hơn không?
-- Kết quả: nhiều shop 47%, 1 shop 14%
SELECT
  CASE WHEN n_sellers >= 2 THEN 'Nhiều shop' ELSE '1 shop' END     AS loai_don,
  COUNT(*)                                                         AS so_review,
  ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1)          AS pct_xau
FROM workspace.olist.review_base
WHERE n_sellers IS NOT NULL
GROUP BY 1
ORDER BY pct_xau DESC;


-- @A7 Bang nào bị chê nhiều? (ít nhất 300 review)
SELECT
  customer_state,
  COUNT(*)                                                         AS so_review,
  ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1)          AS pct_xau,
  ROUND(100 * AVG(is_late), 1)                                     AS pct_giao_tre
FROM workspace.olist.review_base
GROUP BY 1
HAVING COUNT(*) >= 300
ORDER BY pct_xau DESC;


-- @A8 Đơn giá trị cao có bị chê nhiều hơn không?
SELECT
  CASE WHEN order_value < 50  THEN '1. Dưới 50 BRL'
       WHEN order_value < 150 THEN '2. 50 đến dưới 150'
       WHEN order_value < 500 THEN '3. 150 đến dưới 500'
       ELSE '4. Từ 500' END                                        AS gia_tri_don,
  COUNT(*)                                                         AS so_review,
  ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1)          AS pct_xau
FROM workspace.olist.review_base
WHERE order_value IS NOT NULL
GROUP BY 1
ORDER BY 1;


-- @A9 Giới hạn của SQL: phần lớn đánh giá xấu nằm ở đơn ĐÃ GIAO, ĐÚNG HẠN.
-- Số liệu không nói khách chê gì. Phải đọc bình luận -> notebook 04.
SELECT
  CASE WHEN order_status <> 'delivered' THEN '3. Đơn chưa giao xong'
       WHEN is_late = 1 THEN '2. Đã giao, trễ'
       WHEN is_late = 0 THEN '1. Đã giao, đúng hạn'
       ELSE '4. Đã giao, thiếu ngày nhận' END                      AS nhom,
  COUNT(*)                                                         AS review_xau,
  ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                 AS pct,
  COUNT_IF(has_comment)                                            AS co_binh_luan
FROM workspace.olist.review_base
WHERE is_bad
GROUP BY 1
ORDER BY 1;


-- @A10 Khách chê đơn trễ lúc nào? Kết quả: 3.628 trên 4.000 (90,7%) viết khi hàng chưa tới
SELECT
  COUNT(*)                                                                      AS danh_gia_xau_don_tre,
  COUNT_IF(r.review_answer_timestamp < o.order_delivered_customer_date)         AS viet_truoc_khi_nhan,
  ROUND(100 * COUNT_IF(r.review_answer_timestamp < o.order_delivered_customer_date) / COUNT(*), 1) AS pct
FROM workspace.olist.order_reviews r
JOIN workspace.olist.orders o ON r.order_id = o.order_id
WHERE r.review_score <= 2 AND o.order_status = 'delivered'
  AND CAST(o.order_delivered_customer_date AS DATE) > CAST(o.order_estimated_delivery_date AS DATE);

