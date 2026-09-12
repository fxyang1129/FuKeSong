# -*- coding: utf-8 -*-
"""前端对接参考——最小 HTTP 客户端（仅标准库 urllib，无第三方依赖）。

用法:
    # 同步
    python client_demo.py --url http://127.0.0.1:8000/api/v1/ocr --file sample.png

    # 异步（带进度轮询，适合大图/超高并发）
    python client_demo.py --url http://127.0.0.1:8000/api/v1 --file sample.png --async
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
import uuid


def multipart_body(file_path: str, boundary: str, params: str = "") -> bytes:
    """构造 multipart/form-data：file 字段 + 可选 params(JSON) 字段。"""
    with open(file_path, "rb") as f:
        file_bytes = f.read()
    parts = []
    if params:
        parts.append(f"--{boundary}\r\n".encode())
        parts.append(b"Content-Disposition: form-data; name=\"params\"\r\n\r\n")
        parts.append(params.encode("utf-8"))
        parts.append(b"\r\n")
    parts.append(f"--{boundary}\r\n".encode())
    parts.append(
        f'Content-Disposition: form-data; name="file"; filename="{os.path.basename(file_path)}"\r\n'.encode()
    )
    parts.append(b"Content-Type: application/octet-stream\r\n\r\n")
    parts.append(file_bytes)
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts)


def post_ocr(url: str, file_path: str, params: str = "", timeout: float = 180.0):
    boundary = "----codex" + uuid.uuid4().hex
    body = multipart_body(file_path, boundary, params)
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def get_json(url: str, timeout: float = 30.0):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="OCR HTTP 客户端示例")
    parser.add_argument("--url", required=True, help="接口地址，如 http://127.0.0.1:8000/api/v1/ocr")
    parser.add_argument("--file", required=True, help="图片路径")
    parser.add_argument("--params", default="", help="可选 JSON 参数，如 {\"enhance_mode\":\"always\"}")
    parser.add_argument("--async", dest="use_async", action="store_true", help="使用异步接口")
    parser.add_argument("--poll", type=float, default=0.3, help="异步轮询间隔(秒)")
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args()

    if args.use_async:
        base = args.url.rstrip("/")
        # 异步接口基础地址兼容 /api/v1 与 /api/v1/ocr（. 自动去尾拼子路径）
        if base.endswith("/ocr/async"):
            base = base[: -len("/ocr/async")]
        elif base.endswith("/ocr"):
            base = base[: -len("/ocr")]
        status, body = post_ocr(base + "/ocr/async", args.file, args.params, args.timeout)
        print("创建任务:", json.dumps(body, ensure_ascii=False))
        job_id = (body.get("data") or {}).get("job_id")
        if not job_id:
            return 1
        while True:
            _, jb = get_json(base + f"/ocr/jobs/{job_id}")
            data = jb.get("data") or {}
            if data.get("status") in ("done", "failed"):
                print("\n最终状态:", json.dumps(jb, ensure_ascii=False, indent=2))
                return 0 if data.get("status") == "done" else 1
            sys.stderr.write(
                f"\r进度: {data.get('progress', 0)}% [{data.get('stage', '')}] {data.get('message', '')}"
            )
            sys.stderr.flush()
            time.sleep(args.poll)
    else:
        base = args.url.rstrip("/")
        status, body = post_ocr(base, args.file, args.params, args.timeout)
        print(json.dumps(body, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
