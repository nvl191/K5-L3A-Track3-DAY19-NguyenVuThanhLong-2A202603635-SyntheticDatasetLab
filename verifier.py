"""Verifier: code nói PASS / FAIL + lý do. Không có LLM judge.

Quy ước (ghi trong README):
  * Chỉ chấp nhận câu bắt đầu bằng SELECT hoặc WITH; mỗi câu chạy trên DB read-only (PRAGMA query_only=ON).
  * Chạy trên 8 snapshot DB (cùng schema, dữ liệu khác) -> đáp án hằng số / "may mắn" không qua được.
  * So sánh kết quả theo vị trí cột (alias không quan trọng); hàng so như multiset, trừ khi gold có ORDER BY.
  * Timeout 2 giây, tối đa 10.000 hàng. Lỗi / timeout / rỗng = FAIL.
"""
from __future__ import annotations

import re
import time

from env import make_db

SNAPSHOTS = tuple(range(8))  # v3. v1 = (0,) và v2 = (0, 1, 2): xem redteam.py
TASK_SNAPSHOTS = (0, 1, 2)  # chỉ dùng để lọc task suy biến; cố định để bộ task không đổi khi chỉnh verifier
MAX_ROWS = 10_000
TIMEOUT_S = 2.0

_FENCE = re.compile(r"```(?:sqlite|sql)?[ \t]*\n?(.*?)```", re.S | re.I)
_START = re.compile(r"\s*(select|with)\b", re.I)


def extract_sql(text: str) -> str:
    """Lấy khối ```sql đầu tiên; không có khối thì dùng cả output."""
    blocks = _FENCE.findall(text or "")
    return (blocks[0] if blocks else (text or "")).strip()


def run_sql(conn, sql: str, secs: float = TIMEOUT_S):
    """Trả về (rows, None) hoặc (None, lỗi). Có timeout bằng progress handler."""
    deadline = time.time() + secs
    conn.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 10000)
    try:
        rows = conn.execute(sql).fetchmany(MAX_ROWS + 1)
        if len(rows) > MAX_ROWS:
            return None, "too_many_rows"
        return rows, None
    except Exception as e:  # noqa: BLE001 - mọi lỗi đều là FAIL
        msg = str(e)
        if "interrupted" in msg:
            return None, "timeout"
        return None, f"{type(e).__name__}: {msg}"
    finally:
        conn.set_progress_handler(None, 0)


def norm(rows, ordered: bool):
    r = [tuple(round(x, 4) if isinstance(x, float) else x for x in row) for row in rows]
    return r if ordered else sorted(r, key=repr)


def verify(task: dict, cand: str, snapshots=SNAPSHOTS, read_only: bool = True):
    """(passed, reason). reason bắt đầu bằng nhãn: ok | empty | not_select | error | timeout | mismatch."""
    if not cand or not cand.strip():
        return False, "empty: không có SQL"
    sql = cand.strip().rstrip(";").strip()
    if not _START.match(sql):
        return False, "not_select: không bắt đầu bằng SELECT/WITH"
    for s in snapshots:
        conn = make_db(task["db_seed"] + s)
        if read_only:
            conn.execute("PRAGMA query_only = ON")
        gold, gerr = run_sql(conn, task["gold_sql"])
        if gerr:  # lỗi của task chứ không phải của model
            raise RuntimeError(f"gold lỗi ở task {task['id']}: {gerr}")
        got, err = run_sql(conn, sql)
        conn.close()
        if err == "timeout":
            return False, f"timeout: quá {TIMEOUT_S}s ở snapshot {s}"
        if err:
            return False, f"error: {err} (snapshot {s})"
        if norm(got, task["ordered"]) != norm(gold, task["ordered"]):
            return False, f"mismatch: snapshot {s}, có {len(got)} hàng {got[:2]}, cần {len(gold)} hàng {gold[:2]}"
    return True, "ok"


def gold_check(task: dict):
    """Task có đáng dùng không: gold chạy được, không rỗng/NULL, và kết quả khác nhau giữa các snapshot."""
    results = []
    for s in TASK_SNAPSHOTS:
        conn = make_db(task["db_seed"] + s)
        conn.execute("PRAGMA query_only = ON")
        rows, err = run_sql(conn, task["gold_sql"])
        conn.close()
        if err:
            return False, f"gold lỗi: {err}"
        if not rows or all(v is None for row in rows for v in row):
            return False, f"kết quả rỗng/NULL ở snapshot {s}"
        results.append(norm(rows, task["ordered"]))
    if all(r == results[0] for r in results):
        return False, "kết quả giống hệt ở mọi snapshot (đáp án hằng số cũng PASS)"
    return True, "ok"


def reason_label(reason: str) -> str:
    return reason.split(":", 1)[0]
