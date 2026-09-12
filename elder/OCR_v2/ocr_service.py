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
import mimetypes
import sys as _sys
from pathlib import Path as _PathLib

# 项目内联依赖目录（pip install --target libs 安装的音视频依赖，避免污染系统环境）
_LIBS_DIR = _PathLib(__file__).resolve().parent / "libs"
if _LIBS_DIR.is_dir():
    _sys.path.insert(0, str(_LIBS_DIR))
import json
import logging
import os
import sys
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from fastapi import FastAPI, File, Form, Header, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from asr_core import (
    ASRError,
    ASRBackendMissing,
    ASRLoadError,
    ASRTimeoutError,
    ASRPool,
)
from media_utils import (
    AUDIO_EXTS,
    VIDEO_EXTS,
    MediaDecodeError,
    decode_audio_to_wav,
)
from video_core import recognize_video

from ocr_core import (
    OcrBackendMissing,
    OcrConfig,
    OcrEngine,
    OcrError,
    OcrInputError,
    OcrTimeoutError,
)

from user_store import (
    STORE,
    DetectionRecord,
    FamilyBinding,
    User,
    _LOCK,
    _summarize_title,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("ocr_service")

# ---------------- 静态配置（可用环境变量覆盖） ----------------
ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
MAX_UPLOAD_BYTES = int(float(os.getenv("OCR_UPLOAD_MB", "15")) * 1024 * 1024)
MAX_CONCURRENT = max(1, int(os.getenv("OCR_MAX_CONCURRENCY", "6")))
QUEUE_TIMEOUT = float(os.getenv("OCR_QUEUE_TIMEOUT", "30"))
RUN_TIMEOUT = float(os.getenv("OCR_TIMEOUT", "90"))
JOB_TTL = float(os.getenv("OCR_JOB_TTL", "1800"))
MAX_JOBS = int(os.getenv("OCR_MAX_JOBS", "1000"))

# ---------- 音视频（新功能）配置 ----------
MEDIA_MAX_MB = float(os.getenv("MEDIA_MAX_MB", "60"))
ASR_MAX_CONCURRENCY = max(1, int(os.getenv("ASR_MAX_CONCURRENCY", "3")))
ASR_QUEUE_TIMEOUT = float(os.getenv("ASR_QUEUE_TIMEOUT", "30"))
VIDEO_MAX_CONCURRENT = max(1, int(os.getenv("VIDEO_MAX_CONCURRENT", "3")))
MEDIA_STORE_DIR = Path(os.getenv(
    "MEDIA_STORE_DIR",
    str(Path(__file__).resolve().parent / "media_store"),
))
MEDIA_STORE_DIR.mkdir(parents=True, exist_ok=True)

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

# 视频抽帧 OCR 使用更快的配置（关掉花字增强，避免每帧多遍推理）
_FRAME_CFG = dataclasses.replace(
    _BASE_CONFIG,
    enhance_mode="never",
    max_variants=0,
    min_confidence=0.3,
)

_ASR_POOL: Optional[ASRPool] = None
_ASR_POOL_LOCK = threading.Lock()
_VIDEO_SEM = threading.BoundedSemaphore(VIDEO_MAX_CONCURRENT)


def _asr_pool() -> ASRPool:
    global _ASR_POOL
    if _ASR_POOL is None:
        with _ASR_POOL_LOCK:
            if _ASR_POOL is None:
                _ASR_POOL = ASRPool(max_concurrent=ASR_MAX_CONCURRENCY, queue_timeout=ASR_QUEUE_TIMEOUT)
    return _ASR_POOL


# ============ A1 广告风险检测(可选模块,缺失则端点返回 503) ============
_A1_ROOT = Path(__file__).resolve().parent.parent  # elder/
if str(_A1_ROOT) not in sys.path:
    sys.path.insert(0, str(_A1_ROOT))

_A1_PIPELINE = None
_A1_PIPELINE_LOCK = threading.Lock()


class A1BackendMissing(Exception):
    """A1 模块未就绪:torch/transformers 缺失,或模型目录/文件不存在。"""


class A1DependencyMissing(A1BackendMissing):
    """A1 Python 依赖(torch/transformers)未安装。"""


class A1LoadError(A1BackendMissing):
    """A1 模型加载失败(目录或权重文件不存在)。"""


def _a1_pipeline():
    """懒加载 a1 MacBERT pipeline 单例。失败抛 A1BackendMissing。"""
    global _A1_PIPELINE
    if _A1_PIPELINE is not None:
        return _A1_PIPELINE
    with _A1_PIPELINE_LOCK:
        if _A1_PIPELINE is None:
            try:
                from a1_extension.backend.risk.macbert_classifier import get_default_pipeline
            except ImportError as e:
                raise A1DependencyMissing(
                    f"A1 依赖缺失(torch/transformers): {e}"
                ) from e
            models_dir = os.getenv("A1_MODELS_DIR")
            if not models_dir:
                # 默认从 elder/a1_extension/models 取
                models_dir = str(Path(__file__).resolve().parent.parent / "a1_extension" / "models")
            try:
                _A1_PIPELINE = get_default_pipeline(models_dir)
            except FileNotFoundError as e:
                raise A1LoadError(f"A1 模型加载失败: {e}") from e
            except Exception as e:
                raise A1LoadError(f"A1 模型加载失败: {e}") from e
    return _A1_PIPELINE


def _validate_media(filename: Optional[str], size: int, allowed: set, label: str) -> None:
    if size <= 0:
        raise ValueError("上传文件为空")
    if size > int(MEDIA_MAX_MB * 1024 * 1024):
        raise ValueError(f"文件超过大小限制（{MEDIA_MAX_MB:.0f}MB）")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in allowed:
        raise ValueError(f"不支持的{label}格式: {ext or '?'}，支持: {sorted(allowed)}")


def _parse_media_params(raw: Optional[str]) -> Dict[str, Any]:
    """params JSON → 白名单字段（lang / max_frames / min_text_chars / force_frames）。"""
    out: Dict[str, Any] = {"lang": "auto"}
    if not raw or not raw.strip():
        return out
    try:
        d = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"params 不是合法 JSON: {e}") from e
    if not isinstance(d, dict):
        raise ValueError("params 必须是 JSON 对象")
    lang = str(d.get("lang") or "auto")
    if lang not in ("auto", "zh", "en"):
        raise ValueError(f"参数 lang 取值非法: {lang}（auto/zh/en）")
    out["lang"] = lang
    if "max_frames" in d:
        v = int(d["max_frames"])
        if not 1 <= v <= 8:
            raise ValueError("max_frames 需在 1~8")
        out["max_frames"] = v
    if "min_text_chars" in d:
        v = int(d["min_text_chars"])
        if v < 0:
            raise ValueError("min_text_chars 不能为负")
        out["min_text_chars"] = v
    if "force_frames" in d:
        out["force_frames"] = bool(d["force_frames"])
    return out


def _run_video(raw: bytes, filename: str, params: Dict[str, Any], progress: Optional[Callable] = None) -> Dict[str, Any]:
    """视频识别（抽音频 ASR → 不够则抽帧 OCR），受独立并发池限制。"""
    if not _VIDEO_SEM.acquire(timeout=ASR_QUEUE_TIMEOUT):
        raise ServiceBusyError("视频任务繁忙：排队超时，请稍后重试")
    try:
        return recognize_video(
            raw, filename, params,
            asr_run=lambda w, l: _asr_pool().run(w, l),
            ocr_run=lambda img: POOL.run(img, _FRAME_CFG, None),
            progress=progress,
        )
    finally:
        _VIDEO_SEM.release()


def _run_text_only(raw: bytes, filename: str) -> Dict[str, Any]:
    """只跑文字识别(OCR/ASR/Video),不调 A1。用于 A1 不可用时的降级路径。"""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in AUDIO_EXTS:
        wav_bytes, dur = decode_audio_to_wav(raw, filename)
        recog = _asr_pool().run(wav_bytes, "auto")
        recog["dur_audio"] = round(dur, 2)
        return {"type": "audio", "text": recog.get("text", "")}
    if ext in VIDEO_EXTS:
        return _run_video(raw, filename, {"lang": "auto"}, progress=None)
    if ext in ALLOWED_EXT:
        recog = POOL.run(raw, config=_BASE_CONFIG, progress=None)
        return {"type": "image", "text": recog.get("text", "")}
    raise ValueError(f"不支持的文件类型: {ext or chr(63)}")


def _run_a1(raw: bytes, filename: str, params: Dict[str, Any], progress: Optional[Callable] = None) -> Dict[str, Any]:
    """OCR/ASR/Video -> 取文字 -> A1 风险分类。

    输入按后缀自动分发: 图片走 POOL(_BASE_CONFIG,带艺术字增强), 音频走 _asr_pool,
    视频走 _run_video(音频优先 + 抽帧降级)。最后把识别出的 text 喂给 A1 pipeline。
    """
    def rep(p: int, s: str, m: str = "") -> None:
        if progress is not None:
            try:
                progress(int(p), s, m)
            except Exception:  # noqa: BLE001
                pass

    rep(2, "decode", "解析文件类型")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in AUDIO_EXTS:
        rep(10, "asr", "语音转写中")
        wav_bytes, dur = decode_audio_to_wav(raw, filename)
        recog = _asr_pool().run(wav_bytes, params.get("lang", "auto"))
        recog["dur_audio"] = round(dur, 2)
        type_ = "audio"
    elif ext in VIDEO_EXTS:
        rep(10, "video", "视频识别(音频优先)")
        recog = _run_video(raw, filename, params, progress=progress)
        type_ = "video"
    elif ext in ALLOWED_EXT:
        rep(10, "ocr", "图片识别中")
        recog = POOL.run(raw, config=_BASE_CONFIG, progress=progress)
        type_ = "image"
    else:
        raise ValueError(f"不支持的文件类型: {ext or chr(63)}(支持图片/音频/视频)")

    text = (recog.get("text") or "").strip() if isinstance(recog, dict) else ""
    rep(80, "a1", f"识别出 {len(text)} 字,送入 A1 风险判定")
    pipeline = _a1_pipeline()
    a1 = pipeline.classify(text)
    rep(100, "done", "完成")
    return {
        "type": type_,
        "text": text,
        "recognition": recog,
        "a1": a1,
    }


# ---------------- 异步任务存储 ----------------
JOB_LOCK = threading.Lock()
JOBS: Dict[str, Dict[str, Any]] = {}


def create_job(filename: str, kind: str = "ocr") -> str:
    job_id = uuid.uuid4().hex
    with JOB_LOCK:
        if len(JOBS) >= MAX_JOBS:
            done_keys = [k for k, v in JOBS.items() if v.get("status") == "done"]
            for k in sorted(done_keys, key=lambda k: JOBS[k]["updated_at"])[:100]:
                JOBS.pop(k, None)
        JOBS[job_id] = {
            "job_id": job_id,
            "kind": kind,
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
@asynccontextmanager
async def _lifespan(app):
    """启动:开清理线程 + 预热 OCR 引擎 + 软检查模型目录;关闭:不需清理(daemon 线程随进程退出)。"""
    start_cleanup_thread()
    ok, detail = POOL.try_load()
    if ok:
        logger.info("OCR 引擎预热完成: %s", detail)
    else:
        logger.warning("OCR 引擎未就绪(首次请求时再尝试): %s", detail)
    # 软检查模型目录(缺失仅警告,服务仍可运行,首次请求时会联网下载)
    _models_root = Path(__file__).resolve().parent / "models"
    _ocr_dir = _models_root / "ocr"
    _asr_dir = _models_root / "asr" / "faster-whisper-base"
    if not _ocr_dir.is_dir():
        logger.warning("OCR 模型目录不存在: %s(首次请求将联网下载)", _ocr_dir)
    if not _asr_dir.is_dir():
        logger.warning("ASR 模型目录不存在: %s(首次请求将联网下载,建议把本地模型一并打包)", _asr_dir)
    yield


app = FastAPI(
    title="广告图 OCR 服务",
    description="中英文广告图片 OCR：版面分析 + 艺术字二值化增强，输出结构化 JSON。",
    version="1.0.0",
    lifespan=_lifespan,
)

_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
if _cors_origins == ["*"]:
    logger.warning("CORS_ORIGINS=* 允许任意来源访问(且 credentials 已禁用);若需要 cookie 鉴权请显式配置白名单")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=not ("*" in _cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_ui_cache(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/web-app", "/family-web", "/server-admin", "/web-common")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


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


def _media_suffix(filename: str, media_kind: str, fallback: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    allowed = ALLOWED_EXT if media_kind == "image" else AUDIO_EXTS if media_kind == "audio" else VIDEO_EXTS
    if ext in allowed:
        return ext
    return fallback


def _persist_record_media(
    rec: DetectionRecord,
    raw: bytes,
    filename: str,
    media_hint: Optional[str],
    thumbnail_raw: Optional[bytes] = None,
    thumbnail_name: str = "",
) -> None:
    """Persist the original upload and optional video poster on the server."""
    if rec.media_kind == "text":
        return
    ext = _media_suffix(filename, rec.media_kind, ".bin")
    original = MEDIA_STORE_DIR / f"{rec.record_id}{ext}"
    original.write_bytes(raw)
    rec.media_url = f"/api/v1/media/{rec.record_id}/original"
    rec.media_mime = mimetypes.guess_type(filename or original.name)[0] or "application/octet-stream"
    rec.source_media_name = filename or rec.media_name

    if rec.media_kind == "image":
        rec.thumbnail_url = rec.media_url
    elif thumbnail_raw:
        thumb_ext = _media_suffix(thumbnail_name, "image", ".jpg")
        thumb = MEDIA_STORE_DIR / f"{rec.record_id}_thumb{thumb_ext}"
        thumb.write_bytes(thumbnail_raw)
        rec.thumbnail_url = f"/api/v1/media/{rec.record_id}/thumbnail"


def _record_payload(rec: DetectionRecord, *, include_text: bool = True) -> Dict[str, Any]:
    return {
        "record_id": rec.record_id,
        "media_kind": rec.media_kind,
        "media_name": rec.media_name,
        "media_url": rec.media_url,
        "thumbnail_url": rec.thumbnail_url,
        "title": _summarize_title(rec.text),
        "text": rec.text if include_text else (rec.text or "")[:200],
        "is_ad": rec.is_ad,
        "risk_level": rec.risk_level,
        "risk_tags": rec.risk_tags,
        "evidence_spans": rec.evidence_spans,
        "family_feedback": rec.family_feedback,
        "family_comment": rec.family_comment,
        "family_feedback_by": rec.family_feedback_by,
        "family_feedback_at": rec.family_feedback_at,
        "created_at": rec.created_at,
    }


def _binding_payload(binding: FamilyBinding, viewer_user_id: str) -> Dict[str, Any]:
    """Return names and notes from the viewer's perspective.

    A binding nickname belongs to the person who created the request. It must
    never be mistaken for the counterpart's actual account nickname.
    """
    counterpart_id = (
        binding.counterpart_user_id
        if binding.owner_user_id == viewer_user_id
        else binding.owner_user_id
    )
    counterpart = STORE.users.get(counterpart_id)
    owner = STORE.users.get(binding.owner_user_id)
    is_owner = binding.owner_user_id == viewer_user_id
    return {
        "binding_id": binding.binding_id,
        "owner_user_id": binding.owner_user_id,
        "owner_kind": binding.owner_kind,
        "counterpart_user_id": binding.counterpart_user_id,
        "counterpart_kind": binding.counterpart_kind,
        "counterpart_user": {
            "user_id": counterpart_id,
            "kind": counterpart.kind if counterpart else "",
            "nickname": counterpart.nickname if counterpart else counterpart_id,
            "avatar_url": counterpart.avatar_url if counterpart else None,
        },
        "initiator_nickname": owner.nickname if owner else binding.owner_user_id,
        "my_note": binding.nickname if is_owner else "",
        "counterpart_note_for_me": "" if is_owner else binding.nickname,
        "nickname": counterpart.nickname if counterpart else counterpart_id,
        "note": binding.note,
        "status": binding.status,
        "is_owner": is_owner,
        "created_at": binding.created_at,
        "resolved_at": binding.resolved_at,
    }


def _can_access_record(record: DetectionRecord, user: User) -> bool:
    if record.user_id == user.user_id:
        return True
    if user.kind != "family":
        return False
    return any(
        b.status == "accepted" and b.elder_user_id == record.user_id
        for b in STORE.list_bindings(user.user_id)
    )


def _execute_job(
    job_id: str,
    raw: bytes,
    filename: str,
    cfg: Optional[OcrConfig],
    kind: str = "ocr",
    params: Optional[Dict[str, Any]] = None,
) -> None:
    """后台线程执行异步任务（ocr / asr / video），并实时回写进度。"""

    def prog(p: int, s: str, m: str) -> None:
        update_job(job_id, progress=p, stage=s, message=m)

    try:
        update_job(job_id, status="running", stage="queue", message="任务开始")
        if kind == "asr":
            wav_bytes, dur = decode_audio_to_wav(raw, filename)
            prog(2, "asr", "模型转写中…")
            data = _asr_pool().run(wav_bytes, (params or {}).get("lang", "auto"))
            data["dur_audio"] = round(dur, 2)
        elif kind == "video":
            data = _run_video(raw, filename, params or {}, progress=prog)
        elif kind == "a1":
            data = _run_a1(raw, filename, params or {}, progress=prog)
        else:
            data = POOL.run(raw, config=cfg or _BASE_CONFIG, progress=prog)
        update_job(job_id, status="done", progress=100, stage="done", message="完成", result=data)
    except MediaDecodeError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 40002})
    except ASRBackendMissing as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50302})
    except ASRLoadError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50303})
    except ASRTimeoutError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50304})
    except ASRError as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50003})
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
    except A1BackendMissing as e:
        update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50310})
    except Exception as e:  # noqa: BLE001
        logger.exception("job %s 执行异常", job_id)
        update_job(job_id, status="failed", stage="error", message=f"内部错误: {e}", error={"code": 50002})


@app.get("/api/v1/health")
def health() -> JSONResponse:
    return _resp(0, "ok", POOL.health())


@app.get("/api/v1/info")
def info() -> JSONResponse:
    def _model_dirs() -> Dict[str, Any]:
        root = Path(__file__).resolve().parent / "models"
        ocr_dir = root / "ocr"
        asr_dir = root / "asr"
        return {
            "root": str(root),
            "ocr": str(ocr_dir),
            "asr": str(asr_dir),
            "root_exists": root.is_dir(),
            "ocr_exists": ocr_dir.is_dir(),
            "asr_exists": asr_dir.is_dir(),
        }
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
            "endpoints": [
                "/api/v1/health",
                "/api/v1/info",
                "/api/v1/ocr",
                "/api/v1/ocr/async",
                "/api/v1/asr",
                "/api/v1/asr/async",
                "/api/v1/video",
                "/api/v1/video/async",
                "/api/v1/a1/classify",
                "/api/v1/a1/classify/async",
                "/api/v1/detect",
                "/api/v1/detect/async",
                "/api/v1/detect/text",
                "/api/v1/users/register",
                "/api/v1/users/login",
                "/api/v1/password-reset/request",
                "/api/v1/password-reset/status/{request_id}",
                "/api/v1/users/me",
                "/api/v1/users/me/password",
                "/api/v1/users/me/family",
                "/api/v1/users/me/family/{binding_id}",
                "/api/v1/users/me/elder",
                "/api/v1/users/me/elder/{binding_id}",
                "/api/v1/history",
                "/api/v1/history/{record_id}",
                "/api/v1/media/{record_id}/{variant}",
                "/api/v1/messages",
                "/api/v1/messages/pop",
                "/api/v1/notifications",
                "/api/v1/notifications/{notification_id}/resolve",
                "/api/v1/feedback",
                "/api/v1/family/pending",
                "/api/v1/family/history",
                "/api/v1/admin/stats",
                "/api/v1/admin/users",
                "/api/v1/admin/password-resets",
                "/api/v1/admin/password-resets/{request_id}/reset",
                "/api/v1/admin/bindings",
                "/api/v1/admin/records",
                "/api/v1/jobs/{job_id}",
                "/api/v1/ocr/jobs/{job_id}",
            ],
            "model_dirs": _model_dirs(),
            "concurrency": {
                "ocr_max_concurrency": MAX_CONCURRENT,
                "asr_max_concurrency": ASR_MAX_CONCURRENCY,
                "video_max_concurrency": VIDEO_MAX_CONCURRENT,
                "uvicorn_workers": int(os.getenv("WORKERS", "1")),
            }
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
        loop.run_in_executor(None, _execute_job, job_id, raw, file.filename or "", cfg, "ocr")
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


@app.get("/api/v1/jobs/{job_id}")
def job_status_alias(job_id: str) -> JSONResponse:
    """任务轮询别名（音视频任务与 OCR 共用）。"""
    return job_status(job_id)


# ---------------- 音频识别端 ----------------


@app.post("/api/v1/asr")
async def asr_sync(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """同步语音转写：上传音频 → 返回文字 + 分段 + 置信度。"""
    try:
        raw = await file.read()
        _validate_media(file.filename or "", len(raw), AUDIO_EXTS, "音频")
        p = _parse_media_params(params)

        def task() -> Dict[str, Any]:
            wav_bytes, dur = decode_audio_to_wav(raw, file.filename or "")
            data = _asr_pool().run(wav_bytes, p["lang"])
            data["dur_audio"] = round(dur, 2)
            return data

        data = await run_in_threadpool(task)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    except MediaDecodeError as e:
        return _resp(40002, str(e), status_code=400)
    except ASRBackendMissing as e:
        return _resp(50302, str(e), status_code=503)
    except ASRLoadError as e:
        return _resp(50303, str(e), status_code=503)
    except ASRTimeoutError as e:
        return _resp(50304, str(e), status_code=503)
    except ASRError as e:
        return _resp(50003, str(e), status_code=500)
    except Exception as e:  # noqa: BLE001
        logger.exception("asr 处理异常")
        return _resp(50002, f"内部错误: {e}", status_code=500)
    return _resp(0, "ok", data)


@app.post("/api/v1/asr/async", status_code=200)
async def asr_async(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """异步转写：先创建任务，再轮询 /api/v1/ocr/jobs/{job_id}。"""
    try:
        raw = await file.read()
        _validate_media(file.filename or "", len(raw), AUDIO_EXTS, "音频")
        p = _parse_media_params(params)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    job_id = create_job(file.filename or "", kind="asr")
    try:
        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, _execute_job, job_id, raw, file.filename or "", None, "asr", p)
    except Exception as e:  # noqa: BLE001
        return _resp(50002, f"任务创建失败: {e}", status_code=500)
    return _resp(0, "任务已创建", {"job_id": job_id, "poll_url": f"/api/v1/ocr/jobs/{job_id}"})


# ============ 视频相关（音频优先 + 抽帧降级） ============


@app.post("/api/v1/video")
async def video_sync(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """同步视频识别：优先抽音频转写；文字过少/置信度低时抽帧 OCR 降级。"""
    try:
        raw = await file.read()
        _validate_media(file.filename or "", len(raw), VIDEO_EXTS, "视频")
        p = _parse_media_params(params)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    try:
        data = await run_in_threadpool(_run_video, raw, file.filename or "", p, None)
    except ServiceBusyError as e:
        return _resp(50300, str(e), status_code=503)
    except MediaDecodeError as e:
        return _resp(40002, str(e), status_code=400)
    except ASRBackendMissing as e:
        return _resp(50302, str(e), status_code=503)
    except ASRLoadError as e:
        return _resp(50303, str(e), status_code=503)
    except ASRTimeoutError as e:
        return _resp(50304, str(e), status_code=503)
    except ASRError as e:
        return _resp(50003, str(e), status_code=500)
    except OcrTimeoutError as e:
        return _resp(50401, str(e), status_code=504)
    except OcrInputError as e:
        return _resp(40001, str(e), status_code=400)
    except OcrBackendMissing as e:
        return _resp(50301, str(e), status_code=503)
    except OcrError as e:
        return _resp(50001, str(e), status_code=500)
    except Exception as e:  # noqa: BLE001
        logger.exception("video 处理异常")
        return _resp(50002, f"内部错误: {e}", status_code=500)
    return _resp(0, "ok", data)


@app.post("/api/v1/video/async", status_code=200)
async def video_async(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    try:
        raw = await file.read()
        _validate_media(file.filename or "", len(raw), VIDEO_EXTS, "视频")
        p = _parse_media_params(params)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    job_id = create_job(file.filename or "", kind="video")
    try:
        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, _execute_job, job_id, raw, file.filename or "", None, "video", p)
    except Exception as e:  # noqa: BLE001
        return _resp(50002, f"任务创建失败: {e}", status_code=500)
    return _resp(0, "任务已创建", {"job_id": job_id, "poll_url": f"/api/v1/ocr/jobs/{job_id}"})

# ============ 一站式 OCR/ASR/Video + A1 广告风险检测 ============


@app.post("/api/v1/a1/classify")
async def a1_classify(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """同步端点:上传图片/音频/视频,内部先 OCR/ASR/Video,再 A1 风险分类。

    返回 data 形如:
        {"type": "image|audio|video", "text": "...", "recognition": {...},
         "a1": {is_ad, ad_score, risk_level, risk_tags, evidence_spans, ...}}
    """
    try:
        raw = await file.read()
        ext = os.path.splitext(file.filename or "")[1].lower()
        if ext in AUDIO_EXTS:
            _validate_media(file.filename or "", len(raw), AUDIO_EXTS, "音频")
        elif ext in VIDEO_EXTS:
            _validate_media(file.filename or "", len(raw), VIDEO_EXTS, "视频")
        else:
            _validate_upload(file.filename or "", len(raw))
        p = _parse_media_params(params)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    try:
        data = await run_in_threadpool(_run_a1, raw, file.filename or "", p, None)
    except ServiceBusyError as e:
        return _resp(50300, str(e), status_code=503)
    except MediaDecodeError as e:
        return _resp(40002, str(e), status_code=400)
    except A1DependencyMissing as e:
        return _resp(50310, str(e), status_code=503)
    except A1LoadError as e:
        return _resp(50311, str(e), status_code=503)
    except A1BackendMissing as e:
        return _resp(50312, str(e), status_code=503)
    except ASRBackendMissing as e:
        return _resp(50302, str(e), status_code=503)
    except ASRLoadError as e:
        return _resp(50303, str(e), status_code=503)
    except ASRTimeoutError as e:
        return _resp(50304, str(e), status_code=503)
    except ASRError as e:
        return _resp(50003, str(e), status_code=500)
    except OcrTimeoutError as e:
        return _resp(50401, str(e), status_code=504)
    except OcrInputError as e:
        return _resp(40001, str(e), status_code=400)
    except OcrBackendMissing as e:
        return _resp(50301, str(e), status_code=503)
    except OcrError as e:
        return _resp(50001, str(e), status_code=500)
    except Exception as e:  # noqa: BLE001
        logger.exception("a1 classify 处理异常")
        return _resp(50002, f"内部错误: {e}", status_code=500)
    return _resp(0, "ok", data)


@app.post("/api/v1/a1/classify/async", status_code=200)
async def a1_classify_async(
    file: UploadFile = File(...),
    params: Optional[str] = Form(None),
) -> JSONResponse:
    """异步端点:同上,走任务队列,大文件不阻塞。轮询 /api/v1/jobs/{job_id}。"""
    try:
        raw = await file.read()
        ext = os.path.splitext(file.filename or "")[1].lower()
        if ext in AUDIO_EXTS:
            _validate_media(file.filename or "", len(raw), AUDIO_EXTS, "音频")
        elif ext in VIDEO_EXTS:
            _validate_media(file.filename or "", len(raw), VIDEO_EXTS, "视频")
        else:
            _validate_upload(file.filename or "", len(raw))
        p = _parse_media_params(params)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    job_id = create_job(file.filename or "", kind="a1")
    try:
        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, _execute_job, job_id, raw, file.filename or "", None, "a1", p)
    except Exception as e:  # noqa: BLE001
        return _resp(50002, f"任务创建失败: {e}", status_code=500)
    return _resp(0, "任务已创建", {"job_id": job_id, "poll_url": f"/api/v1/jobs/{job_id}"})


# ---- 前端静态页面（test/web，与后端同源提供，公网隧道可直接打开） ----
# ============ 老人端:用户 / 家人绑定 / 历史记录 / 消息 ============


def _auth_user(token):
    if not token:
        return None
    return STORE.auth(token)


def _extract_token(authorization):
    if not authorization:
        return None
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return authorization.strip()


@app.post("/api/v1/users/register")
async def users_register(payload: dict) -> JSONResponse:
    uid = (payload.get("user_id") or "").strip()
    pwd = payload.get("password") or ""
    kind = (payload.get("kind") or "elder").strip()
    nickname = (payload.get("nickname") or "").strip()
    if not uid or not pwd:
        return _resp(40001, "user_id 和 password 必填", status_code=400)
    if len(pwd) < 4:
        return _resp(40001, "密码至少 4 位", status_code=400)
    if kind not in ("elder", "family"):
        return _resp(40001, "kind 必须是 elder 或 family", status_code=400)
    r = STORE.register(uid, pwd, kind=kind, nickname=nickname)
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "注册成功,请登录", {"user_id": r["user_id"], "kind": kind})


@app.post("/api/v1/users/login")
async def users_login(payload: dict) -> JSONResponse:
    uid = (payload.get("user_id") or "").strip()
    pwd = payload.get("password") or ""
    expected_kind = (payload.get("kind") or "").strip() or None
    if expected_kind and expected_kind not in ("elder", "family"):
        return _resp(40001, "kind 必须是 elder 或 family", status_code=400)
    r = STORE.login(uid, pwd, expected_kind=expected_kind)
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    user = r["user"]
    user.pop("password_hash", None)
    return _resp(0, "ok", {"token": r["token"], "user": user, "kind": user.get("kind")})


@app.post("/api/v1/password-reset/request")
async def password_reset_request(payload: dict) -> JSONResponse:
    """Submit a forgot-password request. Account ID and nickname must match."""
    user_id = (payload.get("user_id") or "").strip()
    nickname = (payload.get("nickname") or "").strip()
    kind = (payload.get("kind") or "").strip() or None
    if not user_id or not nickname:
        return _resp(40001, "请填写用户ID和用户名", status_code=400)
    if kind and kind not in ("elder", "family"):
        return _resp(40001, "kind 必须是 elder 或 family", status_code=400)
    result = STORE.request_password_reset(user_id, nickname, expected_kind=kind)
    if not result["ok"]:
        return _resp(40001, result["error"], status_code=400)
    request = result["request"]
    return _resp(0, "申请已提交，请等待服务器管理员核实", {
        "request_id": request["request_id"],
        "status": request["status"],
        "user_id": request["user_id"],
        "reused": result.get("reused", False),
    })


@app.get("/api/v1/password-reset/status/{request_id}")
async def password_reset_status(request_id: str) -> JSONResponse:
    request = STORE.get_password_reset(request_id)
    if not request:
        return _resp(40401, "密码重置申请不存在", status_code=404)
    user = STORE.users.get(request.user_id)
    return _resp(0, "ok", {
        "request_id": request.request_id,
        "user_id": request.user_id,
        "nickname": user.nickname if user else request.submitted_nickname,
        "status": request.status,
        "message": "密码已重置为0000" if request.status == "completed" else "等待服务器管理员处理",
        "created_at": request.created_at,
        "resolved_at": request.resolved_at,
    })


@app.get("/api/v1/users/me")
async def users_me(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    return _resp(0, "ok", {
        "user_id": u.user_id, "kind": u.kind, "nickname": u.nickname,
        "avatar_url": u.avatar_url, "created_at": u.created_at,
    })


@app.patch("/api/v1/users/me")
async def users_me_update(payload: dict, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    fields: Dict[str, Any] = {}
    if "nickname" in payload:
        nickname = (payload.get("nickname") or "").strip()
        if not nickname:
            return _resp(40001, "nickname 不能为空", status_code=400)
        fields["nickname"] = nickname
    if "avatar_url" in payload:
        avatar_url = payload.get("avatar_url")
        if avatar_url is not None:
            if not isinstance(avatar_url, str) or not avatar_url.startswith("data:image/"):
                return _resp(40001, "头像必须是图片", status_code=400)
            if len(avatar_url) > 3 * 1024 * 1024:
                return _resp(40001, "头像文件不能超过 2MB", status_code=400)
        fields["avatar_url"] = avatar_url
    if not fields:
        return _resp(40001, "没有可更新的字段", status_code=400)
    u = STORE.update_user(u.user_id, **fields)
    return _resp(0, "ok", {
        "nickname": u.nickname if u else "",
        "avatar_url": u.avatar_url if u else None,
    })


@app.post("/api/v1/users/me/password")
async def users_me_password(payload: dict, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.change_password(u.user_id, payload.get("old_password") or "", payload.get("new_password") or "")
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", {"message": "密码修改成功"})


@app.get("/api/v1/users/me/family")
async def family_list(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    out = [_binding_payload(b, u.user_id) for b in STORE.list_bindings(u.user_id)]
    return _resp(0, "ok", {"bindings": out})


@app.post("/api/v1/users/me/family")
async def family_add(payload: dict, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """老人端发起绑定申请，目标是家人账户。"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    if u.kind != "elder":
        return _resp(40001, "只有老人端可以发起绑定(当前 kind=" + u.kind + ")", status_code=400)
    family_uid = (payload.get("family_user_id") or "").strip()
    nickname = (payload.get("nickname") or "").strip()
    note = (payload.get("note") or "").strip()
    if not family_uid:
        return _resp(40001, "family_user_id 必填", status_code=400)
    r = STORE.add_binding_request(
        owner_user_id=u.user_id,
        counterpart_user_id=family_uid,
        nickname=nickname,
        note=note,
    )
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", r["binding"])


@app.delete("/api/v1/users/me/family/{binding_id}")
async def family_remove(binding_id: str, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.cancel_binding(binding_id, by_user_id=u.user_id)
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", {"message": "已解除绑定", "status": r.get("status")})


# 家人端:绑定老人用户(从另一方向绑定,跟 /family 互为镜像)
@app.post("/api/v1/users/me/elder")
async def elder_bind(payload: dict, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """家人端发起绑定申请(目标是某个老人账户)。Body: {elder_user_id, nickname, note}"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    if u.kind != "family":
        return _resp(40001, "只有家人端可以发起绑定(当前 kind=" + u.kind + ")", status_code=400)
    elder_uid = (payload.get("elder_user_id") or "").strip()
    nickname = (payload.get("nickname") or "").strip()
    note = (payload.get("note") or "").strip()
    if not elder_uid:
        return _resp(40001, "elder_user_id 必填", status_code=400)
    r = STORE.add_binding_request(
        owner_user_id=u.user_id,
        counterpart_user_id=elder_uid,
        nickname=nickname,
        note=note,
    )
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", r["binding"])


@app.get("/api/v1/users/me/elder")
async def elder_list(authorization: Optional[str] = Header(None)) -> JSONResponse:
    """家人端:列出我参与的所有绑定(无论我是 owner 还是 counterpart)。"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    out = [_binding_payload(b, u.user_id) for b in STORE.list_bindings(u.user_id)]
    return _resp(0, "ok", {"bindings": out})


@app.delete("/api/v1/users/me/elder/{binding_id}")
async def elder_unbind(binding_id: str, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.cancel_binding(binding_id, by_user_id=u.user_id)
    if not r["ok"]:
        if "无权" in r["error"]:
            return _resp(40301, r["error"], status_code=403)
        if "不存在" in r["error"]:
            return _resp(40401, r["error"], status_code=404)
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", {"message": "已解除绑定", "status": r.get("status")})


@app.get("/api/v1/family/history")
async def family_history(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    if u.kind != "family":
        return _resp(40001, "只有家人端可以查看此列表", status_code=400)
    return _resp(0, "ok", {"records": STORE.history_for_family(u.user_id)})




# 接收方处理绑定申请:接受或拒绝(适用于老人和家人)
@app.post("/api/v1/users/me/family/{binding_id}/accept")
async def family_accept(binding_id: str, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.resolve_binding(binding_id, accepted=True, by_user_id=u.user_id)
    if not r["ok"]:
        code = 40301 if "只有申请接收方" in r["error"] else 40001
        return _resp(code, r["error"], status_code=403 if code == 40301 else 400)
    return _resp(0, "ok", {"status": r["status"]})


@app.post("/api/v1/users/me/family/{binding_id}/reject")
async def family_reject(binding_id: str, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.resolve_binding(binding_id, accepted=False, by_user_id=u.user_id)
    if not r["ok"]:
        code = 40301 if "只有申请接收方" in r["error"] else 40001
        return _resp(code, r["error"], status_code=403 if code == 40301 else 400)
    return _resp(0, "ok", {"status": r["status"]})


@app.post("/api/v1/notifications/{notification_id}/resolve")
async def notification_resolve(
    notification_id: str,
    payload: dict,
    authorization: Optional[str] = Header(None),
) -> JSONResponse:
    """Resolve a binding request directly from the home/list notification."""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    n = STORE._notifications.get(notification_id)
    if not n or n.recipient_user_id != u.user_id or n.kind != "bind_request":
        return _resp(40401, "绑定申请不存在或无权处理", status_code=404)
    binding_id = n.payload.get("binding_id")
    accepted = bool(payload.get("accepted"))
    r = STORE.resolve_binding(
        binding_id,
        accepted=accepted,
        by_user_id=u.user_id,
        notification_id=notification_id,
    )
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", {"status": r["status"]})


# 通知队列
@app.get("/api/v1/notifications")
async def notifications_list(unread_only: bool = False, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    nlist = STORE.list_notifications(u.user_id, unread_only=unread_only)
    return _resp(0, "ok", {"notifications": [
        {"notification_id": n.notification_id, "kind": n.kind, "payload": n.payload,
         "created_at": n.created_at, "read": n.read}
        for n in nlist
    ]})


@app.get("/api/v1/notifications/unread-count")
async def notifications_unread_count(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    return _resp(0, "ok", {"count": STORE.unread_count(u.user_id)})


@app.post("/api/v1/notifications/{notification_id}/read")
async def notifications_read(notification_id: str, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    ok = STORE.mark_notification_read(u.user_id, notification_id)
    return _resp(0 if ok else 40001, "ok" if ok else "通知不存在或无权", {})


@app.post("/api/v1/notifications/read-all")
async def notifications_read_all(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    count = STORE.mark_all_notifications_read(u.user_id)
    return _resp(0, "ok", {"count": count})


# 管理员(开发 / 部署用)端点
@app.get("/api/v1/admin/stats")
async def admin_stats() -> JSONResponse:
    return _resp(0, "ok", STORE.admin_stats())


@app.get("/api/v1/admin/users")
async def admin_users() -> JSONResponse:
    return _resp(0, "ok", {"users": [
        {"user_id": u.user_id, "kind": u.kind, "nickname": u.nickname,
         "avatar_url": u.avatar_url, "created_at": u.created_at}
        for u in STORE.users.values()
    ]})


@app.patch("/api/v1/admin/users/{user_id}")
async def admin_update_user(user_id: str, payload: dict) -> JSONResponse:
    """Development-only account repair endpoint for legacy mixed accounts."""
    user = STORE.users.get(user_id)
    if not user:
        return _resp(40401, "用户不存在", status_code=404)
    fields: Dict[str, Any] = {}
    if "nickname" in payload:
        nickname = (payload.get("nickname") or "").strip()
        if not nickname:
            return _resp(40001, "昵称不能为空", status_code=400)
        fields["nickname"] = nickname
    if "kind" in payload:
        kind = (payload.get("kind") or "").strip()
        if kind not in ("elder", "family"):
            return _resp(40001, "kind 必须是 elder 或 family", status_code=400)
        if kind == user.kind:
            result = {"ok": True, "cancelled_bindings": []}
        else:
            result = STORE.change_user_kind(user_id, kind)
            if not result["ok"]:
                return _resp(40001, result["error"], status_code=400)
        if "nickname" in fields:
            STORE.update_user(user_id, nickname=fields["nickname"])
        updated = STORE.users.get(user_id)
        return _resp(0, "ok", {
            "user_id": updated.user_id,
            "kind": updated.kind,
            "nickname": updated.nickname,
            "cancelled_bindings": result.get("cancelled_bindings", []),
        })
    if not fields:
        return _resp(40001, "没有可更新的字段", status_code=400)
    updated = STORE.update_user(user_id, **fields)
    return _resp(0, "ok", {
        "user_id": updated.user_id,
        "kind": updated.kind,
        "nickname": updated.nickname,
    })


@app.get("/api/v1/admin/password-resets")
async def admin_password_resets() -> JSONResponse:
    requests = []
    for request in STORE.list_password_resets():
        user = STORE.users.get(request.user_id)
        requests.append({
            "request_id": request.request_id,
            "user_id": request.user_id,
            "submitted_nickname": request.submitted_nickname,
            "actual_nickname": user.nickname if user else "",
            "kind": user.kind if user else "",
            "verified": request.verified,
            "status": request.status,
            "created_at": request.created_at,
            "resolved_at": request.resolved_at,
        })
    return _resp(0, "ok", {"requests": requests})


@app.post("/api/v1/admin/password-resets/{request_id}/reset")
async def admin_password_reset(request_id: str) -> JSONResponse:
    result = STORE.reset_password_from_request(request_id)
    if not result["ok"]:
        return _resp(40001, result["error"], status_code=400)
    return _resp(0, "密码已重置为0000", result)


@app.get("/api/v1/admin/bindings")
async def admin_bindings() -> JSONResponse:
    return _resp(0, "ok", {"bindings": [
        {"binding_id": b.binding_id, "owner_user_id": b.owner_user_id,
         "owner_kind": b.owner_kind, "counterpart_user_id": b.counterpart_user_id,
         "counterpart_kind": b.counterpart_kind, "nickname": b.nickname,
         "note": b.note, "status": b.status,
         "created_at": b.created_at, "resolved_at": b.resolved_at}
        for b in STORE.bindings_by_id.values()
    ]})


@app.get("/api/v1/admin/records")
async def admin_records() -> JSONResponse:
    return _resp(0, "ok", {"records": [
        {
            **_record_payload(r, include_text=False),
            "user_id": r.user_id,
            "user_nickname": STORE.users.get(r.user_id).nickname if STORE.users.get(r.user_id) else r.user_id,
            "media_name": r.media_name,
        }
        for r in STORE.records.values()
    ]})

@app.post("/api/v1/feedback")
async def feedback_submit(payload: dict, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """家人端调用:对某条 record 推一条反馈(支持每个家人单独反馈)。"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    if u.kind != "family":
        return _resp(40001, "只有家人端可以反馈", status_code=400)
    record_id = payload.get("record_id")
    decision = payload.get("decision")
    comment = payload.get("comment") or ""
    if record_id is None or decision not in ("approve", "reject"):
        return _resp(40001, "record_id / decision(approve|reject) 必填", status_code=400)
    r = STORE.set_feedback(record_id, decision, comment, u.user_id)
    if not r["ok"]:
        return _resp(40001, r["error"], status_code=400)
    return _resp(0, "ok", {
        "message": "反馈已更新" if r.get("updated") else "反馈已送达老人端",
        "updated": bool(r.get("updated")),
    })


@app.get("/api/v1/family/pending")
async def family_pending(authorization: Optional[str] = Header(None)) -> JSONResponse:
    """家人端调用:列出"我绑定的所有老人"最新上传的、且没人反馈过的记录。"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    pending = STORE.pending_for_family(u.user_id)
    return _resp(0, "ok", {"records": pending})


@app.get("/api/v1/history")
async def history_list(q: str = "", authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    recs = STORE.list_records(u.user_id, query=q)
    out = []
    for r in recs:
        item = _record_payload(r)
        item["has_feedback"] = r.family_feedback is not None
        out.append(item)
    return _resp(0, "ok", {"records": out})


@app.get("/api/v1/history/{record_id}")
async def history_get(record_id: str, authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.get_record(record_id)
    if not r or not _can_access_record(r, u):
        return _resp(40401, "记录不存在", status_code=404)
    return _resp(0, "ok", _record_payload(r))


@app.get("/api/v1/media/{record_id}/{variant}")
async def media_file(
    record_id: str,
    variant: str,
    token: str = "",
    authorization: Optional[str] = Header(None),
):
    """Serve private media only to the owner or an accepted family member."""
    u = _auth_user(_extract_token(authorization) or token)
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    r = STORE.get_record(record_id)
    if not r or not _can_access_record(r, u):
        return _resp(40401, "媒体不存在", status_code=404)
    if variant not in ("original", "thumbnail"):
        return _resp(40001, "variant 必须是 original 或 thumbnail", status_code=400)
    if variant == "thumbnail" and not r.thumbnail_url:
        return _resp(40401, "该记录没有缩略图", status_code=404)
    candidates = [
        p for p in MEDIA_STORE_DIR.glob(f"{record_id}{'' if variant == 'original' else '_thumb'}.*")
    ]
    if not candidates:
        return _resp(40401, "媒体文件不存在", status_code=404)
    return FileResponse(candidates[0])


@app.get("/api/v1/messages")
async def messages_peek(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    recs = STORE.peek_pending_messages(u.user_id)
    return _resp(0, "ok", {"messages": [
        {
            "record_id": r.record_id,
            "title": _summarize_title(r.text),
            "media_kind": r.media_kind,
            "media_name": r.media_name,
            "thumbnail_url": r.thumbnail_url,
            "family_feedback": r.family_feedback,
            "family_comment": r.family_comment,
            "created_at": r.created_at,
        }
        for r in recs
    ]})


@app.post("/api/v1/messages/pop")
async def messages_pop(authorization: Optional[str] = Header(None)) -> JSONResponse:
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    recs = STORE.pop_pending_messages(u.user_id)
    return _resp(0, "ok", {"messages": [
        {
            "record_id": r.record_id,
            "title": _summarize_title(r.text),
            "media_kind": r.media_kind,
            "media_name": r.media_name,
            "thumbnail_url": r.thumbnail_url,
            "family_feedback": r.family_feedback,
            "family_comment": r.family_comment,
            "created_at": r.created_at,
        }
        for r in recs
    ]})


class _DetectError(Exception):
    """检测过程中可转为 HTTP 响应的错误。"""
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message


def _resolve_media_kind(filename: str, media_hint: Optional[str]) -> str:
    if media_hint and media_hint not in ("image", "audio", "video"):
        raise ValueError("media_hint 必须是 image/audio/video")
    if media_hint in ("image", "audio", "video"):
        return media_hint
    ext = os.path.splitext(filename or "")[1].lower()
    return "image" if ext in ALLOWED_EXT else "audio" if ext in AUDIO_EXTS else "video"


async def _detect_sync(raw: bytes, filename: str, media_hint: Optional[str]) -> Dict[str, Any]:
    """同步检测核心:OCR/ASR/Video + A1 风险判定,A1 失败时降级到纯规则。"""
    media_kind = _resolve_media_kind(filename, media_hint)
    text = ""
    a1_out: Dict[str, Any] = {}

    try:
        recog = await run_in_threadpool(_run_a1, raw, filename or "", {"lang": "auto"}, None)
        text = (recog.get("text") or "").strip()
        a1_out = recog.get("a1") or {}
    except (ServiceBusyError, MediaDecodeError, OcrError, OcrTimeoutError, OcrInputError, OcrBackendMissing, ASRError, ASRBackendMissing, ASRLoadError, ASRTimeoutError) as e:
        raise _DetectError(50300, str(e))
    except (A1BackendMissing, A1DependencyMissing, A1LoadError) as e:
        logger.warning("A1 不可用,降级到纯规则: %s", e)
        a1_out = {}
        try:
            recog = await run_in_threadpool(_run_text_only, raw, filename or "")
            text = (recog.get("text") or "").strip()
        except Exception as inner:
            logger.exception("text recognition fallback failed")
            raise _DetectError(50300, f"识别失败: {inner}")
    except ValueError as e:
        raise _DetectError(40002, str(e))
    except Exception as e:
        logger.exception("detect_full error")
        raise _DetectError(50002, f"内部错误: {e}")

    if not a1_out:
        try:
            from a1_extension.backend.risk.classifier import AdRiskClassifier
            a1_out = AdRiskClassifier().classify(text).to_dict()
        except ImportError as e:
            raise _DetectError(50310, f"A1 模块不可用: {e}")
        except Exception as e:
            logger.exception("rules fallback error")
            raise _DetectError(50002, f"风险判定失败: {e}")

    return {
        "media_kind": media_kind,
        "text": text,
        "is_ad": a1_out.get("is_ad"),
        "risk_level": a1_out.get("risk_level"),
        "risk_tags": list(a1_out.get("risk_tags") or []),
        "evidence_spans": list(a1_out.get("evidence_spans") or []),
        "model_version": a1_out.get("model_version", "rules"),
    }


@app.post("/api/v1/detect")
async def detect_full(
    file: UploadFile = File(...),
    thumbnail: Optional[UploadFile] = File(None),
    media_hint: Optional[str] = Form(None),
    authorization: Optional[str] = Header(None),
) -> JSONResponse:
    """同步检测:适合小文件/低延迟场景。"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    try:
        kind = _resolve_media_kind(file.filename or "", media_hint)
        raw = await file.read()
        limit = MAX_UPLOAD_BYTES if kind == "image" else int(MEDIA_MAX_MB * 1024 * 1024)
        if not raw:
            raise _DetectError(40001, "上传文件为空")
        if len(raw) > limit:
            raise _DetectError(40001, f"文件超过大小限制（{limit // (1024 * 1024)}MB）")
        thumbnail_raw = await thumbnail.read() if thumbnail else None
        result = await _detect_sync(raw, file.filename or "", media_hint)
    except _DetectError as e:
        return _resp(e.code, e.message, status_code=e.code if e.code >= 400 else 500)
    except ValueError as e:
        return _resp(40001, str(e), status_code=400)
    rid = uuid.uuid4().hex[:12]
    rec = DetectionRecord(
        record_id=rid,
        user_id=u.user_id,
        media_kind=result["media_kind"],
        media_name=file.filename or "未命名",
        text=result["text"],
        is_ad=result["is_ad"],
        risk_level=result["risk_level"],
        risk_tags=result["risk_tags"],
        evidence_spans=result["evidence_spans"],
    )
    _persist_record_media(
        rec,
        raw,
        file.filename or "",
        media_hint,
        thumbnail_raw=thumbnail_raw,
        thumbnail_name=thumbnail.filename if thumbnail else "",
    )
    STORE.add_record(rec)
    payload = _record_payload(rec)
    payload["type"] = rec.media_kind
    payload["model_version"] = result["model_version"]
    return _resp(0, "ok", payload)


@app.post("/api/v1/detect/text")
async def detect_text(payload: dict, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """Accept plain text without OCR and save it in the same record stream."""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    text = (payload.get("text") or "").strip()
    if not text:
        return _resp(40001, "请输入文字内容", status_code=400)
    if len(text) > 10000:
        return _resp(40001, "文字内容不能超过 10000 字", status_code=400)
    try:
        from a1_extension.backend.risk.classifier import AdRiskClassifier
        a1_out = AdRiskClassifier().classify(text).to_dict()
    except Exception as e:
        logger.exception("text risk classify failed")
        return _resp(50002, f"风险判定失败: {e}", status_code=500)
    rid = uuid.uuid4().hex[:12]
    rec = DetectionRecord(
        record_id=rid,
        user_id=u.user_id,
        media_kind="text",
        media_name="文字信息",
        text=text,
        is_ad=a1_out.get("is_ad"),
        risk_level=a1_out.get("risk_level"),
        risk_tags=list(a1_out.get("risk_tags") or []),
        evidence_spans=list(a1_out.get("evidence_spans") or []),
    )
    STORE.add_record(rec)
    payload = _record_payload(rec)
    payload["type"] = "text"
    payload["model_version"] = a1_out.get("model_version", "rules")
    return _resp(0, "ok", payload)


def _detect_job(
    job_id: str,
    raw: bytes,
    filename: str,
    user_id: str,
    media_hint: Optional[str] = None,
    thumbnail_raw: Optional[bytes] = None,
    thumbnail_name: str = "",
) -> None:
    """后台线程跑 OCR + A1 + 写记录(异步端点用)。"""
    def prog(p: int, s: str, m: str) -> None:
        update_job(job_id, progress=p, stage=s, message=m)
    try:
        update_job(job_id, status="running", stage="decode", message="识别中...")
        media_kind = _resolve_media_kind(filename, media_hint)
        try:
            recog = _run_a1(raw, filename, {"lang": "auto"}, progress=prog)
            text = (recog.get("text") or "").strip()
            a1_out = recog.get("a1") or {}
        except (ServiceBusyError, MediaDecodeError, OcrError, OcrTimeoutError, OcrInputError, OcrBackendMissing, ASRError, ASRBackendMissing, ASRLoadError, ASRTimeoutError) as e:
            update_job(job_id, status="failed", stage="error", message=str(e), error={"code": 50300})
            return
        except (A1BackendMissing, A1DependencyMissing, A1LoadError) as e:
            logger.warning("A1 不可用,降级到纯规则: %s", e)
            try:
                recog2 = _run_text_only(raw, filename)
                text = (recog2.get("text") or "").strip()
            except Exception as inner:
                logger.exception("text fallback failed")
                update_job(job_id, status="failed", stage="error", message=f"识别失败: {inner}", error={"code": 50300})
                return
            a1_out = {}
        except Exception as e:
            logger.exception("detect_job unexpected")
            update_job(job_id, status="failed", stage="error", message=f"内部错误: {e}", error={"code": 50002})
            return

        prog(80, "a1", "分析广告风险...")
        if not a1_out:
            try:
                from a1_extension.backend.risk.classifier import AdRiskClassifier
                a1_out = AdRiskClassifier().classify(text).to_dict()
            except Exception as e:
                logger.exception("rules fallback error")
                update_job(job_id, status="failed", stage="error", message=f"风险判定失败: {e}", error={"code": 50002})
                return

        rid = uuid.uuid4().hex[:12]
        rec = DetectionRecord(
            record_id=rid,
            user_id=user_id,
            media_kind=media_kind,
            media_name=filename or "未命名",
            text=text,
            is_ad=a1_out.get("is_ad"),
            risk_level=a1_out.get("risk_level"),
            risk_tags=list(a1_out.get("risk_tags") or []),
            evidence_spans=list(a1_out.get("evidence_spans") or []),
        )
        _persist_record_media(
            rec,
            raw,
            filename,
            media_hint,
            thumbnail_raw=thumbnail_raw,
            thumbnail_name=thumbnail_name,
        )
        STORE.add_record(rec)
        done_result = _record_payload(rec)
        done_result["type"] = media_kind
        done_result["model_version"] = a1_out.get("model_version", "rules")
        update_job(
            job_id,
            status="done", progress=100, stage="done", message="完成",
            result=done_result,
        )
    except Exception as e:
        logger.exception("detect_job fatal")
        update_job(job_id, status="failed", stage="error", message=f"内部错误: {e}", error={"code": 50002})


@app.post("/api/v1/detect/async", status_code=200)
async def detect_full_async(
    file: UploadFile = File(...),
    thumbnail: Optional[UploadFile] = File(None),
    media_hint: Optional[str] = Form(None),
    authorization: Optional[str] = Header(None),
) -> JSONResponse:
    """异步检测:大文件不阻塞,返回 job_id,轮询 /api/v1/jobs/{job_id}。"""
    u = _auth_user(_extract_token(authorization))
    if not u:
        return _resp(40100, "未登录或 token 无效", status_code=401)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT and ext not in AUDIO_EXTS and ext not in VIDEO_EXTS:
        return _resp(40001, f"不支持的文件类型: {ext or '?'}", status_code=400)
    raw = await file.read()
    if len(raw) == 0:
        return _resp(40001, "上传文件为空", status_code=400)
    limit = MAX_UPLOAD_BYTES if ext in ALLOWED_EXT else int(MEDIA_MAX_MB * 1024 * 1024)
    if len(raw) > limit:
        return _resp(40001, f"文件超过大小限制（{limit // (1024 * 1024)}MB）", status_code=400)
    if media_hint and media_hint not in ("image", "audio", "video"):
        return _resp(40001, "media_hint 必须是 image/audio/video", status_code=400)
    thumbnail_raw = await thumbnail.read() if thumbnail else None
    job_id = create_job(file.filename or "", kind="detect")
    try:
        loop = asyncio.get_running_loop()
        loop.run_in_executor(
            None,
            _detect_job,
            job_id,
            raw,
            file.filename or "",
            u.user_id,
            media_hint,
            thumbnail_raw,
            thumbnail.filename if thumbnail else "",
        )
    except Exception as e:
        return _resp(50002, f"任务创建失败: {e}", status_code=500)
    return _resp(0, "任务已创建", {"job_id": job_id, "poll_url": f"/api/v1/jobs/{job_id}"})


_ROOT_DIR = Path(__file__).resolve().parents[2]  # D:\FuKeSong\
_ELDER_WEB_DIR = _ROOT_DIR / "elder" / "web-app"
_FAMILY_WEB_DIR = _ROOT_DIR / "family" / "web-app"
_SERVER_ADMIN_DIR = _ROOT_DIR / "server" / "admin-web"
_WEB_COMMON_DIR = _ROOT_DIR / "web-common"
_LEGACY_WEB_DIR = Path(__file__).resolve().parent / "web"


@app.get("/web-app", include_in_schema=False)
async def elder_web_redirect():
    return RedirectResponse("/web-app/")


@app.get("/family-web", include_in_schema=False)
async def family_web_redirect():
    return RedirectResponse("/family-web/")


@app.get("/server-admin", include_in_schema=False)
async def server_admin_redirect():
    return RedirectResponse("/server-admin/")

if _WEB_COMMON_DIR.is_dir():
    app.mount("/web-common", StaticFiles(directory=str(_WEB_COMMON_DIR)), name="web-common")
    logger.info("共享前端资源已挂载: %s -> /web-common/", _WEB_COMMON_DIR)
else:
    logger.warning("未找到共享前端资源目录 %s", _WEB_COMMON_DIR)

if _ELDER_WEB_DIR.is_dir():
    app.mount("/web-app", StaticFiles(directory=str(_ELDER_WEB_DIR), html=True), name="elder-web")
    logger.info("老人端前端已挂载: %s -> /web-app/", _ELDER_WEB_DIR)
else:
    logger.warning("未找到老人端前端目录 %s", _ELDER_WEB_DIR)

if _FAMILY_WEB_DIR.is_dir():
    app.mount("/family-web", StaticFiles(directory=str(_FAMILY_WEB_DIR), html=True), name="family-web")
    logger.info("家人端前端已挂载: %s -> /family-web/", _FAMILY_WEB_DIR)
else:
    logger.warning("未找到家人端前端目录 %s", _FAMILY_WEB_DIR)

if _SERVER_ADMIN_DIR.is_dir():
    app.mount("/server-admin", StaticFiles(directory=str(_SERVER_ADMIN_DIR), html=True), name="server-admin")
    logger.info("服务器管理端已挂载: %s -> /server-admin/", _SERVER_ADMIN_DIR)
else:
    logger.warning("未找到服务器管理端目录 %s", _SERVER_ADMIN_DIR)

if _LEGACY_WEB_DIR.is_dir():
    # 保留旧版根目录静态(旧 index.html 入口)
    app.mount("/", StaticFiles(directory=str(_LEGACY_WEB_DIR), html=True), name="legacy-web")
    logger.info("旧版根目录前端已挂载: %s -> /", _LEGACY_WEB_DIR)


def main() -> None:
    parser = argparse.ArgumentParser(description="OCR HTTP 服务")
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    parser.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")))
    parser.add_argument("--preload", action="store_true", help="启动时预热加载模型")
    parser.add_argument("--ssl-keyfile", default=os.getenv("SSL_KEYFILE"))
    parser.add_argument("--ssl-certfile", default=os.getenv("SSL_CERTFILE"))
    parser.add_argument("--proxy-headers", action="store_true", default=os.getenv("PROXY_HEADERS", "0") == "1")
    parser.add_argument("--forwarded-allow-ips", default=os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1"))
    parser.add_argument("--timeout-keep-alive", type=int, default=int(os.getenv("TIMEOUT_KEEP_ALIVE", "5")))
    parser.add_argument("--limit-concurrency", type=int, default=int(os.getenv("LIMIT_CONCURRENCY", "0")))
    args = parser.parse_args()
    if bool(args.ssl_keyfile) != bool(args.ssl_certfile):
        parser.error("--ssl-keyfile 和 --ssl-certfile 必须同时提供")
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
        ssl_keyfile=args.ssl_keyfile,
        ssl_certfile=args.ssl_certfile,
        proxy_headers=args.proxy_headers,
        forwarded_allow_ips=args.forwarded_allow_ips,
        timeout_keep_alive=args.timeout_keep_alive,
        limit_concurrency=args.limit_concurrency or None,
    )


if __name__ == "__main__":
    main()
