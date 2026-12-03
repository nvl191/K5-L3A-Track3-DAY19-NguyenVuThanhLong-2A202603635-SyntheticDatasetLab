"""Sinh task, chạy reference check (gold phải PASS chính nó) và ghi data/tasks.jsonl."""
import json
import os
from collections import Counter

from env import build_tasks
from verifier import verify

os.makedirs("data", exist_ok=True)
tasks, dropped = build_tasks(per_tier=20)
bad = [t["id"] for t in tasks if not verify(t, t["gold_sql"])[0]]
assert not bad, f"reference check hỏng: {bad}"
with open("data/tasks.jsonl", "w") as f:
    for t in tasks:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
with open("data/tasks_dropped.jsonl", "w") as f:
    for d in dropped:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")
print(f"tasks: {len(tasks)} giữ, {len(dropped)} loại do suy biến; reference check: {len(tasks)}/{len(tasks)} PASS")
print("theo tier:", dict(sorted(Counter(t["tier"] for t in tasks).items())))
print("lý do loại:", Counter(d["reason"].split(" ở ")[0] for d in dropped).most_common())
