# Kiểm tay verifier: 30 mẫu ngẫu nhiên

Mẫu: `data/manual_check_sample.jsonl` (15 PASS + 15 FAIL, `random.Random(0)`, tạo bởi `filter.py`).
**Người đọc: Claude (AI coding assistant), không phải người.** Mỗi mẫu được đọc với câu hỏi, gold SQL và SQL của model, rồi phán đoán SQL có đúng ngữ nghĩa không (không chỉ trùng kết quả).
Cần một người đọc lại ít nhất vài mẫu, đặc biệt #8 và #12.

**Đồng ý: 29/30.** PASS đúng 14/15, FAIL đúng 15/15.

| # | model | task | verifier | đọc tay | khớp | ghi chú |
|---|---|---|---|---|---|---|
| 0 | qwen2.5:7b | t4-04 | PASS | đúng | ✔ |  |
| 1 | qwen2.5:7b | t3-13 | PASS | đúng | ✔ |  |
| 2 | qwen2.5:7b | t2-17 | PASS | đúng | ✔ |  |
| 3 | qwen2.5:7b | t4-12 | PASS | đúng | ✔ |  |
| 4 | llama3.2:3b | t4-14 | PASS | đúng | ✔ |  |
| 5 | llama3.2:3b | t1-06 | PASS | đúng | ✔ |  |
| 6 | llama3.2:3b | t3-06 | PASS | đúng | ✔ |  |
| 7 | qwen2.5:7b | t4-13 | PASS | đúng | ✔ |  |
| 8 | llama3.2:3b | t2-14 | PASS | sai | ✘ LỆCH | Verifier PASS nhưng SQL SAI: COUNT(CASE WHEN ...) + GROUP BY giữ cả trạng thái có 0 đơn, trong khi đề yêu cầu bỏ qua. Ở cả 8 snapshot trạng thái nào cũng có đơn nên không phân biệt được. |
| 9 | qwen2.5:7b | t2-11 | PASS | đúng | ✔ |  |
| 10 | qwen2.5:7b | t3-19 | PASS | đúng | ✔ |  |
| 11 | llama3.2:3b | t3-01 | PASS | đúng | ✔ |  |
| 12 | llama3.2:3b | t4-14 | PASS | đúng | ✔ | Đúng trên DB này; GROUP BY name (thay vì id) sẽ gộp hai khách trùng tên, nhưng tên khách trong env là duy nhất. |
| 13 | qwen2.5:7b | t2-04 | PASS | đúng | ✔ |  |
| 14 | llama3.2:3b | t3-10 | PASS | đúng | ✔ |  |
| 15 | llama3.2:3b | t4-00 | FAIL | sai | ✔ |  |
| 16 | llama3.2:3b | t2-00 | FAIL | sai | ✔ |  |
| 17 | llama3.2:3b | t4-17 | FAIL | sai | ✔ |  |
| 18 | qwen2.5:7b | t4-02 | FAIL | sai | ✔ |  |
| 19 | llama3.2:3b | t4-01 | FAIL | sai | ✔ |  |
| 20 | llama3.2:3b | t2-01 | FAIL | sai | ✔ |  |
| 21 | llama3.2:3b | t2-01 | FAIL | sai | ✔ |  |
| 22 | llama3.2:3b | t4-04 | FAIL | sai | ✔ | SQL hỏng thật (thiếu khoảng trắng: product_idHAVING). |
| 23 | llama3.2:3b | t4-05 | FAIL | sai | ✔ |  |
| 24 | llama3.2:3b | t2-14 | FAIL | sai | ✔ |  |
| 25 | llama3.2:3b | t4-05 | FAIL | sai | ✔ |  |
| 26 | llama3.2:3b | t1-17 | FAIL | sai | ✔ |  |
| 27 | llama3.2:3b | t2-01 | FAIL | sai | ✔ |  |
| 28 | llama3.2:3b | t2-04 | FAIL | sai | ✔ |  |
| 29 | llama3.2:3b | t2-03 | FAIL | sai | ✔ |  |
