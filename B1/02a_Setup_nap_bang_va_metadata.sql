-- ---------------------------------------------------------------------
-- PHẦN 1. Tạo chỗ chứa
-- ---------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS workspace.olist;
CREATE VOLUME IF NOT EXISTS workspace.olist.raw;

-- ---------------------------------------------------------------------
-- PHẦN 2. Tạo 9 bảng (upload đủ 9 file rồi mới chạy)
-- Khai báo kiểu cột rõ ràng để mã zip "01037" không bị đọc thành số 1037.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE workspace.olist.customers AS
SELECT customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state
FROM read_files('/Volumes/workspace/olist/raw/olist_customers_dataset.csv',
  format => 'csv', header => true,
  schema => 'customer_id STRING, customer_unique_id STRING, customer_zip_code_prefix STRING, customer_city STRING, customer_state STRING');

CREATE OR REPLACE TABLE workspace.olist.geolocation AS
SELECT geolocation_zip_code_prefix, geolocation_lat, geolocation_lng, geolocation_city, geolocation_state
FROM read_files('/Volumes/workspace/olist/raw/olist_geolocation_dataset.csv',
  format => 'csv', header => true,
  schema => 'geolocation_zip_code_prefix STRING, geolocation_lat DOUBLE, geolocation_lng DOUBLE, geolocation_city STRING, geolocation_state STRING');

CREATE OR REPLACE TABLE workspace.olist.orders AS
SELECT order_id, customer_id, order_status, order_purchase_timestamp, order_approved_at,
       order_delivered_carrier_date, order_delivered_customer_date, order_estimated_delivery_date
FROM read_files('/Volumes/workspace/olist/raw/olist_orders_dataset.csv',
  format => 'csv', header => true,
  schema => 'order_id STRING, customer_id STRING, order_status STRING, order_purchase_timestamp TIMESTAMP, order_approved_at TIMESTAMP, order_delivered_carrier_date TIMESTAMP, order_delivered_customer_date TIMESTAMP, order_estimated_delivery_date TIMESTAMP');

CREATE OR REPLACE TABLE workspace.olist.order_items AS
SELECT order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value
FROM read_files('/Volumes/workspace/olist/raw/olist_order_items_dataset.csv',
  format => 'csv', header => true,
  schema => 'order_id STRING, order_item_id INT, product_id STRING, seller_id STRING, shipping_limit_date TIMESTAMP, price DOUBLE, freight_value DOUBLE');

CREATE OR REPLACE TABLE workspace.olist.order_payments AS
SELECT order_id, payment_sequential, payment_type, payment_installments, payment_value
FROM read_files('/Volumes/workspace/olist/raw/olist_order_payments_dataset.csv',
  format => 'csv', header => true,
  schema => 'order_id STRING, payment_sequential INT, payment_type STRING, payment_installments INT, payment_value DOUBLE');

-- Bình luận của khách có xuống dòng và có dấu ngoặc kép bên trong:
--   multiLine => true   : 1 review được phép nằm trên nhiều dòng
--   escape    => '"'    : "" bên trong bình luận là 1 dấu ngoặc kép
CREATE OR REPLACE TABLE workspace.olist.order_reviews AS
SELECT review_id, order_id, review_score, review_comment_title, review_comment_message,
       review_creation_date, review_answer_timestamp
FROM read_files('/Volumes/workspace/olist/raw/olist_order_reviews_dataset.csv',
  format => 'csv', header => true, multiLine => true, quote => '"', escape => '"',
  schema => 'review_id STRING, order_id STRING, review_score INT, review_comment_title STRING, review_comment_message STRING, review_creation_date TIMESTAMP, review_answer_timestamp TIMESTAMP');

CREATE OR REPLACE TABLE workspace.olist.products AS
SELECT product_id, product_category_name, product_name_lenght, product_description_lenght, product_photos_qty,
       product_weight_g, product_length_cm, product_height_cm, product_width_cm
FROM read_files('/Volumes/workspace/olist/raw/olist_products_dataset.csv',
  format => 'csv', header => true,
  schema => 'product_id STRING, product_category_name STRING, product_name_lenght INT, product_description_lenght INT, product_photos_qty INT, product_weight_g INT, product_length_cm INT, product_height_cm INT, product_width_cm INT');

CREATE OR REPLACE TABLE workspace.olist.sellers AS
SELECT seller_id, seller_zip_code_prefix, seller_city, seller_state
FROM read_files('/Volumes/workspace/olist/raw/olist_sellers_dataset.csv',
  format => 'csv', header => true,
  schema => 'seller_id STRING, seller_zip_code_prefix STRING, seller_city STRING, seller_state STRING');

CREATE OR REPLACE TABLE workspace.olist.category_translation AS
SELECT product_category_name, product_category_name_english
FROM read_files('/Volumes/workspace/olist/raw/product_category_name_translation.csv',
  format => 'csv', header => true,
  schema => 'product_category_name STRING, product_category_name_english STRING');

-- ---------------------------------------------------------------------
-- PHẦN 3. Chú thích bảng và cột. Genie đọc phần này để hiểu dữ liệu.
-- ---------------------------------------------------------------------
COMMENT ON TABLE workspace.olist.orders IS
  'Mỗi dòng là 1 đơn hàng trên sàn Olist (Brazil), 2016-09 đến 2018-10. Ngày đặt hàng = order_purchase_timestamp.';
ALTER TABLE workspace.olist.orders ALTER COLUMN order_status COMMENT
  'Trạng thái đơn: delivered (đã giao), shipped, canceled (huỷ), unavailable, invoiced, processing, created, approved. Báo cáo doanh thu chỉ dùng delivered.';
ALTER TABLE workspace.olist.orders ALTER COLUMN customer_id COMMENT
  'Khoá nối sang customers. LƯU Ý: mỗi đơn có 1 customer_id riêng — KHÔNG dùng để đếm khách hàng, hãy dùng customers.customer_unique_id.';
ALTER TABLE workspace.olist.orders ALTER COLUMN order_estimated_delivery_date COMMENT
  'Ngày giao dự kiến báo cho khách lúc đặt hàng. Giao trễ = order_delivered_customer_date > ngày này.';
ALTER TABLE workspace.olist.orders ALTER COLUMN order_delivered_customer_date COMMENT
  'Ngày khách thực nhận hàng. NULL nếu đơn chưa giao / bị huỷ.';

COMMENT ON TABLE workspace.olist.customers IS
  'Thông tin khách theo từng đơn. customer_unique_id mới là định danh 1 người thật (1 người có thể có nhiều customer_id).';
ALTER TABLE workspace.olist.customers ALTER COLUMN customer_unique_id COMMENT
  'Định danh duy nhất của 1 khách hàng thật. Dùng cột này để đếm khách, tính tỷ lệ mua lại, cohort.';
ALTER TABLE workspace.olist.customers ALTER COLUMN customer_state COMMENT
  'Mã bang (2 chữ) của khách, ví dụ SP = São Paulo, RJ = Rio de Janeiro, MG = Minas Gerais.';

COMMENT ON TABLE workspace.olist.order_items IS
  'Mỗi dòng là 1 sản phẩm trong 1 đơn (1 đơn có thể nhiều dòng). price = giá hàng, freight_value = phí vận chuyển của dòng đó.';
ALTER TABLE workspace.olist.order_items ALTER COLUMN price COMMENT
  'Giá bán của 1 sản phẩm (BRL), chưa gồm phí ship. Doanh thu = SUM(price).';
ALTER TABLE workspace.olist.order_items ALTER COLUMN freight_value COMMENT
  'Phí vận chuyển phân bổ cho dòng hàng này (BRL). Không tính vào doanh thu.';

COMMENT ON TABLE workspace.olist.order_payments IS
  'Thanh toán của đơn. 1 đơn có thể nhiều dòng (nhiều phương thức / voucher). KHÔNG join trực tiếp với order_items khi cộng tiền vì sẽ bị nhân bản dòng.';
ALTER TABLE workspace.olist.order_payments ALTER COLUMN payment_type COMMENT
  'credit_card (thẻ tín dụng), boleto (phiếu thanh toán ngân hàng Brazil), voucher, debit_card, not_defined.';
ALTER TABLE workspace.olist.order_payments ALTER COLUMN payment_installments COMMENT
  'Số kỳ trả góp (thường dùng với credit_card).';

COMMENT ON TABLE workspace.olist.order_reviews IS
  'Đánh giá của khách sau khi nhận hàng, điểm 1–5. Bình luận bằng tiếng Bồ Đào Nha. Một số đơn có nhiều hơn 1 review.';
ALTER TABLE workspace.olist.order_reviews ALTER COLUMN review_score COMMENT
  'Điểm 1–5. Đánh giá xấu = 1–2, tốt = 4–5.';

COMMENT ON TABLE workspace.olist.products IS
  'Danh mục sản phẩm. Tên ngành hàng bằng tiếng Bồ Đào Nha — join category_translation để có tên tiếng Anh. Cột product_name_lenght / product_description_lenght bị viết sai chính tả từ nguồn.';
COMMENT ON TABLE workspace.olist.sellers IS
  'Người bán (shop) trên sàn Olist, kèm thành phố và bang.';
COMMENT ON TABLE workspace.olist.geolocation IS
  'Toạ độ theo mã zip (5 số đầu). Nhiều dòng cho cùng 1 zip, có dòng trùng, tên thành phố viết không thống nhất. Không nên join trực tiếp khi tính tiền.';
COMMENT ON TABLE workspace.olist.category_translation IS
  'Bảng dịch tên ngành hàng từ tiếng Bồ Đào Nha sang tiếng Anh.';

-- ---------------------------------------------------------------------
-- PHẦN 4. Kiểm tra: cột ket_qua phải là OK ở cả 9 dòng
-- ---------------------------------------------------------------------
WITH dem AS (
  SELECT 'orders' AS bang, COUNT(*) AS so_dong, 99441 AS can_co FROM workspace.olist.orders
  UNION ALL SELECT 'customers',            COUNT(*), 99441   FROM workspace.olist.customers
  UNION ALL SELECT 'order_items',          COUNT(*), 112650  FROM workspace.olist.order_items
  UNION ALL SELECT 'order_payments',       COUNT(*), 103886  FROM workspace.olist.order_payments
  UNION ALL SELECT 'order_reviews',        COUNT(*), 99224   FROM workspace.olist.order_reviews
  UNION ALL SELECT 'products',             COUNT(*), 32951   FROM workspace.olist.products
  UNION ALL SELECT 'sellers',              COUNT(*), 3095    FROM workspace.olist.sellers
  UNION ALL SELECT 'geolocation',          COUNT(*), 1000163 FROM workspace.olist.geolocation
  UNION ALL SELECT 'category_translation', COUNT(*), 71      FROM workspace.olist.category_translation
)
SELECT bang, so_dong, can_co, CASE WHEN so_dong = can_co THEN 'OK' ELSE 'SAI' END AS ket_qua
FROM dem
ORDER BY bang;

-- Kiểm tra review đọc đúng cột: cả 3 số phải là 0
SELECT
  COUNT_IF(review_score IS NULL OR review_score NOT BETWEEN 1 AND 5) AS diem_sai,
  COUNT_IF(review_creation_date IS NULL)                             AS thieu_ngay,
  COUNT_IF(LENGTH(order_id) <> 32)                                   AS ma_don_sai
FROM workspace.olist.order_reviews;
