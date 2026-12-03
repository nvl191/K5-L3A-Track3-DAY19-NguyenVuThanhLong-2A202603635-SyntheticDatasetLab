# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

## Thông tin nhóm

- **Tên nhóm:** NguyenVuThanhLong (nhóm một người)
- **Lớp:** L3A
- **Nơi nộp:** repo GitHub https://github.com/nvl191/K5-L3A-Track3-DAY19-NguyenVuThanhLong-SyntheticDatasetLab (README một trang: [README.md](README.md); đề gốc: [BRIEF.md](BRIEF.md))
- **Task nhóm chọn:** Text-to-SQL trên một DB SQLite nhỏ (cửa hàng). Model viết một câu SELECT trả lời câu hỏi tiếng Việt; verifier chạy SQL trên 8 snapshot DB rồi so với SQL tham chiếu.

## Thành viên

| STT | Họ và tên            | MSSV        | Vai                                                               |
| --- | -------------------- | ----------- | ----------------------------------------------------------------- |
| 1   | Nguyễn Vũ Thanh Long | 2A202603635 | Làm một mình, cả ba vai: environment, verifier, dataset và README |
| 2   |                      |             |                                                                   |
| 3   |                      |             |                                                                   |

## NguyenVuThanhLong-2A202603635

### Phần việc phụ trách

Cả phần 1 (environment, verifier) và phần 2 (sinh, chấm, lọc):

- Phần 1: [env.py](env.py), [verifier.py](verifier.py), [make_tasks.py](make_tasks.py), [redteam.py](redteam.py)
- Phần 2: [generate.py](generate.py), [filter.py](filter.py), [README.md](README.md)

### Đóng góp cụ thể

- **Task và verifier.** 78 task sinh từ 13 template, 4 bậc khó. Verifier chỉ nhận câu `SELECT`/`WITH`, chạy trên DB read-only, timeout 2 giây, chạy trên 8 snapshot DB (cùng schema, dữ liệu khác). Kết quả so theo vị trí cột; hàng so như multiset, chỉ xét thứ tự khi gold có `ORDER BY`. Lỗi, timeout, rỗng đều là FAIL. Gold tự PASS 78/78 task.
- **Ca đã thử lừa.** 22 ca viết tay và một kiểm tra rò rỉ, bản cuối đúng kỳ vọng 23/23. Ca lọt ở bản đầu: đáp án hằng số và danh sách chép từ snapshot 0 (vá bằng nhiều snapshot), thiếu `DISTINCT` (lọt cả khi dùng 3 snapshot, vá bằng 8 snapshot), `WITH … DELETE` xoá sạch bảng khi DB ghi được (vá bằng `PRAGMA query_only`). Mutation test trên 359 biến thể gần đúng: số biến thể lọt qua giảm từ 51 (v1) xuống 30 (v2) rồi 17 (v3). Phần còn lọt gần như toàn lỗi biên `>` vs `>=`; chưa vá.
- **Dataset.** `llama3.2:3b` chạy 78 task × 8 lượt = 624 lượt, PASS 311 (0,498). `qwen2.5:7b` chạy 78 × 4 = 312 lượt, PASS 294 (0,942). Tổng 936 lượt, giữ **241 mẫu**, loại 695: 362 trùng SQL, 192 lỗi thực thi, 139 sai kết quả, 2 hậu lọc. Hậu lọc là kết quả của kiểm tay: verifier cho PASS nhưng SQL giữ cả nhóm 0 đơn, trái với đề.
- **Kiểm tay.** 29/30 mẫu khớp ([data/manual_check.md](data/manual_check.md)). Claude đọc lần đầu, tôi đọc lại và ra [29]/30 đồng ý; ca lệch (#8) là nguyên nhân của luật hậu lọc.
- **AI coding assistant:** có. Tôi dùng Claude Code để viết code, chạy thí nghiệm và soạn bản nháp README; đã ghi cả trong README.
- **Phần tôi trực tiếp làm, duyệt hoặc sửa:** tôi chọn hướng Text-to-SQL, đọc và hiểu toàn bộ `verifier.py` (vì sao chạy 8 snapshot, vì sao read-only), tự đọc lại 30 mẫu kiểm tay và tự chạy lại `python3 filter.py` để thấy số liệu khớp `data/stats.json`.

### Bằng chứng

- **Chạy lại toàn bộ:** `make all` (cần Python ≥ 3.9 và Ollama với `llama3.2:3b`, `qwen2.5:7b`).
- **Tính lại số liệu từ dữ liệu có sẵn, không gọi model:** `python3 redteam.py && python3 filter.py` → [data/stats.json](data/stats.json) (số lượt, số giữ, số loại) và [data/redteam_results.json](data/redteam_results.json).
- **Dữ liệu:** [data/kept.jsonl](data/kept.jsonl) (241 mẫu), [data/rejected_sample.jsonl](data/rejected_sample.jsonl) (mẫu bị loại kèm lý do), [data/raw_llama3.2-3b.jsonl](data/raw_llama3.2-3b.jsonl) và [data/raw_qwen2.5-7b.jsonl](data/raw_qwen2.5-7b.jsonl) (mọi lượt, cả FAIL).
- **Mã commit:** <điền sau khi commit và push>
- **Chưa làm, ghi đúng tình trạng:** chưa train thử trên dataset; chưa có người thứ hai kiểm 30 mẫu (chỉ tôi và Claude đọc); bậc 4 của llama gần như không có tín hiệu (19 task toàn FAIL). Chi tiết trong mục "Còn thiếu / giới hạn" của README.
