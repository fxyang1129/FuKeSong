# -*- coding: utf-8 -*-
"""媒体工具：统一处理音频/视频 —— 解码为 16kHz 单声道 wav、抽帧、时长探测。

实现要点：
- 优先使用系统 ffmpeg（PATH 中可找到）；找不到则用 imageio-ffmpeg 附带的二进制。
- ffmpeg 一律「先落盘临时文件（保留原扩展名）再处理」：MP4/MOV 等容器的索引
  （moov）常写在文件末尾，直接走 stdin 会报 “partial file”，临时文件可 seek，
  兼容手机相机输出的视频；处理后自动删除临时文件。
- ffmpeg 缺失时仅对 .wav 做 Python 原生解码，其它格式抛 MediaDecodeError 并提示安装。
"""
from __future__ import annotations

import io as _io
import logging
import os as _os
import re
import shutil
import struct as _st
import subprocess
import tempfile as _tempfile
import wave as wave_mod
from typing import List, Optional, Tuple

logger = logging.getLogger("media_utils")

AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".oga", ".opus", ".amr", ".wma", ".webm"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".m4v", ".ts", ".mts", ".3gp"}

# 临时文件目录：默认放项目内（D 盘），可用 MEDIA_TEMP_DIR 覆盖，避免用户目录含中文导致异常
_DEFAULT_TEMP_DIR = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".tmp")
TEMP_DIR = _os.getenv("MEDIA_TEMP_DIR") or _DEFAULT_TEMP_DIR


class MediaDecodeError(Exception):
    """媒体解码失败（缺 ffmpeg / 文件损坏 / 无音轨等）。"""


def _ffmpeg() -> Optional[str]:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


def ensure_ffmpeg() -> str:
    exe = _ffmpeg()
    if not exe:
        raise MediaDecodeError("未找到 ffmpeg：请执行 pip install imageio-ffmpeg（或安装系统 ffmpeg 并加入 PATH）")
    return exe


def _safe_suffix(filename: str = "") -> str:
    ext = _os.path.splitext(filename or "")[1].lower()
    if ext and re.fullmatch(r"\.[a-z0-9]{1,6}", ext):
        return ext
    return ".bin"


def _temp_dir() -> Optional[str]:
    d = TEMP_DIR
    if not d:
        return None
    try:
        _os.makedirs(d, exist_ok=True)
        return d
    except OSError:
        return None


def _run_ffmpeg(
    args: List[str],
    data: bytes,
    timeout: float = 120.0,
    filename: str = "",
    input_args: Optional[List[str]] = None,
    loglevel: str = "error",
) -> Tuple[bytes, str]:
    """落盘临时文件后运行 ffmpeg。

    - args: -i 之后的输出参数（含输出路径/pipe）
    - input_args: 放在 -i 之前的参数（如 -ss 快速定位），默认 []
    - loglevel: 传 "info" 时可拿到 Input/Duration 横幅（用于探测）
    """
    exe = ensure_ffmpeg()
    tmp: Optional[str] = None
    try:
        fd, tmp = _tempfile.mkstemp(suffix=_safe_suffix(filename), prefix="ocr_media_", dir=_temp_dir())
        with _os.fdopen(fd, "wb") as f:
            f.write(data)
        cmd = [exe, "-hide_banner", "-loglevel", loglevel, "-y"] + (input_args or []) + ["-i", tmp] + args
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise MediaDecodeError(f"媒体处理超时（>{timeout:.0f}s）") from exc
        if proc.returncode != 0:
            raise MediaDecodeError(f"ffmpeg 处理失败: {proc.stderr.decode('utf-8', 'ignore')[:300]}")
        return proc.stdout, proc.stderr.decode("utf-8", "ignore")
    finally:
        if tmp:
            try:
                _os.remove(tmp)
            except OSError:
                pass


def _wav_duration(data: bytes) -> float:
    """wav 时长（秒）。流式输出或占位头（data 长度=0xFFFFFFFF）时按实际字节兜底。"""
    try:
        with wave_mod.open(_io.BytesIO(data), "rb") as w:
            rate = w.getframerate() or 1
            ch = max(1, w.getnchannels() or 1)
            sw = max(1, w.getsampwidth() or 2)
            n = w.getnframes()
        n_bytes_avail = max(0, len(data) - 44)
        n_max = n_bytes_avail // (ch * sw)
        if n <= 0 or n > n_max:
            n = n_max  # 头字段异常（如 0xFFFFFFFF 占位），按实际字节算
        return n / float(rate)
    except Exception:  # noqa: BLE001
        return 0.0


def _is_16k_mono_wav(data: bytes) -> bool:
    try:
        with wave_mod.open(_io.BytesIO(data), "rb") as w:
            return w.getframerate() == 16000 and w.getnchannels() == 1
    except Exception:  # noqa: BLE001
        return False


def _resample_wav_python(data: bytes) -> bytes:
    """纯 Python 简易重采样（线性抽取），仅作 ffmpeg 缺失时的保底。"""
    import numpy as np

    with wave_mod.open(_io.BytesIO(data), "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise MediaDecodeError("仅支持 16bit wav，其余格式请安装 ffmpeg")
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    if sr != 16000:
        idx = np.linspace(0, len(arr) - 1, int(len(arr) * 16000 / sr)).astype(np.int64)
        arr = arr[idx]
    pcm = arr.astype(np.int16)
    buf = _io.BytesIO()
    data_len = len(pcm) * 2
    buf.write(b"RIFF")
    buf.write(_st.pack("<I", 36 + data_len))
    buf.write(b"WAVEfmt ")
    buf.write(_st.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16))
    buf.write(b"data")
    buf.write(_st.pack("<I", data_len))
    buf.write(pcm.tobytes())
    return buf.getvalue()


def decode_audio_to_wav(data: bytes, filename: str = "") -> Tuple[bytes, float]:
    """任意音频 → (16kHz 单声道 wav 字节, 时长秒)。"""
    if not data:
        raise MediaDecodeError("音频文件为空")
    if _ffmpeg() is None:
        if filename.lower().endswith(".wav"):
            if _is_16k_mono_wav(data):
                return data, _wav_duration(data)
            try:
                return _resample_wav_python(data), _wav_duration(data)
            except Exception as exc:  # noqa: BLE001
                raise MediaDecodeError(f"解码 wav 失败: {exc}（mp3/m4a 等请安装 ffmpeg）") from exc
        raise MediaDecodeError("未找到 ffmpeg：请执行 pip install imageio-ffmpeg 后重试")
    out, _ = _run_ffmpeg(["-vn", "-ac", "1", "-ar", "16000", "-f", "wav", "pipe:1"], data, filename=filename or "audio.mp3")
    if not out or len(out) < 44:
        raise MediaDecodeError("音频解码结果为空（可能无音轨或文件损坏）")
    return out, _wav_duration(out)


def probe_duration(data: bytes, filename: str = "") -> float:
    """探测媒体时长（秒）；失败返回 0。"""
    if filename.lower().endswith(".wav"):
        dur = _wav_duration(data)
        if dur > 0:
            return dur
    try:
        _, err = _run_ffmpeg(["-f", "null", "-"], data, filename=filename or "video.mp4", loglevel="info")
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception as exc:  # noqa: BLE001
        logger.warning("probe_duration 失败: %s", exc)
    return 0.0


def extract_frames(
    data: bytes,
    max_frames: int,
    duration: float = 0.0,
    min_gap_s: float = 1.0,
) -> List[Tuple[float, bytes]]:
    """从视频均匀抽取 <=max_frames 帧，返回 [(time_s, jpeg_bytes), ...]（重复帧去重）。

    精度说明: -ss 放在 -i 之后,确保 seek 到目标时间而非最近关键帧。
    ponytail: 单视频最多 8 帧,精度换速度可接受。
    """
    if not data:
        raise MediaDecodeError("视频文件为空")
    if duration <= 0:
        duration = probe_duration(data)
    if duration <= 0:
        duration = 1.001
    k = max(1, min(int(max_frames), int(duration // min_gap_s) + 1))
    if duration < 1.0:
        k = 1
    times = [duration / 2.0] if k == 1 else [duration * (i + 0.5) / k for i in range(k)]
    frames: List[Tuple[float, bytes]] = []
    for t in times:
        try:
            out, _ = _run_ffmpeg(
                ["-ss", f"{t:.3f}", "-frames:v", "1", "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "pipe:1"],
                data,
                filename="clip.mp4",
                input_args=None,  # 精确 seek 模式: -ss 在 -i 之后
                timeout=60.0,
            )
            if out:
                frames.append((round(t, 2), out))
        except Exception as exc:  # noqa: BLE001
            logger.warning("抽帧 t=%.2f 失败: %s", t, exc)
    seen: set = set()
    uniq: List[Tuple[float, bytes]] = []
    for t, fr in frames:
        if fr not in seen:
            seen.add(fr)
            uniq.append((t, fr))
    return uniq
