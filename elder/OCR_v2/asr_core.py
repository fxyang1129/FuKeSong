# -*- coding: utf-8 -*-
"""音频识别核心：加载 faster-whisper 模型，把音频（wav/mp3/m4a/amr/ogg 等）转写为文字。

- 依赖：faster-whisper（CTranslate2，CPU int8 即可流畅跑小模型）+ ffmpeg 解码（推荐 imageio-ffmpeg）
- 模型：默认 base（中英混合、精度/速度均衡），可用环境变量 ASR_MODEL 换 tiny/small/medium
- 精度优先细节：VAD 过滤静音、beam=1、语言自动检测（可指定 zh/en）、重复惩罚
"""
from __future__ import annotations

import io
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional

_ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
_MODELS_DIR = os.path.join(_ROOT_DIR, "models")
_ASR_MODELS_DIR = os.path.join(_MODELS_DIR, "asr")
os.makedirs(_ASR_MODELS_DIR, exist_ok=True)

logger = logging.getLogger("asr_core")

# ---------------- 配置（环境变量可覆盖） ----------------
ASR_MODEL = os.getenv("ASR_MODEL", "base")           # tiny / base / small / medium
ASR_DEVICE = os.getenv("ASR_DEVICE", "auto")          # auto / cpu / cuda
ASR_COMPUTE = os.getenv("ASR_COMPUTE", "int8")        # int8 / float16 / float32
ASR_BEAM = int(os.getenv("ASR_BEAM", "1"))            # 波束越小越快
# 幻觉/重复抑制(默认按推荐值;若需压测可调回)
ASR_REPETITION_PENALTY = float(os.getenv("ASR_REPETITION_PENALTY", "1.05"))
ASR_MIN_SILENCE_MS = int(os.getenv("ASR_MIN_SILENCE_MS", "500"))     # VAD 静音下限
ASR_COMPRESSION_RATIO_THR = float(os.getenv("ASR_COMPRESSION_RATIO_THR", "2.4"))
ASR_LOG_PROB_THR = float(os.getenv("ASR_LOG_PROB_THR", "-1.0"))
ASR_NO_SPEECH_THR = float(os.getenv("ASR_NO_SPEECH_THR", "0.6"))
ASR_TEMPERATURE = float(os.getenv("ASR_TEMPERATURE", "0.0"))          # 0=确定性
ASR_LANG = os.getenv("ASR_LANG", "auto")              # auto / zh / en
ASR_VAD = os.getenv("ASR_VAD", "1") in ("1", "true", "True")               # VAD 过滤静音
ASR_WORKERS = max(1, int(os.getenv("ASR_WORKERS", "3")))                   # 并发上限
ASR_QUEUE_TIMEOUT = float(os.getenv("ASR_QUEUE_TIMEOUT", "30"))
ASR_RUN_TIMEOUT = float(os.getenv("ASR_RUN_TIMEOUT", "300"))
ASR_MODEL_DIR = os.getenv("ASR_MODEL_DIR") or _ASR_MODELS_DIR
# 随程序分发的离线模型目录（优先使用，避免首次调用联网下载）
ASR_LOCAL_DIR = os.getenv("ASR_LOCAL_DIR") or os.path.join(_ASR_MODELS_DIR, f"faster-whisper-{ASR_MODEL}")
# CTranslate2 并行：num_workers 让多个转写请求真正并行（默认 1 会把并发请求串行化）
ASR_NUM_WORKERS = max(1, int(os.getenv("ASR_NUM_WORKERS", str(ASR_WORKERS))))
# 每个 worker 的 CPU 线程数；0 = 自动按核数/worker 数均分，避免多请求互相抢占
_ASR_CPU_THREADS_ENV = int(os.getenv("ASR_CPU_THREADS", "0"))
ASR_CPU_THREADS = _ASR_CPU_THREADS_ENV if _ASR_CPU_THREADS_ENV > 0 else max(
    1, (os.cpu_count() or 4) // ASR_NUM_WORKERS
)


class ASRError(Exception):
    """音频识别业务异常基类。"""


class ASRBackendMissing(ASRError):
    def __init__(self) -> None:
        super().__init__(
            "音频识别后端未安装：请先执行 pip install faster-whisper "
            "（模型在首次调用时自动下载，可设 ASR_MODEL_DIR 指定缓存目录）"
        )


class ASRLoadError(ASRError):
    """模型加载/下载失败。"""


class ASRTimeoutError(ASRError):
    """排队或单次转写超时。"""


class ASRInputError(ASRError):
    """音频输入非法。"""


def _norm_lang(lang: str) -> str:
    if lang in ("zh", "ch", "cn", "Chinese"):
        return "zh"
    if lang in ("en", "English"):
        return "en"
    return "auto"


class ASREngine:
    """faster-whisper 引擎（进程内单例 + 锁保护加载）。"""

    def __init__(self) -> None:
        self._model: Any = None
        self._model_name: str = "<not-loaded>"
        self._lock = threading.Lock()
        self._load_error: Optional[Exception] = None

    def ensure_loaded(self) -> None:
        with self._lock:
            if self._model is not None:
                return
            try:
                from faster_whisper import WhisperModel
            except Exception as exc:  # noqa: BLE001
                logger.warning("faster-whisper 未安装: %s", exc)
                raise ASRBackendMissing() from exc
            # 国内网络下 HuggingFace 直连易遇 SSL 问题：默认走 hf-mirror 镜像（可被 HF_ENDPOINT 覆盖）
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # 新版 CAS(xet) 存储与镜像不兼容，回退经典下载
            os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
            try:
                device = ASR_DEVICE
                if device == "auto":
                    try:
                        import ctranslate2
                        device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
                    except Exception:  # noqa: BLE001
                        device = "cpu"
                if os.path.isfile(os.path.join(ASR_LOCAL_DIR, "model.bin")):
                    model_ref: str = ASR_LOCAL_DIR
                    download_root = None
                    source = "local"
                else:
                    model_ref = ASR_MODEL
                    download_root = ASR_MODEL_DIR
                    source = "download"
                self._model = WhisperModel(
                    model_ref,
                    device=device,
                    compute_type=ASR_COMPUTE,
                    download_root=download_root,
                    cpu_threads=ASR_CPU_THREADS,
                    num_workers=ASR_NUM_WORKERS,
                )
                self._model_name = (
                    f"faster-whisper({ASR_MODEL}|{device}:{ASR_COMPUTE}|{source}"
                    f"|workers={ASR_NUM_WORKERS},threads={ASR_CPU_THREADS})"
                )
                logger.info("ASR 引擎就绪: %s", self._model_name)
            except Exception as exc:  # noqa: BLE001
                self._load_error = exc
                logger.exception("ASR 引擎加载失败")
                raise ASRLoadError(
                    f"语音模型加载失败: {exc}（首次运行需联网下载模型，可设 ASR_MODEL_DIR 指定缓存）"
                ) from exc

    @property
    def backend(self) -> str:
        return self._model_name

    def transcribe(self, wav_bytes: bytes, lang: str = "auto") -> Dict[str, Any]:
        """输入 16kHz 单声道 wav 字节（见 media_utils.decode_audio），返回结构化转写。"""
        self.ensure_loaded()
        t0 = time.perf_counter()
        lang_code = _norm_lang(lang)
        segments_iter, info = self._model.transcribe(
            io.BytesIO(wav_bytes),
            language=None if lang_code == "auto" else lang_code,
            task="transcribe",
            beam_size=ASR_BEAM,
            vad_filter=ASR_VAD,
            vad_parameters={"min_silence_duration_ms": ASR_MIN_SILENCE_MS},
            condition_on_previous_text=False,
            repetition_penalty=ASR_REPETITION_PENALTY,
            compression_ratio_threshold=ASR_COMPRESSION_RATIO_THR,
            log_prob_threshold=ASR_LOG_PROB_THR,
            no_speech_threshold=ASR_NO_SPEECH_THR,
            temperature=[ASR_TEMPERATURE],  # 强制确定性,牺牲 fallback 换取稳定性
            without_timestamps=False,
        )
        segments: List[Dict[str, Any]] = []
        text_parts: List[str] = []
        score_sum = 0.0
        for seg in segments_iter:
            txt = (seg.text or "").strip()
            if not txt:
                continue
            conf = max(0.0, min(1.0, (float(seg.avg_logprob) + 1.0)))
            segments.append(
                {"start": round(float(seg.start), 2), "end": round(float(seg.end), 2), "text": txt, "confidence": round(conf, 4)}
            )
            text_parts.append(txt)
            score_sum += conf
        text = "\n".join(text_parts).strip()
        elapsed_s = time.perf_counter() - t0
        return {
            "text": text,
            "segments": segments,
            "n_segments": len(segments),
            "confidence": round(score_sum / max(1, len(segments)), 4),
            "lang": lang_code if lang_code != "auto" else (lang_code),
            "engine": self._model_name,
            "elapsed_s": round(elapsed_s, 2),
            "duration_s": round(float(getattr(info, "duration", 0.0)), 2),
        }


class ASRPool:
    """ASR 并发池：信号量限流 + 引擎懒加载（与 OCR 池同款设计）。"""

    def __init__(
        self,
        max_concurrent: int = ASR_WORKERS,
        queue_timeout: float = ASR_QUEUE_TIMEOUT,
    ) -> None:
        self.max_concurrent = max_concurrent
        self.queue_timeout = queue_timeout
        self._sem = threading.BoundedSemaphore(max_concurrent)
        self._lock = threading.Lock()
        self._engine: Optional[ASREngine] = None

    def _get_engine(self) -> ASREngine:
        with self._lock:
            if self._engine is None:
                self._engine = ASREngine()
            return self._engine

    def run(self, wav_bytes: bytes, lang: str = "auto") -> Dict[str, Any]:
        if not self._sem.acquire(timeout=self.queue_timeout):
            raise ASRTimeoutError("服务繁忙：音频任务排队超时，请稍后再试")
        try:
            return self._get_engine().transcribe(wav_bytes, lang=lang)
        finally:
            self._sem.release()

    def try_load(self) -> Tuple[bool, str]:
        """启动时预热用：加载成功返回 (True, detail)，失败返回 (False, 原因)。"""
        try:
            eng = self._get_engine()
            eng.ensure_loaded()
            return True, eng.backend
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)
