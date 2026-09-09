# -*- coding: utf-8 -*-
"""命令行批量 OCR 工具（进度显示 + JSON 输出）。

示例:
    python tools/ocr_cli.py sample1.png sample2.jpg --out result.json
    python tools/ocr_cli.py ads/*.png --enhance always --pretty
    python tools/ocr_cli.py some_dir --workers 4
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ocr_core import (
    OcrBackendMissing,
    OcrConfig,
    OcrEngine,
    OcrError,
    OcrInputError,
    OcrTimeoutError,
)

_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")


def _utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="广告图 OCR（中英文，含版面分析）")
    p.add_argument("inputs", nargs="+", help="图片文件或目录（支持通配符展开）")
    p.add_argument("-o", "--out", default="", help="输出 JSON 文件路径（默认打印到 stdout）")
    p.add_argument("--pretty", action="store_true", help="JSON 美化输出")
    p.add_argument("--enhance", choices=["auto", "always", "never"], default=None,
                   help="艺术字/花体字增强策略（二值化等变体）")
    p.add_argument("--lang", choices=["ch", "en"], default=None, help="ch=中英混合（默认）")
    p.add_argument("--max-side", type=int, default=None, help="最长边上限 px")
    p.add_argument("--max-mp", type=float, default=None, help="像素总量上限（百万像素）")
    p.add_argument("--min-conf", type=float, default=None, help="最低识别置信度")
    p.add_argument("--read-mode", choices=["auto", "row", "column"], default=None)
    p.add_argument("--layout-off", action="store_true", help="关闭版面分析")
    p.add_argument("--workers", type=int, default=None, help="并行线程数（默认 CPU 核数）")
    p.add_argument("--no-progress", action="store_true", help="关闭进度显示")
    return p


def _make_config(args: argparse.Namespace) -> OcrConfig:
    cfg = OcrConfig.from_env()
    if args.enhance:
        cfg.enhance_mode = args.enhance
    if args.lang:
        cfg.lang = args.lang
    if args.max_side:
        cfg.max_image_side = args.max_side
    if args.max_mp:
        cfg.max_megapixels = args.max_mp
    if args.min_conf is not None:
        cfg.min_confidence = args.min_conf
    if args.read_mode:
        cfg.read_mode = args.read_mode
    if args.layout_off:
        cfg.layout_mode = "off"
    return cfg


def _collect_files(inputs: List[str]) -> List[str]:
    files: List[str] = []
    for raw in inputs:
        if os.path.isdir(raw):
            for root, _, names in os.walk(raw):
                for n in names:
                    if n.lower().endswith(_IMAGE_EXTS):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(raw):
            files.append(raw)
        else:
            raise FileNotFoundError(f"路径不存在: {raw}")
    return files


def _work_one(engine: OcrEngine, path: str, config: OcrConfig) -> Dict[str, Any]:
    t0 = time.time()
    try:
        data = engine.run(path, config=config)
        return {"file": path, "success": True, "elapsed_s": round(time.time() - t0, 2), "data": data}
    except OcrInputError as e:
        return {"file": path, "success": False, "error": f"输入错误: {e}"}
    except OcrTimeoutError as e:
        return {"file": path, "success": False, "error": f"超时: {e}"}
    except OcrBackendMissing as e:
        return {"file": path, "success": False, "error": str(e)}
    except OcrError as e:
        return {"file": path, "success": False, "error": f"OCR 失败: {e}"}
    except Exception as e:  # noqa: BLE001
        return {"file": path, "success": False, "error": f"内部错误: {e}"}


def main() -> int:
    _utf8_stdout()
    args = build_parser().parse_args()
    try:
        files = _collect_files(args.inputs)
    except OSError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 2
    if not files:
        print("没有找到可处理的图片", file=sys.stderr)
        return 2

    try:
        config = _make_config(args)
        engine = OcrEngine(config)
        engine.ensure_loaded()
    except OcrBackendMissing as e:
        print(f"错误: {e}", file=sys.stderr)
        return 3
    except OcrError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 3

    workers = args.workers or os.cpu_count() or 1
    print(f"backend={engine.backend} 图片={len(files)} 并发={workers}", file=sys.stderr)

    results: List[Dict[str, Any]] = []

    def log_progress(i: int, name: str = "") -> None:
        if not args.no_progress:
            sys.stderr.write(f"\r[{i}/{len(files)}] {name[:60]}")
            sys.stderr.flush()

    if workers > 1 and len(files) > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_work_one, engine, f, config): f for f in files}
            for i, fut in enumerate(as_completed(futs), 1):
                r = fut.result()
                results.append(r)
                log_progress(i, r.get("file", ""))
    else:
        for i, f in enumerate(files, 1):
            results.append(_work_one(engine, f, config))
            log_progress(i, f)
    if not args.no_progress:
        sys.stderr.write("\n")
        sys.stderr.flush()

    order = {f: i for i, f in enumerate(files)}
    results.sort(key=lambda r: order.get(r.get("file", ""), 0))
    succeeded = sum(1 for r in results if r.get("success"))
    payload = {
        "app": "ocr-ad-cli",
        "backend": engine.backend,
        "config": config.__dict__,
        "total": len(results),
        "succeeded": succeeded,
        "failed": len(results) - succeeded,
        "results": results,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2 if args.pretty else None)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"已写出: {args.out}", file=sys.stderr)
    else:
        print(text)
    return 0 if succeeded == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
