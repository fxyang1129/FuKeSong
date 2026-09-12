# -*- coding: utf-8 -*-
"""视频识别核心：优先抽音频做语音转写，文字过少/置信度低时降级抽帧做图像 OCR。

策略（与需求一致）：
1. 先用 ffmpeg 抽视频音轨 → ASR（faster-whisper）转写；
2. 若音轨缺失 / 转写出文字太少 / 平均置信度低：
   则均匀抽取 <=max_frames 帧（默认 3，速度优先）逐帧做图像 OCR；
3. 结果统一 JSON：mode 标明用了 audio / frames / audio+frames。
"""
from __future__ import annotations

import logging
import os
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

try:  # noqa: WPS433
    import cv2
except Exception:  # noqa: BLE001
    cv2 = None

import numpy as np

from media_utils import MediaDecodeError, decode_audio_to_wav, extract_frames, probe_duration

logger = logging.getLogger("video_core")

VIDEO_MAX_FRAMES = max(1, min(8, int(os.getenv("VIDEO_MAX_FRAMES", "3"))))
VIDEO_MIN_TEXT_CHARS = int(os.getenv("VIDEO_MIN_TEXT_CHARS", "20"))
VIDEO_ASR_CONF_THR = float(os.getenv("VIDEO_ASR_CONF_THR", "0.5"))


def _ocr_frame(ocr_run: Callable[[np.ndarray], Dict[str, Any]], jpeg: bytes) -> Dict[str, Any]:
    """jpeg 字节 → OCR 结果 dict（缺缓存）。"""
    if cv2 is None:
        return {"text": "", "n_lines": 0, "stats": {"elapsed_ms": 0.0}}
    img = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return {"text": "", "n_lines": 0, "stats": {"elapsed_ms": 0.0}}
    return ocr_run(img)


def recognize_video(
    raw: bytes,
    filename: str,
    params: Optional[Dict[str, Any]],
    asr_run: Callable[[bytes, str], Dict[str, Any]],
    ocr_run: Callable[[np.ndarray], Dict[str, Any]],
    progress: Callable[[int, str, str], None] = None,
) -> Dict[str, Any]:
    """视频识别入口。params 支持 lang / max_frames / min_text_chars / use_frames。"""
    def rep(p: int, s: str, m: str = "") -> None:
        if progress is not None:
            try:
                progress(int(p), s, m)
            except Exception:  # noqa: BLE001
                pass

    p = params or {}
    lang = str(p.get("lang") or "auto")
    max_frames = max(1, min(8, int(p.get("max_frames") or VIDEO_MAX_FRAMES)))
    min_chars = max(0, int(p.get("min_text_chars") or VIDEO_MIN_TEXT_CHARS))
    force_frames = bool(p.get("force_frames"))  # 调试用：跳过音频直接抽帧
    t0 = time.perf_counter()

    # ---- 1) 时长探测 + 抽音频 ----
    rep(8, "probe", "解析视频时长…")
    duration = probe_duration(raw, filename)
    audio: Optional[Dict[str, Any]] = None
    audio_err = ""
    if not force_frames:
        rep(20, "audio", "抽取音轨并转写…")
        try:
            wav_bytes, adur = decode_audio_to_wav(raw, filename)
            audio = asr_run(wav_bytes, lang)
            audio["dur_audio"] = round(adur, 2)
        except MediaDecodeError as exc:
            audio_err = str(exc)[:200]
            logger.warning("视频音频处理失败，走抽帧降级: %s", exc)
        except Exception as exc:  # noqa: BLE001
            audio_err = str(exc)[:200]
            logger.warning("视频 ASR 失败，走抽帧降级: %s", exc)

    # ---- 2) 判定是否需要图像帧降级 ----
    n_audio_chars = len((audio or {}).get("text") or "")
    audio_conf = float((audio or {}).get("confidence") or 0.0)
    need_frames = force_frames or audio is None or n_audio_chars < min_chars or audio_conf < VIDEO_ASR_CONF_THR
    rep(30, "decision", f"音频文字 {n_audio_chars} 字 / 置信度 {audio_conf:.2f} → {'需要抽帧' if need_frames else '音频足够'}")

    # ---- 3) 抽帧 OCR（降级/补齐）----
    frames_out: List[Dict[str, Any]] = []
    frames_failed = False  # 抽帧失败但有 audio 时记入 stats
    if need_frames:
        rep(40, "frames", f"抽取 ≤{max_frames} 帧做图像识别…")
        try:
            frames = extract_frames(raw, max_frames, duration=duration)
        except MediaDecodeError as exc:
            if audio is None:
                raise
            frames = []
            frames_failed = True
            logger.warning("抽帧失败但有音频,仅依赖音频结果: %s", exc)
        total_f = max(1, len(frames))
        for i, (ft, jpeg) in enumerate(frames):
            rep(40 + int(45 * (i + 1) / total_f), "frames", f"识别第 {i + 1}/{len(frames)} 帧 @ {ft:.1f}s")
            try:
                res = _ocr_frame(ocr_run, jpeg)
                frames_out.append({"time_s": ft, "frame": res})
            except Exception as exc:  # noqa: BLE001
                logger.warning("帧 %s OCR 失败: %s", ft, exc)

    # ---- 4) 拼装统一 JSON ----
    mode = "audio" if audio and not frames_out else ("frames" if frames_out else "none")
    if audio and frames_out:
        mode = "audio+frames"
    parts: List[str] = []
    if audio and audio.get("text"):
        parts.append(("[语音] " + audio["text"]))
    for fr in frames_out:
        ftxt = (fr.get("frame") or {}).get("text") or ""
        if ftxt:
            parts.append(f"[画面 {fr['time_s']:.1f}s] {ftxt}")
    total_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "type": "video",
        "mode": mode,
        "duration_s": round(duration, 2),
        "text": "\n\n".join(parts),
        "audio": audio,
        "audio_err": audio_err or None,
        "frames": [
            {
                "time_s": fr["time_s"],
                "text": (fr.get("frame") or {}).get("text") or "",
                "n_lines": (fr.get("frame") or {}).get("stats", {}).get("n_lines", 0),
                "elapsed_ms": round((fr.get("frame") or {}).get("stats", {}).get("elapsed_ms", 0.0), 1),
            }
            for fr in frames_out
        ],
        "stats": {
            "total_ms": round(total_ms, 1),
            "n_frames": len(frames_out),
            "frames_failed": frames_failed,
            "strategy": "audio优先，文字过少/置信度低时抽帧降级",
        },
    }
