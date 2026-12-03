# Chạy lại toàn bộ (cần Ollama + 2 model đã pull). Xoá data/raw_*.jsonl nếu muốn sinh lại từ đầu.
.PHONY: all tasks generate redteam filter
all: tasks generate redteam filter
tasks:
	python3 make_tasks.py
generate:
	python3 generate.py --model llama3.2:3b --k 8 --workers 3 --out data/raw_llama3.2-3b.jsonl
	python3 generate.py --model qwen2.5:7b --k 4 --workers 3 --out data/raw_qwen2.5-7b.jsonl
redteam:
	python3 redteam.py
filter:
	python3 filter.py
