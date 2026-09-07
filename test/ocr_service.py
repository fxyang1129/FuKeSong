# -*- coding: utf-8 -*-
"""OCR HTTP 后端（FastAPI）—— 面向前端/并发调用的服务层。

特性：
- 同步接口 POST /api/v1/ocr（直接返回完整 JSON）
- 异步接口 POST /api/v1/ocr/async + GET /api/v1/ocr/jobs/{job_id}（带进度轮询）
- 信号量限流：多用户并发时按序排队执行，内存/CPU 可控，不会被打崩
- 统一响应格式：{"code": int, "message": str, "data": ...}
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import logging
import os
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from ocr_core import (
    OcrBackendMissing,
    OcrConfig,
    OcrEngine,
    OcrError,
    OcrInputError,
    OcrTimeoutError,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("ocr_service")

# ---------------- 静态配置（可用环境变量覆盖） ----------------
ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
MAX_UPLOAD_BYTES = int(float(os.getenv("OCR_UPLOAD_MB", "15")) * 1024 * 1024)
MAX_CONCURRENT = max(1, int(os.getenv("OCR_MAX_CONCURRENCY", "4")))
QUEUE_TIMEOUT = float(os.getenv("OCR_QUEUE_TIMEOUT", "30"))
RUN_TIMEOUT = float(os.getenv("OCR_TIMEOUT", "90"))
JOB_TTL = float(os.getenv("OCR_JOB_TTL", "1800"))
MAX_JOBS = int(os.getenv("OCR_MAX_JOBS", "1000"))

_BASE_CONFIG = OcrConfig.from_env()

# 允许前端覆盖的参数字段（白名单）
_ENUM_PARAMS: Dict[str, set] = {
    "enhance_mode": {"auto", "always", "never"},
    "read_mode": {"auto", "row", "column"},
    "layout_mode": {"auto", "off"},
    "lang": {"ch", "en"},
}


class ServiceBusyError(Exception):
    """并发排队超时（服务繁忙）。"""


def _build_config(raw_params: Optional[str]) -> OcrConfig:
    """把前端传来的 JSON 参数字符串转成 OcrConfig（白名单校验）。"""
    cfg = dataclasses.replace(_BASE_CONFIG)
    if not raw_params or not raw_params.strip():
        return cfg
    try:
        d = json.loads(raw_params)
    except json.JSONDecodeError as e:
        raise ValueError(f"params 不是合法 JSON: {e}") from e
    if not isinstance(d, dict):
        raise ValueError("params 必须是 JSON 对象")
    for key, value in d.items():
        if key in _ENUM_PARAMS:
            if value not in _ENUM_PARAMS[key]:
                raise ValueError(f"参数 {key} 取值非法: {value}")
            setattr(cfg, key, value)
        elif key == "min_confidence":
            value = float(value)
            if not 0.0 <= value <= 1.0:
                raise ValueError("min_confidence 需在 [0,1]")
            cfg.min_confidence = value
        elif key == "max_image_side":
            value = int(value)
            if value <= 0:
                raise ValueError("max_image_side 必须为正整数")
            cfg.max_image_side = value
        elif key == "max_variants":
            value = int(value)
            if value < 0:
                raise ValueError("max_variants 不能为负")
            cfg.max_variants = value
        elif key == "max_megapixels":
            value = float(value)
            if value <= 0:
                raise ValueError("max_megapixels 必须为正数")
            cfg.max_megapixels = value
        # 未知字段忽略，保持向前兼容
    return cfg


# ---------------- OCR 并发控制池 ----------------
class OcrPool:
    """持有共享 OcrEngine，并用信号量限制同时推理的线程数。

    并发用户多时自动排队（acquire(timeout)），超时返回“服务繁忙”，
    避免线程爆炸与内存溢出——这是“同时 5 个用户不崩”的核心。
    """

    def __init__(self, config: OcrConfig):
        self.config = config
        self.max_concurrent = MAX_CONCURRENT
        self.queue_timeout = QUEUE_TIMEOUT
        self.run_timeout = RUN_TIMEOUT
        self._sem = threading.BoundedSemaphore(MAX_CONCURRENT)
        self._engine: Optional[OcrEngine] = None
        self._lock = threading.Lock()
        self._counters: Dict[str, int] = {"running": 0, "queued": 0, "done": 0}
        self._cnt_lock = threading.Lock()

    def engine(self) -> OcrEngine:
        if self._engine is None:
            with self._lock:
                if self._engine is None:
                    self._engine = OcrEngine(self.config)
        return self._engine

    def run(
        self,
        image: Any,
        config: Optional[OcrConfig] = None,
        progress: Optional[Callable[[int, str, str], None]] = None,
    ) -> Dict[str, Any]:
        cfg = config or self.config
        with self._cnt_lock:
            self._counters["queued"] += 1
        got = self._sem.acquire(timeout=self.queue_timeout)
        with self._cnt_lock:
            self._counters["queued"] -= 1
        if not got:
            raise ServiceBusyError(
                f"服务繁忙：当前并发已达上限 {self.max_concurrent}，排队超时，请稍后重试"
            )
        with self._cnt_lock:
            self._counters["running"] += 1
        start = time.time()
        try:
            data = self.engine().run(image, config=config, progress=progress)
        finally:
            with self._cnt_lock:
                self._counters["running"] -= 1
                self._counters["done"] += 1
            self._sem.release()
        elapsed = time.time() - start
        if elapsed > self.run_timeout:
            raise OcrTimeoutError(
                f"单次 OCR 超过 {self.run_timeout:.0f}s，结果已丢弃，请换小图或稍后重试"
            )
        return data

    def try_load(self) -> tuple:
        try:
            eng = self.engine()
            eng.ensure_loaded()
            return True, eng.backend
        except Exception as e:  # noqa: BLE001
            return False, str(e)

    def health(self) -> Dict[str, Any]:
        ok, detail = self.try_load()
        with self._cnt_lock:
            counters = dict(self._counters)
        return {
            "ok": ok,
            "detail": detail,
            "engine_loaded": ok,
            "max_concurrent": self.max_concurrent,
            "running": counters["running"],
            "queued": counters["queued"],
            "done": counters["done"],
        }


POOL = OcrPool(_BASE_CONFIG)

# ---------------- 异步任务存储 ----------------
JOB_LOCK = threading.Lock()
JOBS: Dict[str, Dict[str, Any]] = {}


def create_job(filename: str) -> str:
    job_id = uuid.uuid4().hex
    with JOB_LOCK:
        if len(JOBS) >= MAX_JOBS:
            done_keys = [k for k, v in JOBS.items() if v.get("status") == "done"]
            for k in sorted(done_keys, key=lambda k: JOBS[k]["updated_at"])[:100]:
                JOBS.pop(k, None)
        JOBS[job_id] = {
            "job_id": job_id,
            "file_name": filename,
            "status": "queued",   # queued / running / done / failed
            "progress": 0,
            "stage": "queued",
            "message": "等待执行",
            "created_at": time.time(),
            "updated_at": time.time(),
            "result": None,
            "error": None,
        }
    return job_id


def update_job(job_id: str, **kw: Any) -> None:
    with JOB_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            return
        job.update(kw)
        job["updated_at"] = time.time()


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    with JOB_LOCK:
        job = JOBS.get(job_id)
        return dict(job) if job else None


def _cleanup_jobs_loop() -> None:
    while True:
        time.sleep(60)
        now = time.time()
        with JOB_LOCK:
            for k, v in list(JOBS.items()):
                if v.get("status") in ("done", "failed") and now - v["updated_at"] > JOB_TTL:
                    JOBS.pop(k, None)


def start_cleanup_thread() -> None:
    threading.Thread(target=_cleanup_jobs_loop, daemon=True, name="job-ttl-cleaner").start()


# ---------------- FastAPI 应用 ----------------
app = FastAPI(
    title="广告图 OCR 服务",
    description="中英文广告图片 OCR：版面分析 + 艺术字二值化增强，输出结构化 JSON。",
    version="1.0.0",
)

_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=not ("*" in _cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resp(code: int, message: str, data: Any = None, status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message, "data": data},
    )


def _validate_upload(filename: Optional[str], size: int) -> None:
    if size <= 0:
        raise ValueError("上传文件为空")
    if size > MAX_UPLOAD_BYTES:
        raise ValueError(f"文件超过大小限制（{MAX_UPLOAD_BYTES // (1024 * 1024)}MB）")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext and ext not in ALLOWED_EXT:
        raise ValueError(f"不支持的图片格式: {ext}，支持: {sorted(ALLOWED_EXT)}")


def _execute_job(job_id: str, raw: bytes, filename: str, cfg: OcrConfig) -> None:
    """后台线程执行异步任务，并实时回写进度。"""
    try:
        update_job(job_id, status="running", stage="queue", message="任务开始")
        data = POOL.run(
            raw,
            config=cfg,
            progress=lambda p, s, m: update_job(job_id, progress=p, stage=s, message=m),
        )
        update_job(job_id, status="done", progress=100, stage="done", message="完成", result=data)
    except ServiceBusyError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50300})
    except OcrTimeoutError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50401})
    except OcrInputError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 40001})
    except OcrBackendMissing as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50301})
    except OcrError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50001})
    except Exception as e:  # noqa: BLE001
        logger.exception("job %s 执行异常", job_id)
        update_job(job_id, status="failed", stage="error", message=f"内部错误: {e}", error={"code": 50002})


@app.on_event("startup")
def on_startup() -> None:
    start_cleanup_thread()
    ok, detail = POOL.try_load()
    if ok:
        logger.info("OCR 引擎预热完成: %s", detail)
    else:
        logger.warning("OCR 引擎未就绪（首次请求时再尝试）: %s", detail)


@app.get("/api/v1/health")
def health() -> JSONResponse:
    return _resp(0, "ok", POOL.health())


@app.get("/api/v1/info")
def info() -> JSONResponse:
    versions: Dict[str, str] = {}
    try:
        import importlib.metadata as md

        for name in ("rapidocr", "onnxruntime", "opencv-python", "numpy", "fastapi"):
            try:
                versions[name] = md.version(name)
            except Exception:  # noqa: BLE001
                versions[name] = "?"
        versions["python"] = sys.version.split()[0]
    except Exception:  # noqa: BLE001
        pass
    return _resp(
        0,
        "ok",
        {
            "config": dataclasses.asdict(_BASE_CONFIG),
            "versions": versions,
            "endpoints": ["/api/v1/ocr", "/api/v1/ocr/async", "/api/v1/ocr/jobs/{job_id}"],
        },
    )


@app.post("/api/v1/ocr")
async def ocr_sync(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """同步识别：上传一张图片，返回结构化 JSON（文本 + 版面块 + 耗时）。"""
    try:
        raw = await file.read()
        _validate_upload(file.filename, len(raw))
        cfg = _build_config(params)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    try:
        data = await run_in_threadpool(POOL.run, raw, cfg, None)
    except ServiceBusyError as e:
        return _resp(50300, str(e), status_code=503)
    except OcrTimeoutError as e:
        return _resp(50401, str(e), status_code=504)
    except OcrInputError as e:
        return _resp(40001, str(e), status_code=400)
    except OcrBackendMissing as e:
        return _resp(50301, str(e), status_code=503)
    except OcrError as e:
        logger.exception("OCR 处理失败")
        return _resp(50001, str(e), status_code=500)
    except Exception as e:  # noqa: BLE001
        logger.exception("OCR 处理异常")
        return _resp(50002, f"内部错误: {e}", status_code=500)
    return _resp(0, "ok", data)


@app.post("/api/v1/ocr/async", status_code=200)
async def ocr_async(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """异步接口：先创建任务，再轮询 GET /api/v1/ocr/jobs/{job_id} 获取进度与结果。"""
    try:
        raw = await file.read()
        _validate_upload(file.filename, len(raw))
        cfg = _build_config(params or "")
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    job_id = create_job(file.filename or "")
    try:
        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, _execute_job, job_id, raw, file.filename or "", cfg)
    except Exception as e:  # noqa: BLE001
        return _resp(50002, f"任务创建失败: {e}", status_code=500)
    return _resp(0, "任务已创建", {"job_id": job_id, "poll_url": f"/api/v1/ocr/jobs/{job_id}"})


@app.get("/api/v1/ocr/jobs/{job_id}")
def job_status(job_id: str) -> JSONResponse:
    """轮询任务状态。status: queued / running / done / failed。"""
    job = get_job(job_id)
    if job is None:
        return _resp(40401, "任务不存在或已过期", status_code=404)
    return _resp(0, "ok", job)


# ---- 前端静态页面（test/web，与后端同源提供，公网隧道可直接打开） ----
_WEB_DIR = Path(__file__).resolve().parent / "web"
if _WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_WEB_DIR), html=True), name="web")
    logger.info("前端页面已挂载: %s （访问 / 即可打开识别页面）", _WEB_DIR)
else:
    logger.warning("未找到前端目录 %s，仅提供 API", _WEB_DIR)


def main() -> None:
    parser = argparse.ArgumentParser(description="OCR HTTP 服务")
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    parser.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")))
    parser.add_argument("--preload", action="store_true", help="启动时预热加载模型")
    args = parser.parse_args()
    if args.preload:
        ok, detail = POOL.try_load()
        logger.info("preload: %s — %s", ok, detail)

    import uvicorn

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    uvicorn.run(
        "ocr_service:app",
        host=args.host,
        port=args.port,
        workers=args.workers,
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )


if __name__ == "__main__":
    main()
