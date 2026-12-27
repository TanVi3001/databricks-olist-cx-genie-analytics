# Databricks notebook source
# MAGIC %md
# MAGIC # Tạo 5 Genie Agent bằng code
# MAGIC
# MAGIC Mỗi agent có sẵn: bảng, join, measure, filter, field, quy tắc chung, Example SQL và 5 câu benchmark.
# MAGIC
# MAGIC | Agent | Phòng nào dùng |
# MAGIC |---|---|
# MAGIC | Olist Sales | Sếp, kinh doanh |
# MAGIC | Olist Retention | CRM, Marketing |
# MAGIC | Olist Logistics | Vận hành |
# MAGIC | Olist CX | Chăm sóc khách hàng |
# MAGIC | Olist Seller | Quản lý sàn |
# MAGIC
# MAGIC

# COMMAND ----------

GHI_DE = False           # True: ghi đè cấu hình của agent đã có cùng tên. Phần bạn tự khai báo trong agent đó sẽ mất
TAO_BAN_CHUA_DAY = False # True: tạo thêm 4 bản "(chưa dạy)" chỉ có bảng, để demo trước và sau
HOI_THU = True           # True: hỏi thử mỗi agent 1 câu và so với đáp án

CATALOG_SCHEMA = "workspace.olist"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 1. Khai báo 5 agent

# COMMAND ----------

# MAGIC %md
# MAGIC ### Agent 1. Olist Sales: Doanh thu, đơn hàng, ngành hàng và thanh toán

# COMMAND ----------

SALES = dict(
  ten = "Olist Sales",
  mo_ta = "Doanh thu, đơn hàng, ngành hàng và thanh toán",
  bang = ['orders', 'order_items', 'customers', 'products', 'category_translation', 'order_payments'],
  # (bảng trái, bảng phải, cột nối, quan hệ)
  join = [('order_items', 'orders', 'order_id', 'N-1'), ('order_items', 'products', 'product_id', 'N-1'), ('products', 'category_translation', 'product_category_name', 'N-1'), ('orders', 'customers', 'customer_id', '1-1'), ('order_payments', 'orders', 'order_id', 'N-1')],
  # Mỗi dòng: Name, Code, Synonyms, Instructions
  measure = [
    ("Doanh thu",
     "SUM(order_items.price)",
     "revenue, sales, doanh số",
     "Luôn kèm filter Đơn đã giao. Không cộng freight_value, không dùng payment_value."),
    ("Số đơn",
     "COUNT(DISTINCT orders.order_id)",
     "orders, lượng đơn",
     "Phải DISTINCT vì 1 đơn có nhiều dòng sản phẩm."),
    ("Giá trị đơn trung bình",
     "SUM(order_items.price) / NULLIF(COUNT(DISTINCT order_items.order_id), 0)",
     "AOV, giá trị giỏ hàng",
     "Luôn kèm filter Đơn đã giao. Không dùng AVG(price), vì đó là giá trung bình của 1 sản phẩm."),
    ("Số sản phẩm bán",
     "COUNT(order_items.order_item_id)",
     "số lượng bán, units",
     "Mỗi dòng order_items là 1 sản phẩm."),
    ("Tiền thanh toán",
     "SUM(order_payments.payment_value)",
     "payment value",
     "Chỉ dùng cho câu hỏi về thanh toán. Không join với order_items."),
],
  filter = [
    ("Đơn đã giao",
     "orders.order_status = 'delivered'",
     "delivered, đơn thành công",
     "Mặc định cho mọi câu hỏi doanh thu."),
    ("Kỳ phân tích chuẩn",
     "orders.order_purchase_timestamp >= '2017-01-01' AND orders.order_purchase_timestamp < '2018-09-01'",
     "kỳ mặc định",
     "Chỉ dùng khi so sánh theo tháng hoặc quý mà người hỏi không nêu thời gian."),
    ("Trả góp",
     "order_payments.payment_installments > 1",
     "installment, trả nhiều kỳ",
     "Chỉ dùng cho câu hỏi về thanh toán."),
],
  field = [
    ("Tháng đặt hàng",
     "DATE_TRUNC('MONTH', orders.order_purchase_timestamp)",
     "tháng, month",
     "Trục thời gian mặc định."),
    ("Quý đặt hàng",
     "DATE_TRUNC('QUARTER', orders.order_purchase_timestamp)",
     "quý, quarter",
     "Dùng khi hỏi theo quý."),
    ("Ngành hàng",
     "COALESCE(category_translation.product_category_name_english, 'unknown')",
     "category, danh mục",
     "LEFT JOIN category_translation để không mất ngành chưa có bản dịch."),
    ("Nhóm giá",
     "CASE WHEN order_items.price < 50 THEN '1. Dưới 50' WHEN order_items.price < 150 THEN '2. 50 đến dưới 150' ELSE '3. Từ 150' END",
     "phân khúc giá",
     "Theo giá từng sản phẩm, đơn vị BRL."),
],
  # Quy tắc chung (tab Text)
  text = """Trả lời bằng tiếng Việt, ngắn gọn. Luôn nêu kỳ thời gian và định nghĩa đã dùng.
Tiền tệ là BRL.
Không join order_items với order_payments trong cùng một câu cộng tiền.""",
  example_sql = {
    "Doanh thu và số đơn theo tháng (đơn đã giao)": """
SELECT
  DATE_TRUNC('MONTH', o.order_purchase_timestamp) AS month,
  COUNT(DISTINCT o.order_id)                      AS orders,
  ROUND(SUM(i.price), 2)                          AS revenue
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i ON o.order_id = i.order_id
WHERE o.order_status = 'delivered'
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
GROUP BY 1
ORDER BY 1
""",
    "Top 10 ngành hàng theo doanh thu": """
SELECT
  COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
  COUNT(DISTINCT o.order_id) AS orders,
  ROUND(SUM(i.price), 2)     AS revenue
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i         ON o.order_id = i.order_id
JOIN workspace.olist.products p            ON i.product_id = p.product_id
LEFT JOIN workspace.olist.category_translation t ON p.product_category_name = t.product_category_name
WHERE o.order_status = 'delivered'
GROUP BY 1
ORDER BY revenue DESC
LIMIT 10
""",
    "Cơ cấu phương thức thanh toán": """
SELECT
  payment_type,
  COUNT(DISTINCT order_id)    AS orders,
  ROUND(SUM(payment_value), 2) AS payment_value,
  ROUND(100 * SUM(payment_value) / SUM(SUM(payment_value)) OVER (), 1) AS pct_value
FROM workspace.olist.order_payments
GROUP BY 1
ORDER BY payment_value DESC
""",
},
  benchmark = {
    "Tổng doanh thu năm 2017 là bao nhiêu?": """
SELECT ROUND(SUM(i.price), 2) AS doanh_thu
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i ON o.order_id = i.order_id
WHERE o.order_status = 'delivered' AND YEAR(o.order_purchase_timestamp) = 2017
""",
    "Giá trị đơn trung bình từ trước đến nay là bao nhiêu?": """
SELECT ROUND(SUM(i.price) / COUNT(DISTINCT o.order_id), 2) AS gia_tri_don_tb
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i ON o.order_id = i.order_id
WHERE o.order_status = 'delivered'
""",
    "Ba ngành hàng có doanh thu cao nhất từ trước đến nay?": """
SELECT COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS nganh_hang,
       ROUND(SUM(i.price), 2) AS doanh_thu
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i ON o.order_id = i.order_id
JOIN workspace.olist.products p ON i.product_id = p.product_id
LEFT JOIN workspace.olist.category_translation t ON p.product_category_name = t.product_category_name
WHERE o.order_status = 'delivered'
GROUP BY 1
ORDER BY doanh_thu DESC
LIMIT 3
""",
    "Tháng nào năm 2018 có doanh thu cao nhất?": """
SELECT CAST(DATE_TRUNC('MONTH', o.order_purchase_timestamp) AS DATE) AS thang,
       ROUND(SUM(i.price), 2) AS doanh_thu
FROM workspace.olist.orders o
JOIN workspace.olist.order_items i ON o.order_id = i.order_id
WHERE o.order_status = 'delivered' AND YEAR(o.order_purchase_timestamp) = 2018
GROUP BY 1
ORDER BY doanh_thu DESC
LIMIT 1
""",
    "Phương thức thanh toán nào chiếm nhiều tiền nhất, bao nhiêu phần trăm?": """
SELECT payment_type,
       ROUND(SUM(payment_value), 2) AS tien_thanh_toan,
       ROUND(100 * SUM(payment_value) / SUM(SUM(payment_value)) OVER (), 1) AS pct
FROM workspace.olist.order_payments
GROUP BY 1
ORDER BY tien_thanh_toan DESC
LIMIT 1
""",
},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Agent 2. Olist Retention: Khách có quay lại mua không

# COMMAND ----------

RETENTION = dict(
  ten = "Olist Retention",
  mo_ta = "Khách có quay lại mua không",
  bang = ['v_customer_summary'],
  # (bảng trái, bảng phải, cột nối, quan hệ)
  join = [],
  # Mỗi dòng: Name, Code, Synonyms, Instructions
  measure = [
    ("Số khách hàng",
     "COUNT(DISTINCT v_customer_summary.customer_unique_id)",
     "customers, số người mua",
     "Khách có ít nhất 1 đơn hợp lệ."),
    ("Số khách mua lại",
     "COUNT_IF(v_customer_summary.valid_orders >= 2)",
     "repeat customers, khách quay lại",
     "Khách có từ 2 đơn hợp lệ."),
    ("Tỷ lệ mua lại",
     "COUNT_IF(v_customer_summary.valid_orders >= 2) / NULLIF(COUNT(*), 0)",
     "repeat rate, tỷ lệ quay lại",
     "Không kèm filter Khách mua lại, vì sẽ luôn ra 100%. Hiển thị dạng %."),
    ("Tỷ lệ quay lại 180 ngày",
     "COUNT_IF(v_customer_summary.second_order_ts <= v_customer_summary.first_order_ts + INTERVAL 180 DAYS) / NULLIF(COUNT(*), 0)",
     "retention 180 ngày",
     "Luôn kèm filter Đủ 180 ngày theo dõi. Dùng để so sánh cohort."),
    ("Chi tiêu trung bình mỗi khách",
     "AVG(v_customer_summary.total_spent)",
     "average spend, giá trị khách",
     "Chỉ tính tiền của đơn delivered."),
    ("Số ngày đến đơn thứ hai (trung vị)",
     "MEDIAN(DATEDIFF(DAY, CAST(v_customer_summary.first_order_ts AS DATE), CAST(v_customer_summary.second_order_ts AS DATE)))",
     "bao lâu quay lại",
     "Khách mua 1 lần có giá trị NULL nên tự động bị bỏ qua."),
],
  filter = [
    ("Khách mua lại",
     "v_customer_summary.valid_orders >= 2",
     "khách quay lại",
     "Dùng để xem đặc điểm nhóm này, không dùng khi tính tỷ lệ."),
    ("Đủ 180 ngày theo dõi",
     "v_customer_summary.first_order_ts >= '2017-01-01' AND v_customer_summary.first_order_ts < '2018-03-01'",
     "cohort đủ dữ liệu",
     "Khách mới gần cuối kỳ chưa đủ thời gian để quay lại."),
],
  field = [
    ("Tháng cohort",
     "DATE_TRUNC('MONTH', v_customer_summary.first_order_ts)",
     "cohort, tháng mua đầu",
     "Theo đơn hợp lệ đầu tiên."),
    ("Nhóm số đơn",
     "CASE WHEN v_customer_summary.valid_orders = 1 THEN '1 đơn' WHEN v_customer_summary.valid_orders = 2 THEN '2 đơn' ELSE '3 đơn trở lên' END",
     "tần suất mua",
     ""),
    ("Bang của khách",
     "v_customer_summary.first_order_state",
     "state, khu vực",
     "Bang ở đơn đầu tiên."),
],
  # Quy tắc chung (tab Text)
  text = """Khách hàng = customer_unique_id. Không bao giờ đếm khách bằng customer_id.
Olist có tỷ lệ mua lại rất thấp, chỉ vài phần trăm. Đây là đặc điểm thật, không phải lỗi.
Trả lời bằng tiếng Việt.""",
  example_sql = {
    "Có bao nhiêu khách hàng thật và tỷ lệ khách mua lại": """
SELECT
  COUNT(*)                     AS customers,
  COUNT_IF(valid_orders >= 2)  AS repeat_customers,
  ROUND(100 * COUNT_IF(valid_orders >= 2) / COUNT(*), 2) AS repeat_rate_pct
FROM workspace.olist.v_customer_summary
""",
    "Cohort: khách mua lần đầu theo tháng, bao nhiêu % quay lại trong 180 ngày": """
SELECT
  DATE_TRUNC('MONTH', first_order_ts) AS cohort_month,
  COUNT(*) AS new_customers,
  COUNT_IF(second_order_ts <= first_order_ts + INTERVAL 180 DAYS) AS returned_180d,
  ROUND(100 * COUNT_IF(second_order_ts <= first_order_ts + INTERVAL 180 DAYS) / COUNT(*), 2) AS return_rate_180d_pct
FROM workspace.olist.v_customer_summary
WHERE first_order_ts >= '2017-01-01' AND first_order_ts < '2018-03-01'
GROUP BY 1
ORDER BY 1
""",
    "Khách mua lại chi tiêu nhiều hơn khách mua 1 lần bao nhiêu": """
SELECT
  CASE WHEN valid_orders >= 2 THEN 'Mua lại (2+ đơn)' ELSE 'Mua 1 lần' END AS customer_type,
  COUNT(*)                   AS customers,
  ROUND(AVG(total_spent), 2) AS avg_spent
FROM workspace.olist.v_customer_summary
GROUP BY 1
""",
},
  benchmark = {
    "Có bao nhiêu khách hàng?": """
SELECT COUNT(DISTINCT customer_unique_id) AS so_khach
FROM workspace.olist.v_customer_summary
""",
    "Tỷ lệ khách mua lại là bao nhiêu phần trăm?": """
SELECT ROUND(100 * COUNT_IF(valid_orders >= 2) / COUNT(*), 2) AS ty_le_mua_lai_pct
FROM workspace.olist.v_customer_summary
""",
    "Khách mua đơn thứ hai sau bao nhiêu ngày, tính theo trung vị?": """
SELECT MEDIAN(DATEDIFF(DAY, CAST(first_order_ts AS DATE), CAST(second_order_ts AS DATE))) AS so_ngay_trung_vi
FROM workspace.olist.v_customer_summary
""",
    "Cohort tháng nào quay lại tốt nhất trong 180 ngày?": """
SELECT CAST(DATE_TRUNC('MONTH', first_order_ts) AS DATE) AS cohort,
       COUNT(*) AS so_khach,
       ROUND(100 * COUNT_IF(second_order_ts <= first_order_ts + INTERVAL 180 DAYS) / COUNT(*), 2) AS quay_lai_180_ngay_pct
FROM workspace.olist.v_customer_summary
WHERE first_order_ts >= '2017-01-01' AND first_order_ts < '2018-03-01'
GROUP BY 1
ORDER BY quay_lai_180_ngay_pct DESC
LIMIT 1
""",
    "Khách mua lại chi tiêu trung bình bao nhiêu, so với khách chỉ mua một lần?": """
SELECT CASE WHEN valid_orders >= 2 THEN 'Mua lại' ELSE 'Mua 1 lần' END AS nhom_khach,
       COUNT(*) AS so_khach,
       ROUND(AVG(total_spent), 2) AS chi_tieu_tb
FROM workspace.olist.v_customer_summary
GROUP BY 1
ORDER BY chi_tieu_tb DESC
""",
},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Agent 3. Olist Logistics: Giao hàng nhanh hay chậm, bang nào trễ

# COMMAND ----------

LOGISTICS = dict(
  ten = "Olist Logistics",
  mo_ta = "Giao hàng nhanh hay chậm, bang nào trễ",
  bang = ['orders', 'customers', 'order_items', 'sellers'],
  # (bảng trái, bảng phải, cột nối, quan hệ)
  join = [('orders', 'customers', 'customer_id', '1-1'), ('order_items', 'orders', 'order_id', 'N-1'), ('order_items', 'sellers', 'seller_id', 'N-1')],
  # Mỗi dòng: Name, Code, Synonyms, Instructions
  measure = [
    ("Số đơn đã giao",
     "COUNT(DISTINCT orders.order_id)",
     "delivered orders",
     "Luôn kèm filter Đã giao, có ngày nhận."),
    ("Thời gian giao trung bình",
     "AVG(DATEDIFF(DAY, CAST(orders.order_purchase_timestamp AS DATE), CAST(orders.order_delivered_customer_date AS DATE)))",
     "delivery days, giao mấy ngày",
     "Từ ngày đặt đến ngày nhận. Không join order_items, vì đơn nhiều sản phẩm sẽ bị tính lặp."),
    ("Tỷ lệ giao trễ",
     "AVG(CASE WHEN CAST(orders.order_delivered_customer_date AS DATE) > CAST(orders.order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END)",
     "late rate, % trễ",
     "So với ngày dự kiến, không so với ngày đặt. Luôn kèm filter Đã giao, có ngày nhận. Không join order_items."),
    ("Tỷ lệ phí ship",
     "SUM(order_items.freight_value) / NULLIF(SUM(order_items.price), 0)",
     "freight ratio",
     "Tổng chia tổng, không lấy trung bình của từng tỷ lệ."),
],
  filter = [
    ("Đã giao, có ngày nhận",
     "orders.order_status = 'delivered' AND orders.order_delivered_customer_date IS NOT NULL",
     "đơn hoàn tất",
     "Bắt buộc với mọi câu hỏi về thời gian giao."),
    ("Giao trễ",
     "CAST(orders.order_delivered_customer_date AS DATE) > CAST(orders.order_estimated_delivery_date AS DATE)",
     "late, quá hạn",
     "Dùng để liệt kê đơn trễ, không dùng khi tính tỷ lệ."),
],
  field = [
    ("Tháng đặt hàng",
     "DATE_TRUNC('MONTH', orders.order_purchase_timestamp)",
     "tháng, month",
     ""),
    ("Bang nhận hàng",
     "customers.customer_state",
     "state, bang của khách",
     "Mặc định khi hỏi \"bang nào\"."),
    ("Mức độ trễ",
     "CASE WHEN DATEDIFF(DAY, CAST(orders.order_estimated_delivery_date AS DATE), CAST(orders.order_delivered_customer_date AS DATE)) <= 0 THEN '1. Đúng hạn' WHEN DATEDIFF(DAY, CAST(orders.order_estimated_delivery_date AS DATE), CAST(orders.order_delivered_customer_date AS DATE)) <= 7 THEN '2. Trễ 1 đến 7 ngày' ELSE '3. Trễ trên 7 ngày' END",
     "nhóm trễ",
     "Luôn kèm filter Đã giao, có ngày nhận; thiếu filter, đơn chưa giao sẽ rơi vào nhóm 3."),
],
  # Quy tắc chung (tab Text)
  text = """Giao trễ = ngày nhận sau ngày dự kiến, so theo ngày, không so theo giờ.
Khi hỏi theo bang, mặc định là bang của khách nhận hàng.
Trả lời bằng tiếng Việt, luôn kèm số đơn.""",
  example_sql = {
    "Tỷ lệ giao trễ và số ngày giao trung bình theo tháng": """
SELECT
  DATE_TRUNC('MONTH', order_purchase_timestamp) AS month,
  COUNT(*) AS delivered_orders,
  ROUND(AVG(DATEDIFF(DAY, CAST(order_purchase_timestamp AS DATE), CAST(order_delivered_customer_date AS DATE))), 1) AS avg_delivery_days,
  ROUND(100 * AVG(CASE WHEN CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS late_pct
FROM workspace.olist.orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND order_purchase_timestamp >= '2017-01-01'
  AND order_purchase_timestamp <  '2018-09-01'
GROUP BY 1
ORDER BY 1
""",
    "Thời gian giao và tỷ lệ trễ theo bang của khách hàng": """
SELECT
  c.customer_state,
  COUNT(*) AS delivered_orders,
  ROUND(AVG(DATEDIFF(DAY, CAST(o.order_purchase_timestamp AS DATE), CAST(o.order_delivered_customer_date AS DATE))), 1) AS avg_delivery_days,
  ROUND(100 * AVG(CASE WHEN CAST(o.order_delivered_customer_date AS DATE) > CAST(o.order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS late_pct
FROM workspace.olist.orders o
JOIN workspace.olist.customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY 1
ORDER BY late_pct DESC
""",
    "Giao nội bang và liên bang khác nhau thế nào": """
WITH order_route AS (
  SELECT DISTINCT o.order_id,
         CASE WHEN s.seller_state = c.customer_state THEN 'Cùng bang' ELSE 'Khác bang' END AS route,
         o.order_purchase_timestamp, o.order_delivered_customer_date, o.order_estimated_delivery_date
  FROM workspace.olist.orders o
  JOIN workspace.olist.customers c   ON o.customer_id = c.customer_id
  JOIN workspace.olist.order_items i ON o.order_id = i.order_id
  JOIN workspace.olist.sellers s     ON i.seller_id = s.seller_id
  WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
)
SELECT
  route,
  COUNT(*) AS orders,
  ROUND(AVG(DATEDIFF(DAY, CAST(order_purchase_timestamp AS DATE), CAST(order_delivered_customer_date AS DATE))), 1) AS avg_delivery_days,
  ROUND(100 * AVG(CASE WHEN CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS late_pct
FROM order_route
GROUP BY 1
""",
},
  benchmark = {
    "Thời gian giao hàng trung bình là bao nhiêu ngày?": """
SELECT ROUND(AVG(DATEDIFF(DAY, CAST(order_purchase_timestamp AS DATE), CAST(order_delivered_customer_date AS DATE))), 1) AS so_ngay_tb
FROM workspace.olist.orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
""",
    "Tỷ lệ giao trễ là bao nhiêu phần trăm?": """
SELECT ROUND(100 * AVG(CASE WHEN CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS ty_le_tre_pct
FROM workspace.olist.orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
""",
    "Bang nào có tỷ lệ giao trễ cao nhất?": """
SELECT c.customer_state, COUNT(*) AS so_don,
       ROUND(100 * AVG(CASE WHEN CAST(o.order_delivered_customer_date AS DATE) > CAST(o.order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS ty_le_tre_pct
FROM workspace.olist.orders o
JOIN workspace.olist.customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
GROUP BY 1
ORDER BY ty_le_tre_pct DESC
LIMIT 1
""",
    "Có bao nhiêu đơn giao trễ trên 7 ngày?": """
SELECT COUNT(*) AS so_don
FROM workspace.olist.orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
  AND DATEDIFF(DAY, CAST(order_estimated_delivery_date AS DATE), CAST(order_delivered_customer_date AS DATE)) > 7
""",
    "Tháng nào từ 01/2017 đến 08/2018 có tỷ lệ giao trễ cao nhất?": """
SELECT CAST(DATE_TRUNC('MONTH', order_purchase_timestamp) AS DATE) AS thang,
       ROUND(100 * AVG(CASE WHEN CAST(order_delivered_customer_date AS DATE) > CAST(order_estimated_delivery_date AS DATE) THEN 1 ELSE 0 END), 1) AS ty_le_tre_pct
FROM workspace.olist.orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
  AND order_purchase_timestamp >= '2017-01-01' AND order_purchase_timestamp < '2018-09-01'
GROUP BY 1
ORDER BY ty_le_tre_pct DESC
LIMIT 1
""",
},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Agent 4. Olist CX: Khách chê điều gì, phòng nào xử lý

# COMMAND ----------

CX = dict(
  ten = "Olist CX",
  mo_ta = "Khách chê điều gì, phòng nào xử lý",
  bang = ['review_reasons', 'v_review_category'],
  # (bảng trái, bảng phải, cột nối, quan hệ)
  join = [],
  # Mỗi dòng: Name, Code, Synonyms, Instructions
  measure = [
    ("Số đánh giá",
     "COUNT(review_reasons.review_score)",
     "reviews, lượt đánh giá",
     ""),
    ("Điểm trung bình",
     "AVG(review_reasons.review_score)",
     "average score, số sao",
     "Không dùng khi chia theo ngành hàng."),
    ("Tỷ lệ đánh giá xấu",
     "AVG(CASE WHEN review_reasons.is_bad THEN 1 ELSE 0 END)",
     "bad review rate, % chê",
     "Xấu là 1 đến 2 sao. Không kèm filter Đánh giá xấu."),
    ("Tỷ lệ có bình luận",
     "AVG(CASE WHEN review_reasons.has_comment THEN 1 ELSE 0 END)",
     "comment rate",
     ""),
    ("Tỷ lệ tìm được lý do",
     "AVG(CASE WHEN review_reasons.main_reason = 'Chưa rõ (cần đọc tay)' THEN 0 ELSE 1 END)",
     "% có lý do",
     "Luôn kèm filter Bình luận xấu."),
    ("Đã giao nhưng khách chưa nhận",
     "COUNT_IF(review_reasons.is_bad AND review_reasons.order_status = 'delivered' AND review_reasons.chua_nhan_hang)",
     "than chưa nhận hàng",
     "Hệ thống ghi delivered nhưng khách viết chưa nhận. Không gọi là đơn thất lạc: phần lớn viết trước khi hàng tới."),
    ("Điểm trung bình theo ngành",
     "AVG(v_review_category.review_score)",
     "điểm ngành hàng",
     "Chỉ dùng khi chia theo Ngành hàng."),
    ("Tỷ lệ đánh giá xấu theo ngành",
     "AVG(CASE WHEN v_review_category.review_score <= 2 THEN 1 ELSE 0 END)",
     "ngành bị chê",
     "Chỉ dùng khi chia theo Ngành hàng."),
],
  filter = [
    ("Đánh giá xấu",
     "review_reasons.is_bad",
     "chê, không hài lòng",
     "Dùng để đếm và đọc bình luận, không dùng khi tính tỷ lệ xấu."),
    ("Bình luận xấu",
     "review_reasons.is_bad AND review_reasons.has_comment",
     "lời chê, bình luận chê",
     "Bắt buộc khi hỏi khách chê gì, vì không viết gì thì không có lý do."),
    ("Đã giao, có ngày nhận",
     "review_reasons.order_status = 'delivered' AND review_reasons.is_late IS NOT NULL",
     "đơn hoàn tất",
     "Bắt buộc khi so sánh giao trễ với đúng hạn."),
],
  field = [
    ("Lý do chê",
     "review_reasons.main_reason",
     "lý do, nguyên nhân, phàn nàn",
     "Luôn kèm filter Bình luận xấu. Gán bằng từ khoá nên có sai số."),
    ("Phòng phụ trách",
     "review_reasons.owner_team",
     "phòng ban, ai xử lý",
     ""),
    ("Tháng đặt hàng",
     "review_reasons.order_month",
     "tháng, month",
     ""),
    ("Bang của khách",
     "review_reasons.customer_state",
     "state, khu vực",
     ""),
    ("Nhóm điểm",
     "CASE WHEN review_reasons.review_score <= 2 THEN 'Xấu' WHEN review_reasons.review_score = 3 THEN 'Trung bình' ELSE 'Tốt' END",
     "mức hài lòng",
     ""),
    ("Tình trạng giao",
     "CASE WHEN review_reasons.is_late = 1 THEN 'Giao trễ' WHEN review_reasons.is_late = 0 THEN 'Đúng hạn' ELSE 'Chưa có ngày nhận' END",
     "giao trễ hay đúng hạn",
     "Tách riêng đơn chưa có ngày nhận để không tính nhầm vào Đúng hạn."),
    ("Ngành hàng",
     "v_review_category.category",
     "category, danh mục",
     "Lấy từ view, không join order_items."),
],
  # Quy tắc chung (tab Text)
  text = """Đánh giá xấu = 1 đến 2 sao, tức is_bad = TRUE.
Lý do chê được gán bằng từ khoá nên có sai số. Khi trả lời về lý do, nhắc điều này và nêu tỷ lệ "Chưa rõ".
Trả lời bằng tiếng Việt.""",
  example_sql = {
    "Giao trễ ảnh hưởng thế nào đến điểm đánh giá": """
SELECT
  CASE WHEN is_late = 1 THEN 'Giao trễ' ELSE 'Đúng hạn' END AS delivery_status,
  COUNT(*) AS reviews,
  ROUND(AVG(review_score), 2) AS avg_score,
  ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1) AS bad_review_pct
FROM workspace.olist.review_reasons
WHERE order_status = 'delivered' AND is_late IS NOT NULL
GROUP BY 1
""",
    "Ngành hàng có tỷ lệ đánh giá xấu cao nhất (ít nhất 300 đánh giá)": """
SELECT
  category,
  COUNT(*) AS reviews,
  ROUND(AVG(review_score), 2) AS avg_score,
  ROUND(100 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS bad_review_pct
FROM workspace.olist.v_review_category
GROUP BY 1
HAVING COUNT(*) >= 300
ORDER BY bad_review_pct DESC
LIMIT 10
""",
    "Lý do chính khiến khách chấm xấu": """
SELECT main_reason, owner_team, COUNT(*) AS bad_reviews,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM workspace.olist.review_reasons
WHERE is_bad AND has_comment
GROUP BY 1, 2
ORDER BY 3 DESC
""",
    "Đơn hệ thống ghi \"đã giao\" nhưng khách nói chưa nhận được hàng": """
SELECT
  COUNT(*)                                             AS ghost_orders,
  SUM(CASE WHEN is_late = 0 THEN 1 ELSE 0 END)         AS ghost_on_time,
  SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END)         AS ghost_late
FROM workspace.olist.review_reasons
WHERE is_bad AND order_status = 'delivered' AND chua_nhan_hang
""",
},
  benchmark = {
    "Tỷ lệ đánh giá xấu là bao nhiêu phần trăm?": """
SELECT ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1) AS ty_le_xau_pct
FROM workspace.olist.review_reasons
""",
    "Trong các đơn đã giao, tỷ lệ đánh giá xấu của đơn giao trễ so với đơn đúng hạn?": """
SELECT CASE WHEN is_late = 1 THEN 'Giao trễ' ELSE 'Đúng hạn' END AS tinh_trang,
       ROUND(100 * AVG(CASE WHEN is_bad THEN 1 ELSE 0 END), 1) AS ty_le_xau_pct
FROM workspace.olist.review_reasons
WHERE order_status = 'delivered' AND is_late IS NOT NULL
GROUP BY 1
ORDER BY ty_le_xau_pct DESC
""",
    "Ba lý do khách chê nhiều nhất, không tính nhóm chưa rõ?": """
SELECT main_reason, COUNT(*) AS so_review
FROM workspace.olist.review_reasons
WHERE is_bad AND has_comment AND main_reason <> 'Chưa rõ (cần đọc tay)'
GROUP BY 1
ORDER BY so_review DESC
LIMIT 3
""",
    "Khách ở bang RJ chê điều gì nhiều nhất, chiếm bao nhiêu phần trăm bình luận xấu của bang?": """
SELECT main_reason, COUNT(*) AS so_review,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM workspace.olist.review_reasons
WHERE is_bad AND has_comment AND customer_state = 'RJ'
GROUP BY 1
ORDER BY so_review DESC
LIMIT 1
""",
    "Bao nhiêu đánh giá xấu nói chưa nhận được hàng dù hệ thống ghi đã giao?": """
SELECT COUNT(*) AS so_review
FROM workspace.olist.review_reasons
WHERE is_bad AND order_status = 'delivered' AND chua_nhan_hang
""",
},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Agent 5. Olist Seller: Người bán nào tốt, người bán nào bị chê

# COMMAND ----------

SELLER = dict(
  ten = "Olist Seller",
  mo_ta = "Người bán nào tốt, người bán nào bị chê",
  bang = ['order_items', 'orders', 'sellers', 'v_seller_review'],
  # (bảng trái, bảng phải, cột nối, quan hệ)
  join = [('order_items', 'orders', 'order_id', 'N-1'), ('order_items', 'sellers', 'seller_id', 'N-1'), ('v_seller_review', 'sellers', 'seller_id', 'N-1')],
  # Mỗi dòng: Name, Code, Synonyms, Instructions
  measure = [
    ("Doanh thu người bán",
     "SUM(order_items.price)",
     "seller revenue, doanh số shop",
     "Luôn kèm filter Đơn đã giao. Không join v_seller_review trong cùng bước tính."),
    ("Số người bán hoạt động",
     "COUNT(DISTINCT order_items.seller_id)",
     "active sellers, số shop",
     "Người bán có đơn trong kỳ. Không đếm từ bảng sellers."),
    ("Doanh thu trung bình mỗi người bán",
     "SUM(order_items.price) / NULLIF(COUNT(DISTINCT order_items.seller_id), 0)",
     "revenue per seller",
     "Luôn kèm filter Đơn đã giao."),
    ("Điểm người bán",
     "AVG(v_seller_review.review_score)",
     "seller score, điểm shop",
     "Không join order_items, vì đơn nhiều sản phẩm sẽ bị tính lặp."),
    ("Tỷ lệ đánh giá xấu của người bán",
     "AVG(CASE WHEN v_seller_review.review_score <= 2 THEN 1 ELSE 0 END)",
     "shop bị chê",
     "Khi xếp hạng, chỉ xét người bán có ít nhất 50 review."),
],
  filter = [
    ("Đơn đã giao",
     "orders.order_status = 'delivered'",
     "delivered",
     "Mặc định cho câu hỏi doanh thu."),
],
  field = [
    ("Người bán",
     "order_items.seller_id",
     "shop, seller",
     "Hiển thị kèm thành phố và bang."),
    ("Bang người bán",
     "sellers.seller_state",
     "seller state",
     "Khác với bang của khách."),
    ("Tháng đặt hàng",
     "DATE_TRUNC('MONTH', orders.order_purchase_timestamp)",
     "tháng, month",
     ""),
],
  # Quy tắc chung (tab Text)
  text = """Khi xếp hạng người bán theo đánh giá, chỉ xét người bán có ít nhất 50 review và nói rõ điều này.
Trả lời bằng tiếng Việt.""",
  example_sql = {
    "Top 10 người bán theo doanh thu, kèm điểm đánh giá": """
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
  sr.seller_id, s.seller_city, s.seller_state, sr.orders,
  ROUND(sr.revenue, 2) AS revenue,
  ROUND(ss.avg_score, 2) AS avg_score
FROM seller_rev sr
JOIN workspace.olist.sellers s ON sr.seller_id = s.seller_id
LEFT JOIN seller_score ss       ON sr.seller_id = ss.seller_id
ORDER BY sr.revenue DESC
LIMIT 10
""",
    "Top 10% người bán chiếm bao nhiêu % doanh thu": """
WITH seller_rev AS (
  SELECT i.seller_id, SUM(i.price) AS revenue
  FROM workspace.olist.order_items i
  JOIN workspace.olist.orders o ON i.order_id = o.order_id
  WHERE o.order_status = 'delivered'
  GROUP BY 1
),
ranked AS (
  SELECT seller_id, revenue, NTILE(10) OVER (ORDER BY revenue DESC) AS decile
  FROM seller_rev
)
SELECT decile,
       COUNT(*) AS sellers,
       ROUND(SUM(revenue), 2) AS revenue,
       ROUND(100 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS pct_revenue
FROM ranked
GROUP BY 1
ORDER BY 1
""",
    "Người bán có tỷ lệ đánh giá xấu cao (ít nhất 50 review)": """
SELECT
  seller_id,
  COUNT(*) AS reviews,
  ROUND(AVG(review_score), 2) AS avg_score,
  ROUND(100 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS bad_review_pct
FROM workspace.olist.v_seller_review
GROUP BY 1
HAVING COUNT(*) >= 50
ORDER BY bad_review_pct DESC
LIMIT 10
""",
},
  benchmark = {
    "Có bao nhiêu người bán đã có đơn giao thành công?": """
SELECT COUNT(DISTINCT i.seller_id) AS so_nguoi_ban
FROM workspace.olist.order_items i
JOIN workspace.olist.orders o ON i.order_id = o.order_id
WHERE o.order_status = 'delivered'
""",
    "Người bán nào có doanh thu cao nhất?": """
SELECT i.seller_id, s.seller_city, s.seller_state, ROUND(SUM(i.price), 2) AS doanh_thu
FROM workspace.olist.order_items i
JOIN workspace.olist.orders o ON i.order_id = o.order_id
JOIN workspace.olist.sellers s ON i.seller_id = s.seller_id
WHERE o.order_status = 'delivered'
GROUP BY 1, 2, 3
ORDER BY doanh_thu DESC
LIMIT 1
""",
    "Top 10% người bán chiếm bao nhiêu phần trăm doanh thu?": """
WITH seller_rev AS (
  SELECT i.seller_id, SUM(i.price) AS revenue
  FROM workspace.olist.order_items i
  JOIN workspace.olist.orders o ON i.order_id = o.order_id
  WHERE o.order_status = 'delivered'
  GROUP BY 1
),
ranked AS (
  SELECT revenue, NTILE(10) OVER (ORDER BY revenue DESC) AS decile
  FROM seller_rev
)
SELECT ROUND(100 * SUM(CASE WHEN decile = 1 THEN revenue ELSE 0 END) / SUM(revenue), 1) AS pct_doanh_thu
FROM ranked
""",
    "Trong các người bán có ít nhất 50 review, ai có tỷ lệ đánh giá xấu cao nhất?": """
SELECT seller_id, COUNT(*) AS so_review,
       ROUND(100 * AVG(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END), 1) AS ty_le_xau_pct
FROM workspace.olist.v_seller_review
GROUP BY 1
HAVING COUNT(*) >= 50
ORDER BY ty_le_xau_pct DESC
LIMIT 1
""",
    "Bang nào có nhiều người bán đã giao hàng thành công nhất?": """
SELECT s.seller_state, COUNT(DISTINCT i.seller_id) AS so_nguoi_ban
FROM workspace.olist.order_items i
JOIN workspace.olist.orders o ON i.order_id = o.order_id
JOIN workspace.olist.sellers s ON i.seller_id = s.seller_id
WHERE o.order_status = 'delivered'
GROUP BY 1
ORDER BY so_nguoi_ban DESC
LIMIT 1
""",
},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 2. Tạo agent

# COMMAND ----------

import json, re, time, unicodedata
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
API = "/api/2.0/genie/spaces"
QUAN_HE = {"N-1": "MANY_TO_ONE", "1-1": "ONE_TO_ONE"}


def ma_cot(ten):
    """'Tỷ lệ giao trễ' -> 'ty_le_giao_tre'"""
    s = unicodedata.normalize("NFD", ten.replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def dong(sql):
    """Tách SQL thành từng dòng, giữ dấu xuống dòng"""
    return sql.strip().splitlines(keepends=True)


def dong_goi(a):
    """Đổi phần khai báo thành định dạng mà Genie API cần"""
    dem = [0]
    def ma():  # mỗi mục cần một mã 32 ký tự, theo thứ tự tăng dần
        dem[0] += 1
        return "01f0a1b2c3d4" + format(dem[0], "020x")

    def khai_bao(ds, can_alias):
        ket_qua = []
        for ten, code, dong_nghia, huong_dan in ds:
            m = {"id": ma(), "display_name": ten, "sql": [code]}
            if can_alias:
                m["alias"] = ma_cot(ten)
            if dong_nghia:
                m["synonyms"] = [x.strip() for x in dong_nghia.split(",")]
            if huong_dan:
                m["instruction"] = [huong_dan]
            ket_qua.append(m)
        return ket_qua

    day_du = lambda b: f"{CATALOG_SCHEMA}.{b}"
    goi = {
        "version": 2,
        "data_sources": {"tables": [{"identifier": day_du(b)} for b in sorted(a["bang"])]},
    }
    if "measure" not in a:  # bản chưa dạy: chỉ có bảng
        return goi

    goi["config"] = {"sample_questions": [{"id": ma(), "question": [q]} for q in list(a["benchmark"])[:4]]}
    goi["instructions"] = {
        "text_instructions": [{"id": ma(), "content": dong(a["text"])}],
        "example_question_sqls": [{"id": ma(), "question": [q], "sql": dong(s)} for q, s in a["example_sql"].items()],
        "join_specs": [{
            "id": ma(),
            "left": {"identifier": day_du(t), "alias": t},
            "right": {"identifier": day_du(p), "alias": p},
            "sql": [f"`{t}`.`{cot}` = `{p}`.`{cot}`", f"--rt=FROM_RELATIONSHIP_TYPE_{QUAN_HE[qh]}--"],
        } for t, p, cot, qh in a["join"]],
        "sql_snippets": {
            "filters": khai_bao(a["filter"], False),
            "expressions": khai_bao(a["field"], True),
            "measures": khai_bao(a["measure"], True),
        },
    }
    goi["benchmarks"] = {"questions": [
        {"id": ma(), "question": [q], "answer": [{"format": "SQL", "content": dong(s)}]} for q, s in a["benchmark"].items()]}
    return goi


def agent_dang_co():
    """Tên agent -> mã agent"""
    ket_qua, trang = {}, None
    while True:
        r = w.api_client.do("GET", API, query={"page_size": 100, **({"page_token": trang} if trang else {})})
        for x in r.get("spaces", []):
            ket_qua.setdefault(x["title"], x["space_id"])
        trang = r.get("next_page_token")
        if not trang:
            return ket_qua


DS_AGENT = [SALES, RETENTION, LOGISTICS, CX, SELLER]
if TAO_BAN_CHUA_DAY:
    DS_AGENT += [
        dict(ten="Olist Sales (chưa dạy)", mo_ta="Bản demo, chưa khai báo gì", bang=SALES["bang"]),
        dict(ten="Olist Retention (chưa dạy)", mo_ta="Bản demo, chưa khai báo gì", bang=["orders", "customers"]),
        dict(ten="Olist Logistics (chưa dạy)", mo_ta="Bản demo, chưa khai báo gì", bang=["orders", "customers"]),
        dict(ten="Olist CX (chưa dạy)", mo_ta="Bản demo, chưa khai báo gì", bang=["order_reviews", "orders"]),
    ]

# Kiểm tra đủ bảng trước khi tạo
thieu = [b for b in sorted({b for a in DS_AGENT for b in a["bang"]}) if not spark.catalog.tableExists(f"{CATALOG_SCHEMA}.{b}")]
assert not thieu, f"Thiếu bảng {thieu}. Chạy file 02a và notebook 04 trước."

kho = sorted(w.warehouses.list(), key=lambda x: not x.enable_serverless_compute)
assert kho, "Chưa có SQL Warehouse. Mở menu SQL Warehouses để tạo."
WAREHOUSE_ID = kho[0].id
print("Dùng SQL Warehouse:", kho[0].name)

da_co, MA_AGENT, loi = agent_dang_co(), {}, []
for a in DS_AGENT:
    ten = a["ten"]
    noi_dung = {"title": ten, "description": a["mo_ta"], "warehouse_id": WAREHOUSE_ID,
                "serialized_space": json.dumps(dong_goi(a), ensure_ascii=False)}
    try:
        if ten in da_co and not GHI_DE:
            MA_AGENT[ten] = da_co[ten]
            viec = "đã có, giữ nguyên"
        elif ten in da_co:
            w.api_client.do("PATCH", f"{API}/{da_co[ten]}", body=noi_dung)
            MA_AGENT[ten] = da_co[ten]
            viec = "đã ghi đè"
        else:
            MA_AGENT[ten] = w.api_client.do("POST", API, body=noi_dung)["space_id"]
            viec = "đã tạo"
        print(f"{ten}: {viec}  {w.config.host}/genie/rooms/{MA_AGENT[ten]}")
    except Exception as e:
        loi.append(ten)
        print(f"{ten}: LỖI  {e}")

print()
print("Xong, đủ", len(MA_AGENT), "agent." if not loi else f"agent. Bị lỗi: {loi}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 3. Hỏi thử và chấm

# COMMAND ----------

CAU_THU = [  # agent, câu hỏi, con số phải thấy trong kết quả
    ("Olist Sales", "Tổng doanh thu năm 2017 là bao nhiêu?", 5962902),
    ("Olist Retention", "Tỷ lệ khách mua lại là bao nhiêu phần trăm?", 3.04),
    ("Olist Logistics", "Tỷ lệ giao trễ là bao nhiêu phần trăm?", 6.77),
    ("Olist CX", "Ba lý do khách chê nhiều nhất, không tính nhóm chưa rõ?", 3616),
    ("Olist Seller", "Có bao nhiêu người bán đã có đơn giao thành công?", 2970),
]


def hoi(ma_agent, cau, cho_toi_da=300):
    """Hỏi agent một câu, trả về (chữ trả lời, SQL, các dòng kết quả)"""
    goc = f"{API}/{ma_agent}"
    r = w.api_client.do("POST", f"{goc}/start-conversation", body={"content": cau})
    tin = f"{goc}/conversations/{r['conversation_id']}/messages/{r['message_id']}"
    han = time.time() + cho_toi_da
    while True:
        m = w.api_client.do("GET", tin)
        if m["status"] == "COMPLETED":
            break
        if m["status"] in ("FAILED", "CANCELLED") or time.time() > han:
            raise RuntimeError(f"Genie không trả lời: {m['status']} {m.get('error') or ''}")
        time.sleep(3)
    chu, sql, dong_kq = "", "", []
    for x in m.get("attachments") or []:
        chu += (x.get("text") or {}).get("content", "")
        if (x.get("query") or {}).get("query"):
            sql = x["query"]["query"]
            kq = w.api_client.do("GET", f"{tin}/attachments/{x['attachment_id']}/query-result")
            dong_kq = ((kq.get("statement_response") or kq).get("result") or {}).get("data_array") or []
    return chu, sql, dong_kq


def co_so(dong_kq, dap_an):
    """Có ô nào bằng đáp án không, lệch tối đa 0,5%. Tỷ lệ 0,068 cũng tính là 6,8%"""
    for o in [o for d in dong_kq for o in d]:
        try:
            v = float(o)
        except (TypeError, ValueError):
            continue
        if any(abs(k - dap_an) <= 0.005 * dap_an for k in ([v, 100 * v] if dap_an < 100 else [v])):
            return True
    return False


if HOI_THU:
    for ten, cau, dap_an in CAU_THU:
        print("=" * 90)
        print(ten, "|", cau)
        if ten not in MA_AGENT:
            print("Bỏ qua, agent này chưa tạo được.")
            continue
        try:
            chu, sql, dong_kq = hoi(MA_AGENT[ten], cau)
            print("KHỚP ĐÁP ÁN" if co_so(dong_kq, dap_an) else f"CHƯA KHỚP, cần xem lại. Đáp án: {dap_an}")
            print("Kết quả:", dong_kq[:5])
            print(chu)
            print(sql)
        except Exception as e:
            print("LỖI:", e)
        time.sleep(15)  # hỏi chậm lại để không vượt giới hạn số câu mỗi phút
