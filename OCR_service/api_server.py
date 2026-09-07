#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
api_server.py — 广告图片 OCR 网页后端（FastAPI 封装）

把 ad_ocr.py 暴露成 HTTP API，供电脑/手机浏览器网页调用：

  POST /ocr      上传图片(multipart file + 可选识别参数) -> 识别 JSON（按图片 MD5+参数缓存）
  GET  /config   服务默认识别参数与可选值（前端用于初始化下拉框）
  GET  /health   服务状态
  GET  /         前端网页（static/index.html，手机/电脑自适应）

启动：
    python api_server.py                                    # 默认结构模式
    python api_server.py --mode text --model-level mobile  # 轻量快跑
    python api_server.py --host 0.0.0.0 --port 8000      # 手机同局域网可访问

特性：
    - 引擎池：按 (mode, model_level, lang, device) 复用共享引擎，
      preprocess / 置信度 / 排序等“轻参数”按请求覆盖，不重新加载模型
    - 图片 MD5 + 识别参数 联合缓存（内存 + 磁盘 cache/ 目录），重复图片秒回
    - 上传大小限制（默认 10MB）、参数校验、错误兜底、CORS 放行（开发用）

依赖（requirements.txt 中已包含）：
    fastapi  uvicorn  python-multipart  opencv-python  numpy
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

from ad_ocr import AdOcrService, OcrConfig, setup_logging

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_CACHE_DIR = BASE_DIR / "cache"

app = FastAPI(title="广告图片 OCR 服务", version="1.3")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # 开发环境放开；上线请改为具体前端域名
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================================================
# 服务配置（在 main() 里注入命令行参数）
# ==========================================================================
class ServerConfig:
    ocr: OcrConfig = OcrConfig()
    max_upload_mb: float = 10.0
    cache_dir: Path = DEFAULT_CACHE_DIR
    cache_enabled: bool = True
    cache_max_entries: int = 1000


SERVER = ServerConfig()


# ==========================================================================
# 缓存：图片 MD5 -> 识别结果（内存 LRU + 磁盘 json 持久化）
# ==========================================================================
class JsonCache:
    def __init__(self, cache_dir: Path, enabled: bool, max_entries: int = 1000):
        self.enabled = enabled
        self.max_entries = max_entries
        self.cache_dir = Path(cache_dir)
        self._mem: Dict[str, Dict[str, Any]] = {}
        self._order: list = []
        self._lock = threading.Lock()
        if enabled:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path_of(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        with self._lock:
            hit = self._mem.get(key)
        if hit is None:
            hit_path = self._path_of(key)
            if hit_path.is_file():
                try:
                    hit = json.loads(hit_path.read_text(encoding="utf-8"))
                except Exception:
                    hit = None
                if hit:
                    with self._lock:
                        self._mem[key] = hit
                        self._touch(key)
        # 深拷贝，避免调用方篡改缓存
        return json.loads(json.dumps(hit)) if hit else None

    def put(self, key: str, payload: Dict[str, Any]) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._mem[key] = payload
            self._touch(key)
            while len(self._order) > self.max_entries:
                old = self._order.pop(0)
                self._mem.pop(old, None)
        try:
            self._path_of(key).write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass    # 磁盘写失败不影响内存缓存

    def _touch(self, key: str) -> None:
        if key in self._order:
            self._order.remove(key)
        self._order.append(key)

    @property
    def count(self) -> int:
        return len(self._order)


CACHE = JsonCache(DEFAULT_CACHE_DIR, enabled=True)


# ==========================================================================
# 引擎池：按 (mode, model_level, lang, device) 复用共享引擎
#
# 前端可以自由切换 structure/text、server/mobile、不同语言等参数；
# 这些参数决定模型本身，必须按配置各加载一个引擎。为避免每个请求都
# 重新加载重启模型（内存/时间爆炸），这里用一个有容量上限的 LRU 池：
#   - 命中同配置：直接复用，只更新“最近使用”顺序
#   - 未命中且池满：淘汰最久未用的引擎
# 而 preprocess / min_confidence / sort_blocks 属于“轻参数”，
# 识别时按请求传递给 recognize_image 覆盖，不涉及引擎重建。
# ==========================================================================
_ENGINE_POOL_SIZE = 4
_service_lock = threading.Lock()
_service_pool: "OrderedDict[str, AdOcrService]" = OrderedDict()


def _engine_key(cfg: OcrConfig) -> str:
    """决定“是否需要重新加载模型”的配置键。"""
    return "|".join([cfg.mode, cfg.model_level, cfg.lang, cfg.device])


def get_service(cfg: OcrConfig) -> AdOcrService:
    """按配置取共享引擎服务（同配置复用，超出容量淘汰最久未用）。"""
    key = _engine_key(cfg)
    with _service_lock:
        svc = _service_pool.get(key)
        if svc is not None:
            _service_pool.move_to_end(key)
        else:
            svc = AdOcrService(cfg, shared_engine=True)
            _service_pool[key] = svc
            while len(_service_pool) > _ENGINE_POOL_SIZE:
                _service_pool.popitem(last=False)
    return svc


def _parse_bool(value: Optional[str], default: bool = True) -> bool:
    """解析表单里的布尔值（'1'/'true'/'on' 等），空值用默认。"""
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _cache_key_of(raw: bytes, cfg: OcrConfig) -> str:
    """缓存键 = 图片字节 + 识别参数（不同参数组合分开缓存）。"""
    salt = "|".join([
        cfg.mode, cfg.model_level, cfg.lang, cfg.device,
        cfg.preprocess, str(cfg.min_confidence), str(cfg.sort_blocks),
    ])
    return hashlib.md5(salt.encode("utf-8") + b"|" + raw).hexdigest()


def _decode_image(raw: bytes) -> Optional[np.ndarray]:
    if cv2 is None:
        raise RuntimeError("缺少 opencv-python，请先按 requirements.txt 安装依赖")
    return cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)


# ==========================================================================
# API 路由
# ==========================================================================
@app.get("/health")
async def health() -> Dict[str, Any]:
    ready_svc = _service_pool.get(_engine_key(SERVER.ocr))
    ready = ready_svc is not None
    return {
        "status": "ok",
        "engine_ready": ready,
        "engine": ready_svc._engines.engine_name if ready else "未加载(首次调用时初始化)",
        "mode": SERVER.ocr.mode,
        "model_level": SERVER.ocr.model_level,
        "device": SERVER.ocr.device,
        "cache": {"enabled": CACHE.enabled, "entries": CACHE.count},
        "engine_pool": {"size": len(_service_pool), "max": _ENGINE_POOL_SIZE},
    }


@app.post("/ocr")
async def ocr_upload(
    file: UploadFile = File(...),
    mode: Optional[str] = Form(None),
    preprocess: Optional[str] = Form(None),
    lang: Optional[str] = Form(None),
    model_level: Optional[str] = Form(None),
    min_confidence: Optional[float] = Form(None),
    sort: Optional[str] = Form(None),
) -> Any:
    """上传图片并识别；识别参数可选，未传时使用服务器启动时的默认值。

    表单字段（与 ad_ocr.py CLI 参数一一对应）：
      mode           structure | text       版面分析 / 纯文本
      model_level    server | mobile        精度优先 / 轻量模型
      preprocess     auto | none | otsu | adaptive | fixed
      lang           ch | en | chinese_cht | japan | korean | latin
      min_confidence 0~1 的阈值（低于该值的文本行被过滤）
      sort           0/1，是否按阅读顺序排序
    """
    base = SERVER.ocr
    try:
        cfg = OcrConfig(
            mode=mode or base.mode,
            lang=lang or base.lang,
            model_level=model_level or base.model_level,
            preprocess=preprocess or base.preprocess,
            device=base.device,
            min_confidence=(base.min_confidence
                            if min_confidence is None else min_confidence),
            sort_blocks=_parse_bool(sort, base.sort_blocks),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"参数不合法: {exc}") from exc

    t0 = time.perf_counter()
    raw = await file.read()

    if not raw:
        raise HTTPException(status_code=400, detail="上传内容为空")
    if len(raw) > int(SERVER.max_upload_mb * 1024 * 1024):
        raise HTTPException(
            status_code=413,
            detail=(
                f"图片过大：{len(raw) / 1024 / 1024:.1f}MB "
                f"超过上限 {SERVER.max_upload_mb:.0f}MB"
            ),
        )

    img_name = file.filename or "upload.jpg"
    key = _cache_key_of(raw, cfg)

    # 1) 命中缓存直接返回
    cached = CACHE.get(key)
    if cached is not None:
        cached["cached"] = True
        cached["cached_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return cached

    # 2) 解码（字节流，兼容中文文件名）
    img = await run_in_threadpool(_decode_image, raw)
    if img is None:
        raise HTTPException(
            status_code=400, detail="无法解码图片，请上传 jpg/png/webp 等图片"
        )

    # 3) 识别（引擎初始化/推理都在独立线程，避免阻塞事件循环）
    svc = await run_in_threadpool(get_service, cfg)
    try:
        result = await run_in_threadpool(
            svc.recognize_image, img, img_name,
            cfg.preprocess, cfg.min_confidence, cfg.sort_blocks,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"识别失败({type(exc).__name__}): {exc}",
        )

    payload: Dict[str, Any] = {
        "md5": key,
        "cached": False,
        "server_elapsed_sec": round(time.perf_counter() - t0, 2),
        "mode": cfg.mode,
        "model_level": cfg.model_level,
        "lang": cfg.lang,
        "min_confidence": cfg.min_confidence,
        "sort_blocks": cfg.sort_blocks,
        **result,
    }
    CACHE.put(key, payload)
    return payload


@app.get("/config")
async def config_info() -> Dict[str, Any]:
    """返回服务默认识别参数与可选值，供前端初始化下拉框。"""
    cfg = SERVER.ocr
    return {
        "mode": cfg.mode,
        "model_level": cfg.model_level,
        "preprocess": cfg.preprocess,
        "lang": cfg.lang,
        "device": cfg.device,
        "min_confidence": cfg.min_confidence,
        "sort_blocks": cfg.sort_blocks,
        "choices": {
            "mode": ["structure", "text"],
            "preprocess": ["auto", "none", "otsu", "adaptive", "fixed"],
            "model_level": ["server", "mobile"],
            "lang": ["ch", "en", "chinese_cht", "japan", "korean", "latin"],
        },
    }


# 静态前端（/ 与 /index.html）
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


# ==========================================================================
# 入口
# ==========================================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="api_server.py",
        description="广告图片 OCR 网页后端（FastAPI）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python api_server.py\n"
            "  python api_server.py --mode text --model-level mobile --port 8000\n"
            "  浏览器打开: http://127.0.0.1:8000 （手机与电脑同网段时用电脑 IP）\n"
        ),
    )
    p.add_argument("--mode", choices=("structure", "text"), default="structure")
    p.add_argument("--model-level", choices=("server", "mobile"), default="server",
                   help="server=精度优先；mobile=PP-OCRv5 轻量模型")
    p.add_argument("--preprocess", choices=("none", "otsu", "adaptive", "fixed", "auto"),
                   default="auto")
    p.add_argument("--lang", default="ch")
    p.add_argument("--device", default="cpu", choices=("cpu", "cuda"))
    p.add_argument("--min-confidence", type=float, default=0.0)
    p.add_argument("--max-upload-mb", type=float, default=10.0)
    p.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--cache-max-entries", type=int, default=1000)
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--verbose", "-v", action="store_true")
    return p


def main(argv: Optional[list] = None) -> None:
    args = build_parser().parse_args(argv)
    setup_logging(args.verbose)

    SERVER.ocr = OcrConfig(
        mode=args.mode,
        model_level=args.model_level,
        preprocess=args.preprocess,
        lang=args.lang,
        device=args.device,
        min_confidence=args.min_confidence,
    )
    SERVER.max_upload_mb = args.max_upload_mb
    SERVER.cache_dir = Path(args.cache_dir)
    SERVER.cache_enabled = not args.no_cache
    SERVER.cache_max_entries = args.cache_max_entries

    global CACHE
    CACHE = JsonCache(SERVER.cache_dir, SERVER.cache_enabled,
                      SERVER.cache_max_entries)

    import uvicorn

    print("=" * 56)
    print("广告图片 OCR 服务已启动")
    print(f"  模式      : {SERVER.ocr.mode} / {SERVER.ocr.model_level}")
    print(f"  引擎池    : 最多 {_ENGINE_POOL_SIZE} 套共享引擎（网页可按图切换参数）")
    print(f"  缓存      : {'开启 -> ' + str(SERVER.cache_dir) if SERVER.cache_enabled else '关闭'}")
    print(f"  网页地址  : http://{args.host}:{args.port}  (手机访问用电脑局域网 IP)")
    print(f"  接口文档  : http://{args.host}:{args.port}/docs")
    print("=" * 56)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
