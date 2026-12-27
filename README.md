# Olist E-Commerce & CX Analytics — Databricks Lakehouse, Genie AI Agents & AI/BI Dashboard

> **🚀 Live Interactive Dashboard:** **[https://tanvi3001.github.io/databricks-olist-cx-genie-analytics/](https://tanvi3001.github.io/databricks-olist-cx-genie-analytics/)** *(bấm trực tiếp để xem & tương tác đủ 3 trang Dashboard + 5 Genie AI Agents + Insights)*

Dự án phân tích dữ liệu thương mại điện tử end-to-end trên **Databricks Free Edition** sử dụng bộ dữ liệu **Brazilian E-Commerce Public Dataset by Olist (2016–2018)**: từ nạp dữ liệu thô vào **Unity Catalog**, gắn metadata & tạo các semantic view chuẩn hạt (grain), phân tích SQL & Python/Regex lý do khách đánh giá xấu, triển khai tự động **5 Genie AI Agent** qua Databricks API, cho đến xây dựng & xuất bản **AI/BI Dashboard 3 trang**.

---

## 1. Kiến trúc & Luồng xử lý

```text
9 file CSV thô (Unity Catalog Volume: workspace.olist.raw)
   │
   ├── [B1/02a_Setup_nap_bang_va_metadata.sql]
   │     → Nạp 9 bảng Delta + gắn COMMENT metadata nghiệp vụ + kiểm tra toàn vẹn
   │
   ├── [B1/02b_Tao_view_cho_agent.sql]
   │     → Tạo 3 View chống nhân bản dòng (v_customer_summary, v_review_category, v_seller_review)
   │
   ├── [B1/03_SQL_vi_sao_khach_cham_xau.sql]
   │     → Phân tích nguyên nhân đánh giá xấu & tạo bảng trung gian workspace.olist.review_base
   │
   ├── [B1/04_Notebook_review_reasons.py]
   │     → Làm sạch bình luận tiếng Bồ Đào Nha + phân loại lý do chê & phòng phụ trách
   │     → Ghi bảng workspace.olist.review_reasons (99.224 dòng)
   │
   ├── [B1/06_Tao_5_Genie_agent.py]
   │     → Gọi Genie REST API tạo 5 AI Agent (Sales, Retention, Logistics, CX, Seller)
   │     → Kèm sẵn Joins, Measures, Filters, Example SQL & Benchmark tự chấm (Pass 5/5)
   │
   └── [dashboard/dashboard_datasets.sql]
         → 14 SQL Datasets phục vụ AI/BI Dashboard 3 trang (Published + PDF export)
```

---

## 2. Cấu trúc thư mục

```text
.
├── B1/
│   ├── 02a_Setup_nap_bang_va_metadata.sql   # Tạo schema/volume, nạp 9 bảng Delta & gắn metadata
│   ├── 02b_Tao_view_cho_agent.sql           # Tạo 3 semantic views cho Genie Agents
│   ├── 03_SQL_vi_sao_khach_cham_xau.sql     # Phân tích SQL (@A1–@A10) & tạo review_base
│   ├── 04_Notebook_review_reasons.py        # Phân loại bình luận xấu tiếng Bồ Đào Nha → review_reasons
│   └── 06_Tao_5_Genie_agent.py              # Script tự động tạo & test 5 Databricks Genie Agents
├── dashboard/
│   ├── Olist_E-Commerce_CX_Case_Study.lvdash.json   # File xuất gốc Databricks AI/BI Dashboard (import trực tiếp được)
│   └── dashboard_datasets.sql                       # 14 truy vấn SQL tạo dữ liệu cho 3 trang Dashboard
├── docs/
│   ├── index.html                                   # Web Dashboard tương tác (deploy trên GitHub Pages)
│   ├── Olist_E-Commerce_CX_Case_Study_Dashboard.pdf # Bản xuất PDF đầy đủ 3 trang Dashboard
│   └── screenshots/                                 # Ảnh chụp thực tế toàn bộ kết quả trên Databricks
└── README.md
```

> **Lưu ý dữ liệu thô:** 9 file CSV gốc (~120 MB) được loại trừ qua `.gitignore`. Có thể tải từ [Kaggle — Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) và upload lên Volume `/Volumes/workspace/olist/raw/` trên Databricks để chạy lại từ đầu.

---

## 3. Snapshot Kết quả thực tế trên Databricks

### 3.1. Databricks Workspace & Unity Catalog (`workspace.olist`)
Toàn bộ 5 file SQL/Notebook, 5 Genie Agent, Dashboard, cùng **14 bảng/view** (9 bảng gốc + `review_base` + `review_reasons` + 3 semantic views) và **1 Volume** (`raw`) trong Unity Catalog:

| Databricks Workspace | Unity Catalog Explorer (`workspace.olist`) |
|---|---|
| ![Workspace Overview](docs/screenshots/01_workspace_overview.png) | ![Unity Catalog](docs/screenshots/02_unity_catalog_olist.png) |

### 3.2. Hệ thống 5 Genie AI Agents (Pass 5/5 Benchmark)
5 agent chuyên biệt được cấu hình tự động qua API `/api/2.0/genie/spaces`:
- **Olist Sales** — Doanh thu, đơn hàng, ngành hàng & thanh toán (`5/5` benchmark 100%)
- **Olist Retention** — Tỷ lệ quay lại, cohort 180 ngày & giá trị khách hàng
- **Olist Logistics** — Thời gian giao hàng, tỷ lệ giao trễ theo bang/tháng
- **Olist CX** — Đánh giá xấu, lý do chê & phòng ban phụ trách
- **Olist Seller** — Hiệu suất doanh thu & điểm đánh giá người bán

![5 Genie Agents](docs/screenshots/03_genie_agents_list.png)

| Hỏi đáp thực tế tiếng Việt (`Olist Sales`) | Tự động chấm điểm Benchmark (`5/5 — 100%`) |
|---|---|
| ![Genie Sales Chat](docs/screenshots/04_genie_sales_chat.png) | ![Genie Sales Benchmark](docs/screenshots/05_genie_sales_benchmark_100pct.png) |

### 3.3. AI/BI Dashboard 3 Trang (`Olist E-Commerce & CX Case Study` — Published)
- Xem bản PDF đầy đủ tại [docs/Olist_E-Commerce_CX_Case_Study_Dashboard.pdf](docs/Olist_E-Commerce_CX_Case_Study_Dashboard.pdf).
- Hoặc tải file gốc [dashboard/Olist_E-Commerce_CX_Case_Study.lvdash.json](dashboard/Olist_E-Commerce_CX_Case_Study.lvdash.json) và import trực tiếp vào bất kỳ workspace Databricks nào (`Dashboards → Create dashboard / Import dashboard from file`).

#### Trang 1 — Tổng quan Kinh doanh (`1. Sales Overview`)
![Dashboard Page 1 - Sales Overview](docs/screenshots/06_dashboard_page1_sales_overview.png)

#### Trang 2 — Giao hàng & Trải nghiệm Khách hàng (`2. Logistics & CX`)
![Dashboard Page 2 - Logistics & CX](docs/screenshots/07_dashboard_page2_logistics_cx.png)

#### Trang 3 — Giữ chân Khách hàng & Chất lượng Người bán (`3. Retention & Sellers`)
![Dashboard Page 3 - Retention & Sellers](docs/screenshots/08_dashboard_page3_retention_sellers.png)

---

## 4. Key Business Insights & Khuyến nghị

1. **Tăng trưởng doanh thu mạnh nhưng tỷ lệ quay lại thấp:**
   - Tổng doanh thu đơn đã giao đạt **13,22 triệu BRL** (`96.478` đơn, AOV **137,04 BRL**, đạt đỉnh vào **Black Friday 11/2017** với `7.289` đơn / `987.765 BRL`).
   - Tỷ lệ khách mua lại chỉ **3,04%** (`94.990` khách thật theo `customer_unique_id`), trong khi nhóm khách mua lại chi tiêu gần **gấp đôi** (`255,86` vs `135,53 BRL`) và trung vị quay lại đơn 2 là **28 ngày**.
   - *Đề xuất:* Tập trung chiến dịch CRM / voucher kích mua lần 2 trong khung **14–30 ngày** sau đơn hàng đầu tiên.

2. **Giao hàng trễ đẩy tỷ lệ đánh giá xấu tăng gấp 8,5 lần:**
   - Tỷ lệ đánh giá xấu chung là **14,7%**, nhưng phân tách theo độ trễ cho thấy bước nhảy rất mạnh: **9,3%** (đúng hạn) → **32,2%** (trễ 1–3 ngày) → **67,7%** (trễ 4–7 ngày) → **79,2%** (trễ >7 ngày).
   - **90,7%** (`3.628 / 4.000`) đánh giá xấu của đơn giao trễ được khách viết *trước khi* hàng thực sự đến nơi.
   - *Đề xuất:* Chủ động cảnh báo tiến độ giao hàng và điều chỉnh ngày giao dự kiến (`ETA`) sát thực tế hơn tại các bang có tỷ lệ trễ & chê cao (`AL`, `SE`, `MA`, `RJ`).

3. **2 nhóm nguyên nhân chê lớn nhất thuộc Vận hành giao hàng & Người bán:**
   - Phân loại `10.994` bình luận xấu bằng Python/Regex chỉ ra top lý do: **Chưa nhận được hàng (`3.616`)** (trong đó có **`2.758` đơn** hệ thống ghi `delivered` nhưng khách báo chưa nhận), tiếp theo là nhóm lỗi người bán: **Thiếu hàng (`1.753`)**, **Gửi sai sản phẩm (`918`)**, **Hàng hỏng/lỗi (`786`)**.
   - *Đề xuất:* Rà soát quy trình xác nhận giao hàng (`POD`) với đơn vị vận chuyển và áp dụng cơ chế cảnh báo chất lượng với shop.

4. **Đơn đa shop & các shop lớn có tỷ lệ chê cao là điểm nóng rủi ro:**
   - Đơn mua từ **2+ shop** bị đánh giá xấu **47,4%** — gấp **3,4 lần** đơn 1 shop (**13,8%**), do hàng tách kiện giao lệch thời điểm dễ khiến khách báo thiếu hàng.
   - Một số shop có lượng review lớn (`>= 50` review) có tỷ lệ đánh giá xấu lên tới **50%–61,4%** (ví dụ mã `1ca7077d`: 114 review, 2,33 sao, 61,4% xấu; `2eb70248`: 199 review, 2,69 sao, 50,3% xấu).
   - *Đề xuất:* Hiển thị rõ thông báo tách kiện cho đơn đa shop và thiết lập ngưỡng SLA xử phạt/tạm ẩn đối với shop có tỷ lệ đánh giá xấu vượt ngưỡng.
