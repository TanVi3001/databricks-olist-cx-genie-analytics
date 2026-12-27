# Databricks notebook source
# MAGIC %md
# MAGIC # Đọc bình luận xấu, gán lý do
# MAGIC
# MAGIC **Đầu vào:** `workspace.olist.review_base` (tạo bằng file SQL 03)
# MAGIC **Đầu ra:** `workspace.olist.review_reasons`
# MAGIC
# MAGIC SQL cho biết đơn nào bị chê. Notebook này trả lời khách chê điều gì.
# MAGIC
# MAGIC | Bước | Việc làm |
# MAGIC |---|---|
# MAGIC | 1 | Đọc bình luận từ Unity Catalog |
# MAGIC | 2 | Làm sạch chữ |
# MAGIC | 3 | Thử một từ khoá, gặp bẫy "prazo" |
# MAGIC | 4 | Viết bộ quy tắc |
# MAGIC | 5 | Gán lý do, đọc lại để kiểm tra |
# MAGIC | 6 | Ghi thành bảng |
# MAGIC
# MAGIC Bấm **Run all** nếu lớp trễ giờ. Notebook chạy lại nhiều lần được.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 1. Đọc bình luận
# MAGIC `spark.table(...)` đọc bảng, `.toPandas()` đưa về dạng bảng quen thuộc của Python.

# COMMAND ----------

import re
import unicodedata

import pandas as pd

comments = (
    spark.table("workspace.olist.review_base")
    .where("has_comment")
    .select("review_id", "order_id", "review_score", "is_bad",
            "review_comment_title", "review_comment_message")
    .toPandas()
)

print("Review có bình luận:", len(comments))
print("Trong đó review xấu:", int(comments["is_bad"].sum()))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 2. Làm sạch chữ
# MAGIC Khách viết đủ kiểu: `NÃO RECEBI`, `nao recebi`, `Não recebi!!!`.
# MAGIC Đưa hết về chữ thường, bỏ dấu, bỏ ký tự lạ thì chỉ cần tìm một kiểu.

# COMMAND ----------

def clean(text):
    text = str(text).lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")  # bỏ dấu
    text = re.sub(r"[^a-z0-9]+", " ", text)                                # bỏ ký tự lạ
    return text.strip()

comments["text"] = (
    comments["review_comment_title"].fillna("") + " . " + comments["review_comment_message"].fillna("")
).map(clean)

print(clean("EU NÃO RECEBI O PRODUTO!!!"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 3. Bẫy từ khoá "prazo"
# MAGIC `prazo` nghĩa là **thời hạn**. Nghe rất hợp để tìm khách than giao trễ.
# MAGIC
# MAGIC **Đoán trước khi chạy:** nếu từ khoá tốt, nó phải xuất hiện nhiều ở review xấu và ít ở review tốt. Các bạn đoán kết quả thế nào?

# COMMAND ----------

good = comments[comments["review_score"] >= 4]
bad = comments[comments["is_bad"]]

def hit_rate(df, pattern):
    """% bình luận có chứa mẫu cần tìm"""
    found = df["text"].map(lambda t: re.search(pattern, t) is not None)
    return round(100 * found.mean(), 1)

print("'prazo' trong review XẤU:", hit_rate(bad, r"\bprazo\b"), "%")
print("'prazo' trong review TỐT:", hit_rate(good, r"\bprazo\b"), "%")

# COMMAND ----------

# Vì sao? Đọc thử 5 review TỐT có chữ "prazo"
for t in good.loc[good["text"].str.contains(r"\bprazo\b"), "text"].head(5):
    print("-", t[:120])

# COMMAND ----------

# MAGIC %md
# MAGIC `chegou antes do prazo` = **giao trước hạn**. Đây là lời khen.
# MAGIC
# MAGIC **Bài học:** luôn thử từ khoá trên cả nhóm KHÔNG muốn bắt. Cách sửa: tìm cả cụm, không tìm một từ.

# COMMAND ----------

LATE_NAIVE = r"\bprazo\b|\batras|\bdemor"
LATE_FIXED = (
    r"\batras(o|ou|ad|and)"                                    # atraso, atrasou, atrasado
    r"|\bdemor(a|o|ou|ad|and)"                                 # demora, demorou
    r"|\b(fora|passou|passad\w*|alem|depois|apos|estour\w*|excede\w*) (do|o|no|a|d) prazo"
    r"|\bnao (\w+ ){0,4}(no|o|dentro do) prazo"                # não entregaram no prazo
    r"|\bprazo (\w+ ){0,5}(venc\w*|expir\w*|acab\w*|esgot\w*|passou|longo|nao (foi|e|esta))"
)

for name, pattern in [("Bản đầu", LATE_NAIVE), ("Bản sửa", LATE_FIXED)]:
    print(f"{name}: review xấu {hit_rate(bad, pattern)}%, review tốt {hit_rate(good, pattern)}%")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 4. Bộ quy tắc
# MAGIC Mỗi quy tắc gồm: tên lý do, phòng phụ trách, mẫu cần tìm.
# MAGIC
# MAGIC **Thứ tự quan trọng.** Một bình luận có thể khớp nhiều quy tắc, lý do chính là quy tắc khớp **đầu tiên**.
# MAGIC Ví dụ *"Comprei 2, não recebi o outro"* là thiếu hàng, không phải chưa nhận được hàng. Vì vậy "Thiếu hàng" đứng trước.
# MAGIC
# MAGIC Đọc nhanh mẫu: `|` là hoặc, `\b` là ranh giới từ, `(\w+ ){0,3}` là cho phép chen tối đa 3 từ.

# COMMAND ----------

NUM = r"(0?[1-9]|um|uma|dois|duas|tres|quatro|cinco)"
GOT = r"(receb|veio|vieram|cheg|entreg|mand|envi)"          # nhận, đến, giao, gửi

RULES = [
    ("Thiếu hàng", "Người bán",
        r"\bfalt(a|ou|am|aram|ando|ava) (?!\w+ dias)(\w+ ){0,3}(item|itens|produto\w*|peca\w*|parte\w*|unidade\w*|" + NUM + r"|o|a|os|as)\b"
        r"|\bincomplet|\bpela metade\b|\bmetade do (pedido|produto)|\bparcial"
        r"|\b(so|somente|apenas) (\w+ ){0,1}" + NUM + r"\b(?! (pouco|problema|dia|mes|semana|estrela|ponto|coisa))"
        r"|\b(so|somente|apenas) (\w+ ){0,1}" + GOT + r"\w* (?!(\w+ ){0,3}(dia|hoje|ontem|depois|apos|agora|mes|meses))"
        r"|\b" + GOT + r"\w* (\w+ ){0,2}(so|somente|apenas)\b"
        r"|\b(outr[oa]s?|restante|resto) (\w+ ){0,4}nao (foi|foram|veio|vieram|cheg|receb)"
        r"|\bnao (\w+ ){0,3}(receb\w*|veio|vieram|cheg\w*|entreg\w*) (\w+ ){0,2}(outr[oa]s?|restante|resto)\b"),

    ("Chưa nhận được hàng", "Vận hành giao hàng",
        r"\b(nao|n|nunca|nem) (\w+ ){0,2}(receb[ie]\w*|cheg(ou|aram|a)|entreg(ue|ues|ou|aram|a|am)|veio)\b"
        r"|\bsem receber|\baguard\w* (?!(\w+ ){0,1}(troca|devol|respost|retorno|contato))(\w+ ){0,3}(receb\w*|entrega|cheg\w*|produto|encomenda|pedido)"
        r"|\b(esperando|espero) (\w+ ){0,3}(receb\w*|entrega|cheg\w*|produto|encomenda|pedido)"
        r"|\bcade (o )?(meu|minha)|\b(produto|pedido|mercadoria|encomenda) (\w+ ){0,2}(extravi|perdid)|\bextravi"
        r"|\bnada (\w+ ){0,3}(cheg|receb|entreg)|\bate (agora|hoje|o momento) nada"),

    ("Gửi sai sản phẩm", "Người bán",
        r"\berrad[oa]s?\b|\btrocad[oa]s?\b|\bdiferente|\bnao (e|era|foi) (o|a|os|as)? ?(que|produto) (\w+ )?(eu )?(comprei|pedi)"
        r"|\boutr[oa] (produto|modelo|cor|marca|tamanho|item)\b"
        r"|\b(veio|recebi|chegou|mandaram|enviaram|entregaram) (\w+ ){0,2}outr[oa]\b"
        r"|\bnao (correspond|confere|condiz)|\bpropaganda enganosa|\benganos"),

    ("Hàng hỏng / lỗi", "Người bán",
        r"\bdefeit|\bquebrad|\bquebrou|\bdanific|\bestrag|\bamass|\brasg|\bavaria|\barranhad|\btrincad|\brachad|\bfurad|\bmanchad|\bvazand|\bvazou"
        r"|\bnao (\w+ ){0,2}(funcion|lig[ao]|liga|carreg|encaix|serv)|\bparou de|\bqueim"),

    ("Giao trễ", "Vận hành giao hàng", LATE_FIXED),

    ("Chất lượng kém", "Ngành hàng",
        r"\b(ma|pessima|baixa|baixissima|pouca|sem|horrivel) qualidade|\bqualidade (\w+ ){0,3}(ruim|pessim|baix|inferior|horriv|duvid|deix|nao)"
        r"|\bfragil|\bmuito (fin[oa]|frac[oa]|pequen|simples)|\bsuper fin|\bvagabund|\bfals[oa]|\bfalsific|\bpirata|\bparalel|\bnao (\w+ )?(original|originais)|\bgeneric"
        r"|\binferior|\bmal (acabad|feit)|\bacabamento|\b(produto|material|tecido) (\w+ ){0,3}(ruim|pessim|horriv|fraco)|\bdecepcion"
        r"|\bnao gostei|\bpequen[oa]|\bmenor (do )?que"),

    ("Hoàn tiền / đổi trả / hỗ trợ", "CSKH",
        r"\bdevol|\bestorn|\breembols|\bdinheiro|\btroca\b|\btrocar\b|\bcancel"
        r"|\bnao (\w+ ){0,3}(respond\w*|respost\w*|retorn\w*|contato|atend\w*|resolv\w*)|\bsem (resposta|retorno|contato)"
        r"|\bdescaso|\batendimento|\bnota fiscal"),
]

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 5. Gán lý do và đọc lại

# COMMAND ----------

UNKNOWN = ("Chưa rõ (cần đọc tay)", "CSKH")
COMPILED = [(reason, team, re.compile(pattern)) for reason, team, pattern in RULES]

def classify(text):
    for reason, team, pattern in COMPILED:
        if pattern.search(text):
            return reason, team
    return UNKNOWN

labeled = comments[comments["is_bad"]].copy()
result = labeled["text"].map(classify)
labeled["main_reason"] = result.str[0]
labeled["owner_team"] = result.str[1]

summary = labeled["main_reason"].value_counts().to_frame("so_review")
summary["pct"] = (100 * summary["so_review"] / len(labeled)).round(1)
display(summary.reset_index())

# COMMAND ----------

# MAGIC %md
# MAGIC **Đừng tin ngay.** Quy tắc nào cũng có câu gán sai. Đọc 10 câu của mỗi lý do (dùng Google Dịch) và đếm số câu sai.
# MAGIC Đổi tên lý do ở dòng đầu ô dưới để xem nhóm khác.

# COMMAND ----------

xem_ly_do = "Thiếu hàng"

mau = labeled[labeled["main_reason"] == xem_ly_do].sample(10, random_state=1)
for t in mau["text"]:
    print("-", t[:160])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Bước 6. Ghi thành bảng
# MAGIC Nối lý do vào lại `review_base` rồi lưu vào Unity Catalog. Từ đây SQL, dashboard và Genie dùng chung một bảng.
# MAGIC
# MAGIC - Review tốt hoặc trung bình: `main_reason` để trống.
# MAGIC - Review xấu nhưng không viết gì: `Không có bình luận`.

# COMMAND ----------

spark.createDataFrame(
    labeled[["review_id", "order_id", "main_reason", "owner_team"]]
).createOrReplaceTempView("tmp_reasons")

spark.sql("""
CREATE OR REPLACE TABLE workspace.olist.review_reasons
COMMENT 'Mỗi dòng là 1 review của 1 đơn, kèm lý do chê và phòng phụ trách. Lý do gán bằng từ khoá nên có sai số. Chỉ review xấu (is_bad) mới có main_reason.'
AS
SELECT
  b.*,
  CASE WHEN b.is_bad AND b.has_comment THEN r.main_reason
       WHEN b.is_bad THEN 'Không có bình luận' END        AS main_reason,
  CASE WHEN b.is_bad THEN COALESCE(r.owner_team, 'CSKH') END AS owner_team,
  COALESCE(r.main_reason = 'Chưa nhận được hàng', FALSE)  AS chua_nhan_hang
FROM workspace.olist.review_base b
LEFT JOIN tmp_reasons r
  ON b.review_id = r.review_id AND b.order_id = r.order_id
""")

# COMMAND ----------

# MAGIC %md
# MAGIC Ghi chú thích cho cột. Genie đọc chú thích này để biết dùng cột nào.

# COMMAND ----------

column_comments = {
    "is_bad": "TRUE nếu review_score <= 2 (đánh giá xấu).",
    "has_comment": "TRUE nếu khách có viết tiêu đề hoặc nội dung.",
    "main_reason": "Lý do chính khách chê, gán bằng từ khoá. Trống nếu review không xấu.",
    "owner_team": "Phòng phụ trách xử lý: Vận hành giao hàng, Người bán, Ngành hàng, CSKH.",
    "is_late": "1 = giao trễ so với ngày dự kiến, 0 = đúng hạn, NULL = chưa có ngày nhận.",
    "chua_nhan_hang": "TRUE nếu khách viết là chưa nhận được hàng.",
    "customer_state": "Mã bang của khách, ví dụ SP, RJ, MG.",
    "order_month": "Tháng đặt hàng (ngày đầu tháng).",
}
for col, text in column_comments.items():
    spark.sql(f"ALTER TABLE workspace.olist.review_reasons ALTER COLUMN {col} COMMENT '{text}'")

# COMMAND ----------

# Kiểm tra: số dòng phải bằng review_base (99.224)
display(spark.sql("""
SELECT COUNT(*)                                   AS so_dong,
       COUNT_IF(is_bad)                           AS review_xau,
       COUNT_IF(is_bad AND has_comment)           AS xau_co_binh_luan,
       COUNT_IF(order_status = 'delivered' AND chua_nhan_hang) AS da_giao_nhung_chua_nhan
FROM workspace.olist.review_reasons
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Câu hỏi thảo luận
# MAGIC 1. Đơn hệ thống ghi "đã giao" nhưng khách nói chưa nhận. Ai cần biết con số này trước?
# MAGIC 2. Nhóm "Chưa rõ" nên xử lý thế nào: thêm từ khoá, đọc tay, hay dùng AI?
# MAGIC 3. Ngày mai có thêm 500 bình luận. Ai chạy lại notebook?
