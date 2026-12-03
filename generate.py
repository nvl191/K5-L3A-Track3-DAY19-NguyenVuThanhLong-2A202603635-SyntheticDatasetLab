"""Cho model chạy nhiều lượt trên mỗi task, chấm bằng verifier, ghi MỌI lượt (cả FAIL) vào JSONL.

  python3 generate.py --model llama3.2:3b --k 6 --out data/raw_llama3.2-3b.jsonl
Chạy lại được: lượt (task, run_idx) đã có trong file thì bỏ qua.
"""
import argparse
import json
import os
import time
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor

from env import make_prompt
from verifier import extract_sql, verify

OLLAMA = "http://localhost:11434/api/chat"


def ask(model, prompt, temperature, seed, timeout=180):
    body = {"model": model, "stream": False, "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": temperature, "seed": seed, "num_predict": 400}}
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["message"]["content"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--k", type=int, default=6, help="số lượt mỗi task")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--per-tier", type=int, default=0, help="chỉ lấy N task đầu mỗi tier (pilot); 0 = tất cả")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    tasks = [json.loads(l) for l in open("data/tasks.jsonl")]
    if a.per_tier:
        cnt, keep = {}, []
        for t in tasks:
            cnt[t["tier"]] = cnt.get(t["tier"], 0) + 1
            if cnt[t["tier"]] <= a.per_tier:
                keep.append(t)
        tasks = keep
    done = set()
    if os.path.exists(a.out):
        done = {(r["task_id"], r["run_idx"]) for r in map(json.loads, open(a.out))}
    jobs = [(t, i) for i in range(a.k) for t in tasks if (t["id"], i) not in done]
    print(f"{a.model}: {len(tasks)} task x {a.k} lượt, còn {len(jobs)} lượt cần chạy", flush=True)

    def work(job):
        t, i = job
        prompt = make_prompt(t)
        seed = zlib.crc32(f"{t['id']}:{i}".encode()) % 2**31
        t0 = time.time()
        try:
            out = ask(a.model, prompt, a.temperature, seed)
        except Exception as e:  # noqa: BLE001
            return {"task_id": t["id"], "run_idx": i, "model": a.model, "error": str(e)}
        sql = extract_sql(out)
        ok, why = verify(t, sql)
        return {"task_id": t["id"], "tier": t["tier"], "run_idx": i, "model": a.model, "temperature": a.temperature,
                "seed": seed, "prompt": prompt, "raw_output": out, "extracted_sql": sql, "passed": ok, "reason": why,
                "secs": round(time.time() - t0, 2)}

    n = ok_n = 0
    with open(a.out, "a") as f, ThreadPoolExecutor(a.workers) as ex:
        for rec in ex.map(work, jobs):
            if "error" in rec:  # lỗi gọi API: không ghi, chạy lại sẽ bù
                print("API lỗi:", rec["task_id"], rec["error"], flush=True)
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
            ok_n += rec["passed"]
            if n % 20 == 0:
                print(f"  {n}/{len(jobs)} lượt, PASS {ok_n}", flush=True)
    print(f"xong: {n} lượt mới, PASS {ok_n}")


if __name__ == "__main__":
    main()
