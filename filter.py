"""Chấm lại TOÀN BỘ pool bằng verifier hiện tại, lọc, dedupe, đếm. Mọi số trong README lấy từ data/stats.json.

Đầu ra:
  data/kept.jsonl             lượt PASS sau dedupe (một dòng = một mẫu SFT: prompt -> completion)
  data/rejected_sample.jsonl  mẫu bị loại kèm lý do (chọn đều theo loại lý do)
  data/stats.json             số liệu
  data/manual_check_sample.jsonl  30 mẫu ngẫu nhiên (15 PASS, 15 FAIL) để đọc tay kiểm verifier
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import re

from verifier import extract_sql, reason_label, verify, SNAPSHOTS


def norm_sql(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().rstrip(";")).strip().lower()


def post_filter(task: dict, sql: str):
    """Luật hậu lọc rút ra từ kiểm tay (data/manual_check.md, mẫu #8): verifier cho PASS nhưng SQL giữ cả nhóm 0 hàng
    (COUNT(CASE WHEN ...) + GROUP BY, không có WHERE), trái với đề "bỏ qua nhóm không có đơn". Trả về lý do loại hoặc None."""
    if os.environ.get("PF_OFF"):  # chỉ để tái tạo đúng mẫu kiểm tay đã đọc (trước khi có luật này)
        return None
    if task["template"] == "group_status" and " where " not in " " + norm_sql(sql) + " ":
        return "post_filter: không có WHERE nên giữ cả nhóm 0 đơn, trái với đề"
    return None


def main():
    tasks = {t["id"]: t for t in map(json.loads, open("data/tasks.jsonl"))}
    runs = []
    for f in sorted(glob.glob("data/raw_*.jsonl")):
        runs += [json.loads(l) for l in open(f)]

    changed = 0
    for r in runs:  # chấm lại bằng verifier hiện tại
        sql = extract_sql(r["raw_output"])
        ok, why = verify(tasks[r["task_id"]], sql)
        changed += (ok != r["passed"])
        r["extracted_sql"], r["passed_original"], r["passed"], r["vpass"], r["reason"] = sql, r["passed"], ok, ok, why

    stats = {"verifier_snapshots": len(SNAPSHOTS), "tasks_total": len(tasks), "regrade_changed_verdict": changed, "models": {}}
    kept, seen = [], set()
    for model in sorted({r["model"] for r in runs}):
        R = [r for r in runs if r["model"] == model]
        by_task = collections.defaultdict(list)
        for r in R:
            by_task[r["task_id"]].append(r["passed"])
        ks = sorted({len(v) for v in by_task.values()})
        k = ks[0]
        n_pass = sum(r["passed"] for r in R)
        p = n_pass / len(R)
        mixed = sum(1 for v in by_task.values() if 0 < sum(v) < len(v))
        all_pass = sum(1 for v in by_task.values() if sum(v) == len(v))
        all_fail = sum(1 for v in by_task.values() if sum(v) == 0)
        model_kept = pf_n = 0
        for r in R:
            if not r["passed"]:
                continue
            why_pf = post_filter(tasks[r["task_id"]], r["extracted_sql"])
            if why_pf:
                r["reason"], r["passed"], r["post_filtered"] = why_pf, False, True
                pf_n += 1
                continue
            key = (r["task_id"], norm_sql(r["extracted_sql"]))
            if key in seen:
                r["reason"] = "duplicate: trùng một mẫu PASS đã giữ"
                r["passed"] = False
                r["dedup_dropped"] = True
                continue
            seen.add(key)
            t = tasks[r["task_id"]]
            kept.append({"task_id": r["task_id"], "tier": t["tier"], "model": model, "prompt": r["prompt"],
                         "completion": f"```sql\n{r['extracted_sql']}\n```", "sql": r["extracted_sql"], "question": t["question"]})
            model_kept += 1
        tiers = {}
        for tier in sorted({t["tier"] for t in tasks.values()}):
            rr = [r for r in R if r["tier"] == tier]
            tiers[str(tier)] = {"runs": len(rr), "pass": sum(r["vpass"] for r in rr)}
            tiers[str(tier)]["pass_rate"] = round(tiers[str(tier)]["pass"] / len(rr), 3) if rr else None
        fail_reasons = collections.Counter(reason_label(r["reason"]) for r in R if not r["passed"] and not r.get("dedup_dropped") and not r.get("post_filtered"))
        stats["models"][model] = {
            "tasks": len(by_task), "k_per_task": k, "runs": len(R), "pass": n_pass, "pass_rate": round(p, 3),
            "kept_after_dedupe": model_kept, "post_filter_removed": pf_n, "duplicates_dropped": n_pass - model_kept - pf_n,
            "tasks_with_at_least_one_pass": len(by_task) - all_fail, "tasks_mixed_pass_and_fail": mixed,
            "tasks_all_pass": all_pass, "tasks_all_fail": all_fail,
            "mixed_predicted_if_same_p_for_all_tasks": round(len(by_task) * (1 - p ** k - (1 - p) ** k), 1),
            "pass_rate_by_tier": tiers, "fail_reasons": dict(fail_reasons.most_common()),
        }
    stats["kept_total"] = len(kept)
    stats["kept_by_tier"] = dict(sorted(collections.Counter(str(k["tier"]) for k in kept).items()))

    rng = random.Random(0)
    rejected = [r for r in runs if not r["passed"]]
    by_reason = collections.defaultdict(list)
    for r in rejected:
        by_reason[reason_label(r["reason"])].append(r)
    sample = []
    for lab, rs in sorted(by_reason.items()):
        for r in rng.sample(rs, min(6, len(rs))):
            sample.append({"task_id": r["task_id"], "model": r["model"], "question": tasks[r["task_id"]]["question"],
                           "sql": r["extracted_sql"], "reason": r["reason"][:220]})
    stats["rejected_total"] = len(rejected)
    stats["rejected_by_reason"] = {k: len(v) for k, v in sorted(by_reason.items())}

    final_pass = [r for r in runs if r["passed"]]
    manual = [("PASS", r) for r in rng.sample(final_pass, 15)] + [("FAIL", r) for r in rng.sample([r for r in rejected if reason_label(r["reason"]) != "duplicate"], 15)]
    if not os.path.exists("data/manual_check_sample.jsonl"):  # đóng băng: mẫu đã đọc tay không được đổi
        with open("data/manual_check_sample.jsonl", "w") as f:
            for i, (v, r) in enumerate(manual):
                f.write(json.dumps({"i": i, "verifier": v, "task_id": r["task_id"], "model": r["model"], "question": tasks[r["task_id"]]["question"],
                                    "gold_sql": tasks[r["task_id"]]["gold_sql"], "sql": r["extracted_sql"], "reason": r["reason"][:160]}, ensure_ascii=False) + "\n")

    for name, rows in (("kept", kept), ("rejected_sample", sample)):
        with open(f"data/{name}.jsonl", "w") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    json.dump(stats, open("data/stats.json", "w"), ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
