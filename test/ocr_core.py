# -*- coding: utf-8 -*-
"""OCR 识别核心：图片预处理（含艺术字二值化增强）-> 文本检测识别 -> 版面分析 -> 结构化 JSON。

后端：rapidocr（PP-OCRv5 轻量模型，onnxruntime CPU 推理，模型总量约 10-20MB）。
并发：引擎实例进程内共享，真正并发由服务层信号量控制。
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np

from ocr_layout import (
    TextBlock,
    TextLine,
    compute_reading_order,
    dedupe_lines,
    group_into_blocks,
    join_text,
)

_ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
_MODELS_DIR = os.path.join(_ROOT_DIR, "models")
_OCR_MODELS_DIR = os.path.join(_MODELS_DIR, "ocr")
os.makedirs(_OCR_MODELS_DIR, exist_ok=True)

# onnxruntime 每会话线程数：多请求并发时按核数均分，避免所有请求都抢满 CPU
_OCR_CONCURRENCY = max(1, int(os.getenv("OCR_MAX_CONCURRENCY", "6")))
_OCR_THREADS_ENV = int(os.getenv("OCR_CPU_THREADS", "0"))
_OCR_THREADS = _OCR_THREADS_ENV if _OCR_THREADS_ENV > 0 else max(1, (os.cpu_count() or 4) // _OCR_CONCURRENCY)

# 提前/优先把模型缓存指向项目目录，避免中文用户名主目录带来读写权限问题
_CACHE_DIR = os.path.join(_ROOT_DIR, ".cache")
os.environ.setdefault("XDG_CACHE_HOME", _CACHE_DIR)
os.environ.setdefault("RAPIDOCR_CACHE", _CACHE_DIR)
os.environ.setdefault("RAPIDOCR_HOME", _CACHE_DIR)

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

logger = logging.getLogger("ocr_core")

ProgressReport = Callable[[int, str, str], None]  # (percent, stage, message)


class OcrError(Exception):
    """OCR 业务异常基类。"""


class OcrInputError(OcrError):
    """输入图片/格式非法。"""


class OcrTimeoutError(OcrError):
    """单次推理超时。"""


class OcrBackendMissing(OcrError):
    """缺少 rapidocr / onnxruntime 依赖。"""

    def __init__(self) -> None:
        super().__init__(
            "OCR 后端未安装：请先执行 pip install -r requirements.txt "
            "（需要 rapidocr 与 onnxruntime）"
        )


@dataclass
class OcrConfig:
    """引擎配置（字段均可用环境变量覆盖，见 from_env()）。"""

    lang: str = "ch"              # ch=中英混合 / en=英文
    max_image_side: int = 2400      # 最长边上限（超出等比缩小，控制耗时）
    max_megapixels: float = 6.0     # 像素总量上限（百万像素）
    enhance_mode: str = "auto"      # auto/always/never：艺术字-花体字增强策略
    max_variants: int = 3           # 增强变体数量上限（二值化等）
    min_confidence: float = 0.4     # 低于该置信度的行会被丢弃
    layout_mode: str = "auto"       # auto/off：是否进行版面分析
    read_mode: str = "auto"         # auto/row/column：阅读顺序
    merge_iou: float = 0.55         # 多策略结果去重 IoU 阈值
    gap_factor: float = 0.9         # 段落分块空隙系数（相对行高）
    min_gap: float = 12.0           # 段落分块最小空隙（px）
    timeout: float = 180.0          # 单图推理超时（秒，超时不返回结果）

    @classmethod
    def from_env(cls) -> "OcrConfig":
        def _get(name: str, base: Any, cast: Callable[[str], Any]) -> Any:
            v = os.getenv(name)
            if v is None or v == "":
                return base
            try:
                return cast(v)
            except ValueError:
                return base

        return cls(
            lang=_get("OCR_LANG", "ch", str),
            max_image_side=_get("OCR_MAX_SIDE", 2400, int),
            max_megapixels=_get("OCR_MAX_MP", 6.0, float),
            enhance_mode=_get("OCR_ENHANCE", "auto", str),
            max_variants=_get("OCR_MAX_VARIANTS", 3, int),
            min_confidence=_get("OCR_MIN_CONF", 0.4, float),
            layout_mode=_get("OCR_LAYOUT", "auto", str),
            read_mode=_get("OCR_READ_MODE", "auto", str),
            timeout=_get("OCR_TIMEOUT", 180.0, float),
        )


def _r(v: float) -> float:
    return round(float(v), 1)


class OcrEngine:
    """线程安全的 OCR 引擎（进程内单例共享）。

    onnxruntime 的 session.run 支持并发调用；服务层再用信号量
    限制同时推理的请求数，即可在“多用户并发”下稳定排队。
    """

    def __init__(self, config: Optional[OcrConfig] = None):
        self.config = config or OcrConfig()
        self._engine: Any = None
        self._backend: str = "<not-loaded>"
        self._load_error: Optional[Exception] = None
        self._lock = threading.Lock()

    # ------------------------- 加载 -------------------------
    def ensure_loaded(self) -> None:
        with self._lock:
            if self._engine is not None:
                return
            try:
                self._engine, self._backend = self._load_backend()
                logger.info("OCR backend ready: %s", self._backend)
            except OcrBackendMissing:
                raise
            except Exception as exc:  # pragma: no cover
                self._load_error = exc
                raise OcrError(f"OCR 引擎加载失败: {exc}") from exc

    @property
    def backend(self) -> str:
        return self._backend

    def _load_backend(self) -> Tuple[Any, str]:
        # 1) 优先 rapidocr（v2/v3，内置轻量 PP-OCR 模型，随包分发无需联网）
        try:
            from rapidocr import RapidOCR

            # 随程序分发的离线模型优先：命中则完全不联网下载
            params: Dict[str, Any] = {}
            if os.path.isdir(_OCR_MODELS_DIR) and any(
                n.endswith(".onnx") for n in os.listdir(_OCR_MODELS_DIR)
            ):
                params["Global.model_root_dir"] = _OCR_MODELS_DIR
            params["EngineConfig.onnxruntime.intra_op_num_threads"] = _OCR_THREADS
            engine = RapidOCR(params=params) if params else RapidOCR()
            return engine, f"rapidocr({self._detect_model_version()})"
        except ImportError:
            pass
        except Exception as e:  # noqa: BLE001
            logger.warning("rapidocr(v2/3) 初始化失败，回退 v1: %s", e)
        # 2) 回退 rapidocr_onnxruntime（v1）
        try:
            from rapidocr_onnxruntime import RapidOCR

            return RapidOCR(), "rapidocr-v1(onnxruntime)"
        except Exception as e:  # noqa: BLE001
            logger.debug("rapidocr v1 不可用: %s", e)
            raise OcrBackendMissing() from e

    @staticmethod
    def _detect_model_version() -> str:
        """从 rapidocr 包内模型文件名推断版本，如 PP-OCRv6 / PP-OCRv5 / PP-OCRv4。"""
        try:
            import glob
            import rapidocr

            model_dir = os.path.join(os.path.dirname(rapidocr.__file__), "models")
            for pat in ("PP-OCR*det*.onnx", "ch_PP-OCR*det*.onnx", "*_det*.onnx"):
                hits = glob.glob(os.path.join(model_dir, pat))
                if hits:
                    name = os.path.basename(hits[0])
                    for ver in ("PP-OCRv6", "PP-OCRv5", "PP-OCRv4", "PP-OCRv3", "PP-OCRv2"):
                        if ver in name:
                            return ver
                    return "PP-OCR"
        except Exception:  # noqa: BLE001
            pass
        return "PP-OCR"

    # ------------------------- 图片读取/预处理 -------------------------
    @staticmethod
    def decode(image: Union[str, bytes, np.ndarray]) -> np.ndarray:
        """接受文件路径 / 原始字节 / ndarray，统一返回 BGR 三通道图。"""
        if isinstance(image, np.ndarray):
            img = image
        else:
            data = image
            if isinstance(image, str):
                if not os.path.exists(image):
                    raise OcrInputError(f"文件不存在: {image}")
                with open(image, "rb") as f:
                    data = f.read()
            if not data:
                raise OcrInputError("图片数据为空")
            arr = np.frombuffer(data, dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if img is None:
                raise OcrInputError("图片解码失败：格式不支持或文件损坏")
        if img.ndim == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        elif img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
        return img

    def preprocess(self, img: np.ndarray, cfg: OcrConfig) -> Tuple[np.ndarray, Dict[str, Any]]:
        """尺寸规整：限制最长边与总像素，避免超大图拖垮推理耗时。"""
        h, w = img.shape[:2]
        scale = 1.0
        notes: List[str] = []
        if max(h, w) > cfg.max_image_side:
            scale = cfg.max_image_side / float(max(h, w))
        if (w * scale) * (h * scale) > cfg.max_megapixels * 1e6:
            scale = min(scale, math.sqrt(cfg.max_megapixels * 1e6 / float(w * h)))
        info = {"width": w, "height": h, "scale": round(scale, 4), "notes": notes}
        if scale < 1.0:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            notes.append(f"resized to {img.shape[1]}x{img.shape[0]}")
        return img, info

    def build_variants(self, img: np.ndarray, cfg: OcrConfig) -> List[Tuple[str, np.ndarray]]:
        """艺术字/花体字增强变体：二值化（Otsu/自适应）、反色、CLAHE、锐化。"""
        variants: List[Tuple[str, np.ndarray]] = []

        def add(name: str, im: np.ndarray) -> None:
            if len(variants) < max(1, cfg.max_variants):
                variants.append((name, im))

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        add("bin-otsu", otsu)
        adapt = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
        )
        add("bin-adaptive", adapt)
        # 白底黑字：大面积深色背景时反色（白字变黑字）更利于识别
        if float((gray < 70).mean()) > 0.55:
            add("bin-otsu-invert", 255 - otsu)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
        add("clahe", clahe)
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
        add("sharpen", cv2.filter2D(img, -1, kernel))
        return variants

    # ------------------------- 推理适配（rapidocr v1 / v2+） -------------------------
    def _infer(
        self, img: np.ndarray, min_conf: float
    ) -> Tuple[List[TextLine], Dict[str, float], Optional[List[Dict[str, Any]]]]:
        self.ensure_loaded()
        t0 = time.perf_counter()
        if self._backend.startswith("rapidocr-v1"):
            out, elapse = self._engine(img)
            lines, layout = self._parse_v1(out)
        else:
            out = self._engine(img)
            lines, layout = self._parse_v2(out)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        lines = [ln for ln in lines if ln.score >= min_conf and ln.text.strip()]
        return lines, {"elapsed_ms": round(elapsed_ms, 1)}, layout

    @staticmethod
    def _parse_v1(result: List[Any]) -> Tuple[List[TextLine], None]:
        lines: List[TextLine] = []
        for item in result or []:
            try:
                box = np.asarray(item[0], dtype=np.float32)
                lines.append(
                    TextLine(
                        text=str(item[1]),
                        score=float(item[2]),
                        bbox=box.tolist(),
                        source="rapidocr-v1",
                    )
                )
            except Exception:  # noqa: BLE001
                continue
        return lines, None

    @staticmethod
    def _parse_v2(out: Any) -> Tuple[List[TextLine], Optional[List[Dict[str, Any]]]]:
        # 兼容 v1 风格返回 (result, elapse)
        if isinstance(out, (tuple, list)) and len(out) == 2 and isinstance(out[0], list):
            return OcrEngine._parse_v1(out[0])

        # 个别版本直接返回 JSON 化的 [{...txt..., ...box..., ...score...}] 条目
        if isinstance(out, (list, tuple)):
            if not out:
                return [], None
            if all(isinstance(x, dict) for x in out):
                lines: List[TextLine] = []
                for ent in out:
                    try:
                        box = ent.get("box") or ent.get("bbox") or ent.get("polygon")
                        if box is None:
                            continue
                        txt = ent.get("txt") or ent.get("text") or ""
                        lines.append(
                            TextLine(
                                text=str(txt),
                                score=float(ent.get("score") or 0.0),
                                bbox=np.asarray(box, dtype=np.float32).tolist(),
                                source="rapidocr-json",
                            )
                        )
                    except Exception:  # noqa: BLE001
                        continue
                return lines, None

        # 标准 RapidOCROutput（rapidocr v2/v3）：对象含 boxes/txts/scores 字段
        obj = None if isinstance(out, (list, tuple, str)) else out
        boxes = None
        if obj is not None:
            for attr in ("boxes", "det_boxes"):
                v = getattr(obj, attr, None)
                if v is not None:
                    boxes = v
                    break

        # 空结果（未检出任何文本）属正常：rapidocr 3.x 会返回 boxes=None 的空对象，
        # 直接当作“无识别结果”处理，而不是抛异常导致整张图失败。
        if obj is not None and boxes is None:
            logger.info("rapidocr 未检出文本（输出对象类型=%s）", type(obj).__name__)
            return [], None

        if boxes is None:
            raise OcrError(
                f"rapidocr 返回结果无法解析：类型={type(out).__name__}，"
                f"内容预览={str(out)[:80]}（请检查 rapidocr 版本兼容性）"
            )

        txts = list(getattr(obj, "txts", None) or [])
        scores = list(getattr(obj, "scores", None) or [])
        lines: List[TextLine] = []
        for i, box in enumerate(boxes):
            try:
                txt = str(txts[i]) if i < len(txts) else ""
                score = float(scores[i]) if i < len(scores) else 0.0
                bbox = np.asarray(box, dtype=np.float32).tolist()
                lines.append(TextLine(text=txt, score=score, bbox=bbox, source="rapidocr-v2"))
            except Exception:  # noqa: BLE001
                continue
        layout = None
        for attr in ("layout", "layouts", "layout_result"):
            v = getattr(obj, attr, None)
            if v is not None:
                layout = OcrEngine._norm_layout(v)
                break
        return lines, layout

    @staticmethod
    def _norm_layout(layout: Any) -> Optional[List[Dict[str, Any]]]:
        # 每种条目形式：(box, label) / (box, label, score) / dict
        out: List[Dict[str, Any]] = []
        for ent in layout or []:
            try:
                if isinstance(ent, dict):
                    out.append(
                        {
                            "box": ent.get("box") or ent.get("bbox") or ent.get("polygon"),
                            "type": str(ent.get("label") or ent.get("type") or "text").lower(),
                            "score": float(ent.get("score", 1.0) or 1.0),
                        }
                    )
                elif isinstance(ent, (list, tuple)) and len(ent) >= 2:
                    out.append(
                        {
                            "box": ent[0],
                            "type": str(ent[1]).lower(),
                            "score": float(ent[2]) if len(ent) > 2 else 1.0,
                        }
                    )
            except Exception:  # noqa: BLE001
                continue
        return out or None

    # ------------------------- 主流程 -------------------------
    def _need_enhance(self, img: np.ndarray, lines: List[TextLine]) -> bool:
        """启发式判断是否值得跑增强变体（减少无谓的推理耗时）。"""
        if not lines:
            return True
        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        dark_ratio = float((gray < 80).mean())
        if dark_ratio < 0.005 or dark_ratio > 0.985:
            return True  # 近乎纯黑/纯白背景，直接拍很难识别
        if len(lines) <= 1:
            return True
        text_area = sum(max(1.0, ln.width() * ln.height()) for ln in lines)
        if text_area / float(w * h) < 0.008:
            return True  # 检出极少，疑似艺术字漏检
        return False

    def _apply_layout_regions(
        self, blocks: List[TextBlock], layout: Optional[List[Dict[str, Any]]]
    ) -> None:
        if not layout or not blocks:
            return
        for bk in blocks:
            cx, cy = bk.xyxy[0] / 2 + bk.xyxy[2] / 2, bk.xyxy[1] / 2 + bk.xyxy[3] / 2
            for region in layout:
                try:
                    poly = np.asarray(region["box"], dtype=np.float32)
                    if cv2.pointPolygonTest(poly, (cx, cy), False) >= 0:
                        bk.area_type = region.get("type", "text")
                        bk.type = region.get("type", "text")
                        break
                except Exception:  # noqa: BLE001
                    continue

    def run(
        self,
        image: Union[str, bytes, np.ndarray],
        config: Optional[OcrConfig] = None,
        progress: Optional[ProgressReport] = None,
    ) -> Dict[str, Any]:
        cfg = config or self.config

        def rep(percent: int, stage: str, msg: str = "") -> None:
            if progress is not None:
                try:
                    progress(int(percent), stage, msg)
                except Exception:  # noqa: BLE001
                    pass

        total_t0 = time.perf_counter()

        rep(2, "decode", "解码图片…")
        img = self.decode(image)
        img, img_info = self.preprocess(img, cfg)
        h, w = img.shape[:2]
        rep(8, "preprocess", f"预处理完成 {w}x{h}")

        # 1) 原图直接识别
        rep(12, "detect", "原图检测与识别中…")
        direct_lines, t_direct, layout_info = self._infer(img, cfg.min_confidence)
        rep(38, "detect", f"原图识别 {len(direct_lines)} 行")
        steps: Dict[str, float] = {"infer_direct_ms": t_direct["elapsed_ms"]}

        # 2) 艺术字/花体字增强策略
        merged: List[TextLine] = list(direct_lines)
        strategy = "direct"
        need_enhance = cfg.enhance_mode == "always" or (
            cfg.enhance_mode == "auto" and self._need_enhance(img, direct_lines)
        )
        variants: List[Tuple[str, np.ndarray]] = []
        if need_enhance and cfg.max_variants > 0:
            variants = self.build_variants(img, cfg)
            rep(42, "enhance", f"艺术字增强开始，变体数={len(variants)}")
            v_lines_all: List[TextLine] = []
            for vi, (vname, vimg) in enumerate(variants):
                rep(42 + int((80 - 46) * (vi + 1) / max(1, len(variants))),
                    "enhance", f"变体 {vname} 识别中…")
                v_lines, t_v, _ = self._infer(vimg, cfg.min_confidence)
                steps[f"infer_{vname.replace('-', '_')}_ms"] = t_v["elapsed_ms"]
                v_lines_all.extend(v_lines)
            rep(80, "enhance", "去重合并多策略结果…")
            merged = dedupe_lines(direct_lines + v_lines_all, iou_thr=cfg.merge_iou)
            strategy = f"direct+enhanced({len(variants)})"

        # 3) 版面分析（分块 + 阅读顺序）
        rep(84, "layout", "版面分块与阅读顺序…")
        if cfg.layout_mode != "off":
            blocks = group_into_blocks(merged, gap_factor=cfg.gap_factor, min_gap=cfg.min_gap)
        else:
            blocks = [
                TextBlock(index=i, lines=[ln])
                for i, ln in enumerate(sorted(merged, key=lambda l: (l.xyxy[1], l.xyxy[0])))
            ]
        blocks = compute_reading_order(blocks, read_mode=cfg.read_mode)
        if cfg.layout_mode == "auto":
            self._apply_layout_regions(blocks, layout_info)

        # 4) 组装 JSON 结构
        rep(90, "build", "组装 JSON 结果…")
        total_ms = (time.perf_counter() - total_t0) * 1000.0
        result = self.build_output(img, w, h, blocks, steps, strategy, total_ms)
        rep(100, "done", "完成")
        return result

    def build_output(
        self,
        img: np.ndarray,
        w: int,
        h: int,
        blocks: List[TextBlock],
        steps: Dict[str, float],
        strategy: str,
        total_ms: float,
    ) -> Dict[str, Any]:
        def bbox_px(bounds: Tuple[float, float, float, float]) -> List[int]:
            return [int(round(v)) for v in bounds]

        blocks_json: List[Dict[str, Any]] = []
        for bk in blocks:
            b = bk.xyxy
            blocks_json.append(
                {
                    "index": bk.index,
                    "type": bk.area_type,
                    "bbox": bbox_px(b),
                    "confidence": round(bk.avg_score(), 4),
                    "text": bk.text(),
                    "lines": [
                        {
                            "text": ln.text,
                            "confidence": round(ln.score, 4),
                            "source": ln.source,
                            "bbox": [[round(px, 1), round(py, 1)] for px, py in ln.bbox],
                        }
                        for ln in bk.lines
                    ],
                }
            )
        return {
            "image": {"width": w, "height": h},
            "strategy": strategy,
            "text": join_text(blocks),
            "blocks": blocks_json,
            "stats": {
                "elapsed_ms": round(total_ms, 1),
                "steps_ms": {k: round(v, 1) for k, v in steps.items()},
                "n_lines": sum(len(bk.lines) for bk in blocks),
                "n_blocks": len(blocks),
                "backend": self._backend,
            },
        }
