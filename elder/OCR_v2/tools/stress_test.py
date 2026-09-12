# -*- coding: utf-8 -*-
"""并发压测：模拟多用户同时调用 /api/v1/ocr，验证并发稳定不崩。

用法:
    python tools/stress_test.py --url http://127.0.0.1:8000/api/v1/ocr \
        --image ../../../samples/sample_ad_1.png --count 10 --workers 5
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from client_demo import post_ocr  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="OCR 服务并发压测")
    ap.add_argument("--url", default="http://127.0.0.1:8000/api/v1/ocr")
    ap.add_argument("--image", default="../../../samples/sample_ad_1.png")
    ap.add_argument("--count", type=int, default=10, help="总请求数")
    ap.add_argument("--workers", type=int, default=5, help="并发线程数（模拟同时用户数）")
    ap.add_argument("--params", default="")
    args = ap.parse_args()

    if not os.path.exists(args.image):
        print("图片不存在:", args.image, file=sys.stderr)
        return 2

    results: list = []
    lock = threading.Lock()
    sem = threading.Semaphore(args.workers)

    def call(i: int) -> None:
        with sem:
            t0 = time.time()
            try:
                status, body = post_ocr(args.url, args.image, args.params, timeout=240)
                ok = status == 200 and body.get("code") == 0
                msg = (body.get("message") or "")[:80]
            except Exception as e:  # noqa: BLE001
                ok, status, msg = False, -1, f"异常: {e}"[:120]
            with lock:
                results.append({
                    "idx": i, "ok": ok, "elapsed": round(time.time() - t0, 3),
                    "status": status, "msg": msg,
                })

    threads = [threading.Thread(target=call, args=(i,)) for i in range(args.count)]
    t0 = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.time() - t0

    ok = [r for r in results if r["ok"]]
    fail = [r for r in results if not r["ok"]]
    el = sorted(r["elapsed"] for r in results)
    print("=== OCR 并发压测结果 ===")
    print(f"请求总数: {len(results)}  成功: {len(ok)}  失败: {len(fail)}  总耗时: {wall:.2f}s")
    if el:
        p95 = el[min(len(el) - 1, int(len(el) * 0.95))]
        print(f"单请求耗时(s): min={el[0]:.2f} avg={statistics.mean(el):.2f} "
              f"p50={el[len(el)//2]:.2f} p95={p95:.2f} max={el[-1]:.2f}")
    for r in fail[:10]:
        print("失败:", json.dumps(r, ensure_ascii=False))
    print("结论:", "PASS（服务稳定）" if not fail else "FAIL（存在失败请求）")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
