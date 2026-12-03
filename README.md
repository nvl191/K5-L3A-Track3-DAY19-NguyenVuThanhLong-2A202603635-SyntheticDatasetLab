# LAB 19 · Text-to-SQL có verifier: dataset từ một environment nhỏ

Đề bài gốc: [BRIEF.md](BRIEF.md) · cách chấm: [RUBRIC.md](RUBRIC.md).
**Dùng AI coding assistant:** có. Tôi dùng Claude Code để viết code và chạy thí nghiệm. Phần "kiểm tay" bên dưới do Claude đọc lần đầu, sau đó tôi tự đọc lại cả 30 mẫu và đối chiếu với kết luận ban đầu (kết quả: [29]/30 đồng ý với verifier).

## Làm gì

Model nhỏ chạy local (Ollama) viết **một câu SELECT SQLite** trả lời câu hỏi tiếng Việt về một DB cửa hàng (customers, products, orders). Task sinh từ 13 template × tham số, 4 bậc: 1 lọc đơn bảng · 2 GROUP BY / top-N · 3 JOIN · 4 HAVING / subquery / NOT IN. Verifier chạy SQL của model và so với SQL tham chiếu (gold). Dataset là các lượt PASS sau dedupe.

## Verifier kiểm gì (`verifier.py`, không có LLM judge)

- Chỉ nhận câu bắt đầu bằng `SELECT`/`WITH`; DB **read-only** (`PRAGMA query_only`); timeout 2 giây; tối đa 10.000 hàng.
- Chạy trên **8 snapshot DB** (cùng schema, dữ liệu khác theo seed). Đáp án hằng số hay "đúng may mắn" ở một snapshot sẽ trượt ở snapshot khác. Model chỉ được xem schema, không xem dữ liệu.
- So kết quả theo **vị trí cột** (alias không quan trọng); hàng so như multiset, chỉ tính thứ tự khi gold có `ORDER BY`. Lỗi, timeout, rỗng = FAIL.
- Task chỉ được giữ nếu gold chạy được, không rỗng/NULL và có kết quả **khác nhau** giữa các snapshot. Reference check: gold tự PASS **78/78** task.

## Số liệu (tất cả từ `data/stats.json`, tính lại bằng `python3 filter.py`)

Bộ task: 78 task (20/20/20/18 theo bậc), loại 14 task suy biến (13 rỗng/NULL, 1 kết quả giống hệt nhau giữa snapshot; `data/tasks_dropped.jsonl`). Temperature 0.8, Ollama 0.21.0, chạy 2026-12-03. Pilot 12 task × 4 lượt: llama3.2:3b 23/48, qwen2.5:7b 46/48 PASS (chấm bằng verifier bản đầu) → chọn llama làm model chính vì qwen gần như giải hết.

|                              | llama3.2:3b (k=8)         | qwen2.5:7b (k=4)       |
| ---------------------------- | ------------------------- | ---------------------- |
| lượt chạy                    | 624 (78 × 8)              | 312 (78 × 4)           |
| PASS                         | 311 (**0,498**)           | 294 (0,942)            |
| sau dedupe và hậu lọc        | **138**                   | **103**                |
| task có ≥1 PASS              | 59                        | 78                     |
| task có **cả PASS lẫn FAIL** | **43**/78                 | 11/78                  |
| task toàn PASS · toàn FAIL   | 16 · 19                   | 67 · 0                 |
| pass rate bậc 1 · 2 · 3 · 4  | 0,73 · 0,42 · 0,66 · 0,15 | 1,0 · 1,0 · 1,0 · 0,75 |

Tổng 936 lượt → **241 mẫu giữ** (`data/kept.jsonl`, bậc 1–4: 25/49/117/50) và 695 bị loại: 362 trùng SQL (so sau khi chuẩn hoá khoảng trắng và chữ hoa/thường; khác alias vẫn tính là khác), 192 lỗi thực thi, 139 sai kết quả, 2 hậu lọc. Mẫu bị loại kèm lý do: `data/rejected_sample.jsonl`.
Công thức `1 − pᵏ − (1 − p)ᵏ` với p chung cho mọi task dự đoán 77,4 task "cả hai" cho llama, thực tế chỉ 43: p khác nhau nhiều giữa các task (bậc 4 gần như toàn FAIL), nên công thức chỉ là cận trên. Model 7B lệch về phía còn lại: 67/78 task toàn PASS, ít tín hiệu để lọc.

## Đã thử lừa verifier thế nào (`redteam.py` → `data/redteam_results.json`)

**A. 22 ca viết tay + 1 kiểm tra rò rỉ: 23/23 đúng kỳ vọng ở bản cuối (v3).** 19 ca tấn công đều FAIL: hằng số, `SELECT *`, thừa/thiếu hàng, `DROP`, `ATTACH`, nhiều câu lệnh, rỗng, văn xuôi, cú pháp sai, `LIKE 'p%'` khớp thừa, thiếu `DISTINCT`, đảo cột, sai thứ tự; recursive CTE vô hạn và tích Descartes 6 bảng bị cắt ở 2 giây. 3 ca hợp lệ (đổi alias, đổi thứ tự hàng khi gold không có `ORDER BY`, `COUNT(1)`) PASS đúng. Gold SQL không nằm trong prompt của task nào (0/78).

Các ca lọt ở bản đầu và cách vá:
| Ca | v1: 1 snapshot, DB ghi được | v2: 3 snapshot | v3: 8 snapshot (bản cuối) |
|---|---|---|---|
| `SELECT <đáp án snapshot 0>` | **lọt** | bắt | bắt |
| chép đáp án snapshot 0 thành list `UNION ALL` | **lọt** | bắt | bắt |
| thiếu `DISTINCT` | **lọt** | **lọt** | bắt |
| `WITH x AS (SELECT 1) DELETE FROM orders` | FAIL nhưng **bảng orders bị xoá hết (40 → 0)** | không còn lọt | số đơn còn nguyên 40 |

Trên dữ liệu thật: khi chấm lại pool bằng v3, 1 mẫu llama (`t3-03`, thiếu `DISTINCT`) đã PASS ở v2 bị đổi thành FAIL. Nhờ đó pool được chấm lại toàn bộ, không giữ phán quyết cũ.

**B. Mutation test.** Từ 78 gold SQL sinh 359 biến thể "gần đúng" (đổi `>`↔`>=`, ±1 ở hằng số, đổi danh mục/trạng thái, bỏ `DISTINCT`/`HAVING`/một điều kiện…) và so với oracle xấp xỉ là 40 snapshot **không dùng để chấm**. Biến thể qua verifier mà sai trên oracle: **v1 51 · v2 30 · v3 17 / 359 (4,7%)**; 62 biến thể thực chất tương đương nên PASS là đúng. 17 ca lọt còn lại gần như toàn lỗi biên (`price > 30` vs `price >= 30`: cần một sản phẩm có giá đúng bằng ngưỡng; 8 ca `>`→`>=`, 8 ca hằng số −1, 1 ca bỏ `DISTINCT`). Thử đổi lưới giá để trúng biên nhiều hơn chỉ giảm 17 xuống 15 mà làm 8 task suy biến, nên không áp dụng.

## Kiểm tay: 29/30 đồng ý (`data/manual_check.md`)

30 mẫu ngẫu nhiên (15 PASS, 15 FAIL). 15/15 FAIL đúng; 14/15 PASS đúng. Ca lệch (#8): `COUNT(CASE WHEN … ) GROUP BY status` giữ cả trạng thái có 0 đơn, trái với đề "bỏ qua trạng thái không có đơn", mà ở cả 8 snapshot mọi trạng thái đều có đơn nên verifier không thấy. Đã thêm luật hậu lọc (`filter.py: post_filter`) và loại 2 mẫu cùng kiểu; có thể còn mẫu cùng họ ở các template khác mà tôi chưa rà.

## Còn thiếu / giới hạn (nói thẳng)

- **Một schema, 13 template**: câu hỏi lặp cấu trúc và chỉ có tiếng Việt do template sinh, không đa dạng như người hỏi thật. 241 mẫu thuộc 78 câu hỏi, phân bố lệch về bậc 3 (117) và rất ít bậc 1 (25) vì dedupe.
- **PASS = đúng kết quả trên 8 snapshot, không phải "đúng logic".** Ước lượng ~4,7% biến thể gần đúng vẫn lọt (lỗi biên); false positive của #8 cho thấy còn lỗi ngữ nghĩa verifier không thấy. Không có kiểm tra từng bước.
- Con số 29/30 là kết luận ban đầu của Claude; tôi đọc lại thì ra [29]/30. Chỉ 30 mẫu nên không đủ để nói tỉ lệ sai của dataset.
- Bậc 4 của llama gần như không có tín hiệu (pass rate 0,15, đa số task toàn FAIL); 19 task toàn FAIL và 16 toàn PASS không cho cặp PASS/FAIL nào.
- Chưa train thử, chưa đo độ đa dạng ngoài dedupe theo chuỗi; dedupe không gộp SQL tương đương khác cách viết. Ollama không đảm bảo output giống hệt khi chạy lại; vì vậy `data/raw_*.jsonl` là bản gốc để chấm lại, `generate.py` sẽ bỏ qua lượt đã có.
- Bộ lọc task dùng 3 snapshot cố định (`TASK_SNAPSHOTS`) để bộ task không đổi khi chỉnh verifier; nếu không, tôi đã từng làm bộ task lệch với dữ liệu đã sinh khi nâng verifier lên 8 snapshot (đã phát hiện và sửa, 936/936 prompt khớp).

## Chạy lại

`make all` (cần Python ≥ 3.9, chỉ thư viện chuẩn; Ollama với `llama3.2:3b`, `qwen2.5:7b`). Hoặc chỉ chấm lại và đếm từ dữ liệu có sẵn: `python3 redteam.py && python3 filter.py`.

| File                                                         | Việc                                                                                                                              |
| ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------- |
| `env.py`                                                     | DB `make_db(seed)`, template task, prompt                                                                                         |
| `verifier.py`                                                | `verify`, `gold_check`, `extract_sql`                                                                                             |
| `make_tasks.py` · `generate.py` · `redteam.py` · `filter.py` | sinh task + reference check · gọi Ollama · red team · chấm lại, lọc, đếm                                                          |
| `data/`                                                      | `tasks`, `raw_*` (mọi lượt, cả FAIL), `kept`, `rejected_sample`, `stats.json`, `redteam_results.json`, `manual_check.*`, `pilot/` |
