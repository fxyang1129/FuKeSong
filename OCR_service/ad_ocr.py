#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ad_ocr.py — 广告图片 OCR 后端服务（PaddleOCR + PPStructure 版面分析）

功能特性
========
1) PPStructure / PPStructureV3 版面分析：
   自动区分 标题 / 正文 / 表格 / 图片 等区域，适合排版复杂的广告图；
   纯文字广告可用 --mode text 退回纯文本识别，速度更快。
2) 艺术字 / 花体字预处理：
   提供 otsu / adaptive / fixed 二值化；--preprocess auto 时，若默认结果
   行数过少或置信度过低，会自动用二值化图重新识别并择优输出。
3) 批量并发：
   基于 ThreadPoolExecutor 多线程，每线程独立 OCR 引擎（推理线程安全），
   通过 --workers 控制并发数；tqdm 进度条（未安装时自动降级为文本进度）。
4) 健壮性：
   单图失败不中断整体任务；错误写入 JSON 的 errors 字段；损坏图片、
   模型未下载等情况均有明确报错文案。
5) 中文路径自动规避：
   Windows 用户名含中文时，paddle 模型加载会失败。脚本启动时会自动把
   PADDLE_PDX_CACHE_HOME 指到纯英文目录（优先复用已有 cache），无感规避。
5) 前端友好：
   AdOcrService 提供 recognize_image / recognize_batch 两个方法，返回
   可直接 json.dumps 的 dict；命令行仅是薄封装，便于后续嵌入 FastAPI 等。

命令示例
========
    python ad_ocr.py --input images/demo.jpg --output out/demo.json
    python ad_ocr.py --input images/ --output out/result.json --workers 4
    python ad_ocr.py --input images/ --preprocess adaptive    # 艺术字多
    python ad_ocr.py --input images/ --mode text             # 只要文字
    python ad_ocr.py --input images/ --device cuda          # 需 paddlepaddle-gpu

Python 集成示例（前端后端调用）
==============================
    from ad_ocr import AdOcrService, OcrConfig

    cfg = OcrConfig(mode="structure", preprocess="auto", device="cpu", workers=4)
    svc = AdOcrService(cfg)

    one = svc.recognize_image("uploads/ad0321.png")       # -> dict
    batch = svc.recognize_batch(["a.png", "b.jpg"])        # -> dict

输出 JSON 单图字段（results[] 内）
==================================
    {
      "file": "uploads/a.png",
      "name": "a.png",
      "success": true,
      "width": 800, "height": 1200,
      "engine": "PPStructureV3",
      "mode": "structure",
      "preprocess": "otsu",
      "blocks": [
        {"type": "text", "bbox": [x1,y1,x2,y2], "text": "xx", "confidence": 0.98},
        {"type": "table", "bbox": [...], "text": "A | B", "confidence": null,
         "html": "<table>...</table>"}
      ],
      "text": "整图全部文字（块与块之间换行）",
      "line_count": 42,
      "mean_confidence": 0.93,
      "elapsed_ms": 812
    }
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import logging
import os
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import numpy as np
    import cv2
    HAVE_CV = True
except ImportError:          # 便于在缺依赖时仍能查看 --help
    HAVE_CV = False

try:
    from tqdm.auto import tqdm as _tqdm
    HAVE_TQDM = True
except ImportError:
    HAVE_TQDM = False

logger = logging.getLogger("ad_ocr")
logger = logging.getLogger("ad_ocr")


def _is_ascii_path(path: str) -> bool:
    """路径是否全部为 ASCII 字符（用于规避中文用户名导致的 paddle 报错）。"""
    try:
        return all(ord(ch) < 128 for ch in path)
    except Exception:
        return False


def _ensure_paddle_cache_dir() -> Optional[str]:
    """确保 Paddle 模型缓存目录位于纯 ASCII 路径。

    背景：Windows 用户名/主目录含中文（如 C:/Users/中文用户名）时，
    paddle/paddlex 的模型下载、加载、JIT 编译会报 DLL 加载失败或
    JSON 解析错误。把 PADDLE_PDX_CACHE_HOME 指到纯英文目录即可解决。

    优先级：
      1. 用户已显式设置且为纯 ASCII 的环境变量，保持不变
      2. 已存在的 paddle_model_cache（D:/E: 盘优先，可复用已下载模型）
      3. C:/Users/Public/paddle_model_cache（公共目录，ASCII 且可写）
    """
    if os.environ.get("PADDLE_PDX_CACHE_HOME"):
        return None  # 用户已自行配置，不干预

    home = str(Path.home())
    if _is_ascii_path(home):
        return None  # 用户目录本就是英文，无此坑

    candidates = []
    for letter in ("D", "E", "C"):
        p = Path(f"{letter}:\paddle_model_cache")
        if p.is_dir():
            candidates.insert(0, p)      # 已存在的缓存优先复用
    pub = os.environ.get("PUBLIC")
    if pub:
        candidates.append(Path(pub) / "paddle_model_cache")

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return str(candidate)
        except OSError:
            continue
    return None


_auto_cache_dir = _ensure_paddle_cache_dir()
if _auto_cache_dir:
    os.environ["PADDLE_PDX_CACHE_HOME"] = _auto_cache_dir
    logger.warning(
        "已检测到 Windows 用户路径含中文，模型缓存自动指定到英文目录: %s"
        "（如需自定义请设置环境变量 PADDLE_PDX_CACHE_HOME）",
        _auto_cache_dir,
    )


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


# ==========================================================================
# 配置
# ==========================================================================
@dataclass
class OcrConfig:
    """后端可配置项；与命令行参数一一对应，前端可用 dict 直接构造。"""

    mode: str = "structure"       # structure = PPStructure 版面 | text = 纯文本
    lang: str = "ch"             # ch = 中文+英文
    model_level: str = "server"  # server=精度优先 | mobile=PP-OCRv5 mobile 轻量档
    preprocess: str = "auto"     # none / otsu / adaptive / fixed / auto
    device: str = "cpu"          # cpu / cuda
    workers: int = 0             # 并发线程数，0 = 自动
    sort_blocks: bool = True     # 按(上->下, 左->右)输出
    min_confidence: float = 0.0  # 过滤低于该值的文本行

    def __post_init__(self) -> None:
        m = self.mode.strip().lower()
        if m not in ("structure", "text"):
            raise ValueError("mode 仅支持 structure / text")
        self.mode = m

        p = self.preprocess.strip().lower()
        if p not in ("none", "otsu", "adaptive", "fixed", "auto"):
            raise ValueError("preprocess 仅支持 none / otsu / adaptive / fixed / auto")
        self.preprocess = p

        ml = self.model_level.strip().lower()
        if ml not in ("server", "mobile"):
            raise ValueError("model_level 仅支持 server / mobile")
        self.model_level = ml

        if self.device not in ("cpu", "cuda", "gpu"):
            raise ValueError("device 仅支持 cpu / cuda")
        if self.device == "gpu":
            self.device = "cuda"

        if self.workers < 0:
            raise ValueError("workers 必须 >= 0")
        if self.workers == 0:
            cpu = os.cpu_count() or 4
            # structure 模式每个线程要加载整套 PPStructure 模型(约 15 个)，
            # 内存与初始化时间都很大，默认单线程；text 模式才用 4 并发
            if self.mode == "structure":
                self.workers = 1
            else:
                self.workers = min(4, cpu) if cpu > 0 else 4

    @classmethod
    def from_args(cls, ns: argparse.Namespace) -> "OcrConfig":
        return cls(
            mode=ns.mode,
            lang=ns.lang,
            model_level=getattr(ns, "model_level", "server"),
            preprocess=ns.preprocess,
            device=ns.device,
            workers=ns.workers,
            sort_blocks=not getattr(ns, "no_sort", False),
            min_confidence=getattr(ns, "min_confidence", 0.0),
        )


# ==========================================================================
# 工具函数
# ==========================================================================
def setup_logging(verbose: bool = False) -> None:
    """压掉 PaddleOCR/Paddle 的 INFO 噪音，避免污染日志管道。"""
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("paddleocr", "ppstructure", "paddle", "ppdet", "paddlehub",
                  "urllib3", "PIL", "filelock", "torch"):
        logging.getLogger(noisy).setLevel(level)


def imread_unicode(path: str) -> Any:
    """按字节流读取图片，兼容中文路径 / 空格路径。"""
    if not HAVE_CV:
        raise RuntimeError("缺少 opencv-python，请先按 requirements.txt 安装依赖")
    raw = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"无法解码图片，文件可能已损坏: {path}")
    return img


def binarize(img: Any, method: str) -> Any:
    """将彩色图二值化（黑字白底），专为艺术字/花体字/渐变背景设计。

    - otsu    : 全局 Otsu，并融合"亮暗通道差分"以突出彩色艺术字
    - adaptive: 高斯自适应阈值，适合光照不均/渐变底上的花体字
    - fixed   : 固定阈值 127
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    if method == "adaptive":
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 25, 5,
        )
    elif method == "fixed":
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
    else:  # otsu
        if img.ndim == 3 and img.shape[2] == 3:
            b, g, r = cv2.split(img)
            dark = cv2.min(cv2.min(b, g), r)
            bright = cv2.max(cv2.max(b, g), r)
            chroma = cv2.subtract(bright, dark)      # 彩色度近似
            gray = cv2.addWeighted(gray, 0.7, chroma, 0.9, 0)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # 统一为"黑字白底"，更贴近 PP-OCR 训练分布
    if float(np.mean(binary)) < 127.0:
        binary = 255 - binary
    # 开运算去孤立噪点（艺术字边缘常见）
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
    return binary


def collect_image_files(input_path: str, recursive: bool = True) -> List[str]:
    """收集待识别文件：输入可为单文件或目录（递归）。"""
    p = Path(input_path)
    if p.is_file():
        if p.suffix.lower() not in IMAGE_EXTS:
            logger.warning("文件扩展名不在白名单 %s 中，仍将尝试识别: %s",
                           sorted(IMAGE_EXTS), p)
        return [str(p)]
    if not p.is_dir():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")

    files = []
    iterator = p.rglob("*") if recursive else p.glob("*")
    for f in iterator:
        if f.is_file() and f.suffix.lower() in IMAGE_EXTS:
            files.append(str(f))
    files.sort()
    if not files:
        raise FileNotFoundError(f"目录中未找到图片文件: {input_path}")
    return files


def _reading_order_key(block: Dict[str, Any]) -> Tuple[int, float]:
    """按纵坐标先聚类行、再按横坐标排序，近似阅读顺序。"""
    y = float(block.get("bbox", [0, 0, 0, 0])[1])
    x = float(block.get("bbox", [0, 0, 0, 0])[0])
    return (int(y // 20), x)


def _extract_html_text(html: str) -> str:
    """<table>...</table> 等 HTML 转纯文本（表格单元格以 | 分隔）。"""
    if not html:
        return ""
    html = re.sub(r"<(td|th)[^>]*>", " | ", html, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s*\|\s*", " | ", text)
    return re.sub(r"\s+", " ", text).strip(" |").strip()

# ==========================================================================
# 引擎管理：每线程独立实例（关键并发设计）
# ==========================================================================
class ThreadLocalEngine:
    """每个工作线程惰性创建自己的 PaddleOCR/PPStructure 实例。

    Paddle 推理过程会释放 GIL，且各实例互不共享状态，
    因此在 ThreadPoolExecutor 中每线程一个引擎是安全的并发方案。
    代价是内存随 workers 线性增长，故 workers 默认取 4。
    """

    def __init__(self, cfg: OcrConfig, shared: bool = False):
        self.cfg = cfg
        self.shared = shared            # True=所有请求共用同一引擎(API 场景)
        self._local = threading.local()
        self._shared_lock = threading.Lock()
        self._shared_engine: Any = None
        self.paddle_version: Optional[str] = None
        self.engine_name: str = "unknown"

    def get(self) -> Any:
        if self.shared:
            if self._shared_engine is None:
                with self._shared_lock:
                    if self._shared_engine is None:
                        self._shared_engine = self._create()
            return self._shared_engine
        eng = getattr(self._local, "engine", None)
        if eng is None:
            eng = self._create()
            self._local.engine = eng
        return eng

    def _ocr_model_kwargs(self) -> dict:
        """按 model_level 选择 OCR 检测/识别模型（None=用库默认）。"""
        if self.cfg.model_level == "mobile":
            return {
                "text_detection_model_name": "PP-OCRv5_mobile_det",
                "text_recognition_model_name": "PP-OCRv5_mobile_rec",
            }
        return {}

    def _create(self) -> Any:
        try:
            import paddleocr
        except ImportError as exc:
            raise RuntimeError(
                "未安装 paddleocr，请先执行: pip install paddleocr paddlepaddle"
            ) from exc
        self.paddle_version = str(getattr(paddleocr, "__version__", "?"))

        if self.cfg.mode == "structure":
            return self._create_structure_engine()
        return self._create_text_engine()

    # ---- 版面分析（PPStructure） ----
    def _create_structure_engine(self) -> Any:
        try:
            from paddleocr import PPStructureV3
        except ImportError:
            PPStructureV3 = None

        if PPStructureV3 is not None:
            kwargs = dict(
                lang=self.cfg.lang,
                device=self.cfg.device,
                # 广告图一般为正向拍摄/设计稿，关闭文档矫正可显著提速
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
            kwargs.update(self._ocr_model_kwargs())   # mobile 档换轻量 OCR 模型
            try:
                eng = PPStructureV3(**kwargs)
                self.engine_name = "PPStructureV3"
                return eng
            except TypeError:
                # 旧版本 3.x 参数差异时回退为最简构造
                eng = PPStructureV3(lang=self.cfg.lang, device=self.cfg.device)
                self.engine_name = "PPStructureV3"
                return eng
            except Exception as exc:
                raise RuntimeError(
                    "PPStructureV3 初始化失败（首次运行会自动下载模型，请检查网络）: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc

        # PaddleOCR 2.x 的 PPStructure（尽力兼容）
        try:
            from paddleocr import PPStructure

            eng = PPStructure(lang=self.cfg.lang, use_gpu=(self.cfg.device == "cuda"))
            self.engine_name = "PPStructure(legacy-2.x)"
            return eng
        except Exception as exc:
            raise RuntimeError(
                "PPStructure 初始化失败（首次运行会自动下载模型，请检查网络）: "
                f"{exc!r}"
            ) from exc

    # ---- 纯文本识别（无版面） ----
    def _create_text_engine(self) -> Any:
        try:
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise RuntimeError("paddleocr 安装异常，请重装") from exc

        kwargs = dict(
            lang=self.cfg.lang,
            device=self.cfg.device,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        kwargs.update(self._ocr_model_kwargs())   # mobile 档：轻量 OCR 模型(PP-OCRv5)
        try:
            eng = PaddleOCR(**kwargs)
        except TypeError:
            eng = PaddleOCR(lang=self.cfg.lang, device=self.cfg.device)
        self.engine_name = "PaddleOCR"
        return eng


# ==========================================================================
# 识别结果解析
# ==========================================================================
def _block_to_dict(item: Any) -> Optional[Dict[str, Any]]:
    """把布局块统一成 dict。

    兼容两种形态：
      - dict（低版本 paddleocr 的 parsing_res_list 元素）
      - LayoutBlock 等对象（paddleocr 3.7+，含 label/bbox/content 属性，
        to_dict() 只给 content 不给 text，需手动映射）
    """
    d: Dict[str, Any] = {}
    if isinstance(item, dict):
        d = dict(item)
    elif hasattr(item, "to_dict"):
        try:
            converted = item.to_dict()
            if isinstance(converted, dict):
                d = dict(converted)
        except Exception:
            d = {}
    if not d:
        for key in ("label", "bbox", "text", "content", "score", "pred", "html"):
            if hasattr(item, key):
                value = getattr(item, key)
                if value is not None:
                    d[key] = value
    # LayoutBlock 只有 content 字段，映射成统一的 text 字段
    if "text" not in d and "content" in d:
        d["text"] = d["content"]
    return d or None


def _bbox_of(bbox: Any) -> Optional[List[float]]:
    """把各种形态的 bbox 归一化为 [x1, y1, x2, y2]（纯 Python 实现）。

    兼容：
      - numpy / paddle tensor（.tolist() 转列表）
      - [[x,y]*4] 四点多边形
      - [x1, y1, x2, y2] 或 [x, y, w, h]
    """
    if bbox is None:
        return None
    if hasattr(bbox, "tolist"):      # numpy ndarray / paddle tensor
        try:
            bbox = bbox.tolist()
        except Exception:
            return None
    if not isinstance(bbox, (list, tuple)):
        return None

    # 4 点多边形 [[x,y], [x,y], [x,y], [x,y]]
    if bbox and isinstance(bbox[0], (list, tuple)) and len(bbox[0]) == 2:
        xs = [float(p[0]) for p in bbox]
        ys = [float(p[1]) for p in bbox]
        return [min(xs), min(ys), max(xs), max(ys)]

    flat = [float(v) for v in bbox if isinstance(v, (int, float))] or []
    if len(flat) == 4:
        x1, y1, x2, y2 = flat
        if x1 > x2:
            x1, x2 = x2, x1
        if y1 > y2:
            y1, y2 = y2, y1
        return [x1, y1, x2, y2]
    if len(flat) >= 8:
        xs = flat[0::2]
        ys = flat[1::2]
        return [min(xs), min(ys), max(xs), max(ys)]
    return None


def _parse_structure_result(result: Any) -> List[Dict[str, Any]]:
    """解析 PPStructureV3（3.x）输出 -> blocks 列表。"""
    blocks: List[Dict[str, Any]] = []
    pages = list(result) if result is not None and not isinstance(result, dict) else []
    if isinstance(result, dict):
        pages = [result]

    for page in pages:
        parsing_list = page.get("parsing_res_list") or []
        for item in parsing_list:
            item = _block_to_dict(item)
            if not item:
                continue
            label = str(item.get("label") or "text")
            bbox = _bbox_of(item.get("bbox"))
            text = item.get("text")

            block: Dict[str, Any] = {
                "type": label,
                "bbox": bbox,
                "text": "",
                "confidence": None,
            }

            if text:
                block["text"] = str(text).strip()
                score = item.get("score")
                if score is not None:
                    block["confidence"] = float(score)

            # 表格：优先取变换后的 HTML，其次取单元格文本
            pred = item.get("pred")
            if isinstance(pred, dict):
                html = (pred.get("pred_html") or pred.get("html")
                        or pred.get("structure") or "")
                if html:
                    block["html"] = html
                if not block["text"]:
                    block["text"] = _extract_html_text(html)
                if not block["text"]:
                    cell_texts = [str(c.get("text") or c.get("cell_text") or "")
                                  for c in pred.get("cells", []) if isinstance(c, dict)]
                    block["text"] = " | ".join(t for t in cell_texts if t)

            if block["text"]:
                # 表格块的 content 通常是渲染后的 HTML，同样暴露给前端
                if label == "table" and "html" not in block:
                    block["html"] = block["text"]
                blocks.append(block)

    return blocks


def _parse_text_engine(result: Any) -> List[Dict[str, Any]]:
    """解析 PaddleOCR.plain-text 输出 -> blocks 列表。"""
    blocks: List[Dict[str, Any]] = []
    pages = list(result) if result is not None else []
    for page in pages:
        if isinstance(page, dict):
            texts = page.get("rec_texts") or []
            scores = page.get("rec_scores") or []
            polys = page.get("rec_polys") or []
            for text, score, poly in zip(texts, scores, polys):
                blocks.append({
                    "type": "text",
                    "bbox": _bbox_of(poly),
                    "text": str(text).strip(),
                    "confidence": float(score) if score is not None else None,
                })
    return blocks


def _parse_legacy_structure(result: Any) -> List[Dict[str, Any]]:
    """尽力解析 PaddleOCR 2.x PPStructure 输出（每页 list of {type,bbox,res}）。"""
    blocks: List[Dict[str, Any]] = []
    result = list(result) if not isinstance(result, (list, tuple)) else result
    for page in result:
        if not isinstance(page, dict):
            continue
        for block in page.get("parsing_res_list") or [page]:
            if not isinstance(block, dict):
                continue
            label = str(block.get("type") or "text")
            bbox = _bbox_of(block.get("bbox"))
            res = block.get("res") or {}
            texts = res.get("text") or []
            confs = res.get("confidence") or []
            if isinstance(texts, str):
                texts = [texts]
            for t, c in zip(texts, confs):
                blocks.append({
                    "type": label,
                    "bbox": bbox,
                    "text": str(t).strip(),
                    "confidence": float(c) if c is not None else None,
                })
    return blocks


class AdOcrService:
    """广告图片 OCR 后端服务。

    用法：
        svc = AdOcrService(OcrConfig(mode="structure", preprocess="auto"))
        result = svc.recognize_image("a.jpg")     # dict
        batch  = svc.recognize_batch([...])        # dict
    """

    def __init__(self, config: Optional[OcrConfig] = None,
                 shared_engine: bool = False, **kwargs: Any):
        self.config = config or OcrConfig()
        if kwargs:  # 支持 AdOcrService(mode="text", workers=2) 简写
            for key, value in kwargs.items():
                if key in self.config.__dataclass_fields__:
                    setattr(self.config, key, value)
            self.config.__post_init__()

        # shared_engine=True：全局仅一个引擎（API 场景），避免每线程重复
        # 加载整套模型导致内存爆炸 / 首请求超时
        self._engines = ThreadLocalEngine(self.config, shared=shared_engine)
        self._log_lock = threading.Lock()

    # ------------------------------------------------------------- 单图识别
    def recognize_image(
        self,
        image: Any,
        image_name: str = "image",
        preprocess: Optional[str] = None,
        min_confidence: Optional[float] = None,
        sort_blocks: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """识别一张图。

        image 参数二选一：
          - 本地路径 str/Path（内部统一按字节流读取，兼容中文路径）
          - numpy BGR 数组（前端上传文件解码后可直接传入）
        返回可直接 json.dumps 的 dict，字段见文件头 docstring。

        preprocess / min_confidence / sort_blocks 为“单次调用覆盖”参数，
        为空时使用 self.config 的默认值；它们只影响预处理/后处理策略，
        不会触发引擎（模型）重新加载，适合 API 按请求动态调参。
        """
        t0 = time.perf_counter()
        image_path = ""
        if isinstance(image, (str, os.PathLike)):
            image_path = os.fspath(image)
            img = imread_unicode(image_path)
            name = os.path.basename(image_path)
        else:
            if image is None:
                raise ValueError("输入图像为空（读取失败）")
            img = image
            name = image_name

        result = self._recognize_array(
            img,
            preprocess=preprocess,
            min_confidence=min_confidence,
            sort_blocks=sort_blocks,
        )
        return {
            "file": image_path,
            "name": name,
            "success": True,
            "width": int(img.shape[1]),
            "height": int(img.shape[0]),
            "engine": self._engines.engine_name,
            "paddle_version": self._engines.paddle_version,
            "mode": self.config.mode,
            "preprocess": result["preprocess"],
            "blocks": result["blocks"],
            "text": result["text"],
            "line_count": result["line_count"],
            "mean_confidence": result["mean_confidence"],
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }

    # ------------------------------------------------------------- 批量识别
    def recognize_batch(self, files: Sequence[str],
                        verbose_progress: bool = True) -> Dict[str, Any]:
        """多线程批量识别，结果按输入顺序排列；单图异常记入 errors，不中断。

        返回:
            {
              "total": n, "succeeded": m, "failed": k,
              "results": [...],     # 与输入一一对应（失败项含 error 字段）
              "errors": [{"file": ..., "error": ...}],
              "total_lines": ..., "avg_confidence": ...,
              "elapsed_ms": ...
            }
        """
        files = list(files)
        total = len(files)
        summary: Dict[str, Any] = {
            "total": total,
            "succeeded": 0,
            "failed": 0,
            "results": [None] * total,
            "errors": [],
            "elapsed_ms": 0,
        }
        if total == 0:
            return summary

        t0 = time.perf_counter()
        progress = self._make_progress(total) if verbose_progress else None

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=self.config.workers,
            thread_name_prefix="ad-ocr",
        ) as executor:
            future_map = {
                executor.submit(self._safe_recognize_file, path, idx): idx
                for idx, path in enumerate(files)
            }
            for future in concurrent.futures.as_completed(future_map):
                idx = future_map[future]
                item = future.result()
                summary["results"][idx] = item
                if item.get("success", False):
                    summary["succeeded"] += 1
                else:
                    summary["failed"] += 1
                    summary["errors"].append(
                        {"file": item.get("file"), "error": item.get("error")}
                    )
                if progress is not None:
                    progress.update(1)

        if progress is not None:
            progress.close()
        summary["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)

        ok_items = [r for r in summary["results"] if r and r.get("success")]
        if ok_items:
            confs = [r["mean_confidence"] for r in ok_items if r["mean_confidence"]]
            summary["total_lines"] = sum(r["line_count"] for r in ok_items)
            summary["avg_confidence"] = (
                round(sum(confs) / len(confs), 4) if confs else 0.0
            )
        return summary

    # ------------------------------------------------------------- 内部方法
    def _safe_recognize_file(self, path: str, idx: int) -> Dict[str, Any]:
        """单文件安全包装：任何异常转成 error 项，不影响其他任务。"""
        t0 = time.perf_counter()
        base: Dict[str, Any] = {
            "file": path,
            "name": os.path.basename(path),
            "success": False,
        }
        try:
            item = self.recognize_image(path)
            return item
        except Exception as exc:
            base["error"] = f"{type(exc).__name__}: {exc}"
            base["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
            logger.exception("识别失败 %s: %s", path, base["error"])
            return base

    def _recognize_array(
        self,
        img: Any,
        preprocess: Optional[str] = None,
        min_confidence: Optional[float] = None,
        sort_blocks: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """按 preprocess 策略识别单张 numpy 图。

        preprocess / min_confidence / sort_blocks 为空时回退到 self.config。
        """
        pre = self.config.preprocess if preprocess is None else preprocess
        if pre == "none":
            return self._run_one(img, "original", min_confidence, sort_blocks)
        if pre == "auto":
            # 启发式：先跑原图；结果弱（行数少/置信度低）再补做二值化并择优
            best = self._run_one(img, "original", min_confidence, sort_blocks)
            if self._needs_preprocess(best):
                for label in ("otsu", "adaptive"):
                    bim = binarize(img, label)
                    cand = self._run_one(bim, label, min_confidence, sort_blocks)
                    if self._is_better(cand, best):
                        best = cand
            return best
        return self._run_one(binarize(img, pre), pre, min_confidence, sort_blocks)

    def _run_one(
        self,
        img: Any,
        preprocess_label: str,
        min_confidence: Optional[float] = None,
        sort_blocks: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """对单张图像执行一次完整识别流程，输出规范化结果。"""
        if img is not None and getattr(img, "ndim", 0) == 2:
            # binarize 输出为单通道，而 PPStructure/V3 期望三通道 BGR，
            # 不转换会导致内部 img.shape 解包报 ValueError
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        blocks = self._predict_blocks(img)
        blocks = [b for b in blocks if b.get("text") and b["text"].strip()]
        min_conf = (self.config.min_confidence if min_confidence is None
                    else min_confidence)
        if min_conf > 0:
            blocks = [b for b in blocks
                      if b.get("confidence") is None
                      or b["confidence"] >= min_conf]
        sort = self.config.sort_blocks if sort_blocks is None else sort_blocks
        if sort:
            blocks = sorted(blocks, key=_reading_order_key)

        confs = [b["confidence"] for b in blocks
                 if b.get("confidence") is not None]
        mean_conf = round(sum(confs) / len(confs), 4) if confs else 0.0
        return {
            "preprocess": preprocess_label,
            "blocks": blocks,
            "text": "\n".join(b["text"] for b in blocks),
            "line_count": len(blocks),
            "mean_confidence": mean_conf,
        }

    def _make_progress(self, total: int) -> Any:
        """构造进度条；优先 tqdm，缺依赖时退回简单文本计数。"""
        if HAVE_TQDM:
            return _tqdm(total=total, desc="OCR", unit="img",
                         unit_scale=True, dynamic_ncols=True)
        return _PlainProgress(total, self._log_lock)

    def _predict_blocks(self, img: Any) -> List[Dict[str, Any]]:
        """调用引擎预测，兼容 PaddleOCR 3.x / 2.x 结果形态。"""
        engine = self._engines.get()
        try:
            raw = engine.predict([img])
        except TypeError:
            raw = engine([img])   # 2.x PPStructure 支持直接调用

        if self._engines.engine_name.startswith("PPStructureV3"):
            return _parse_structure_result(raw)
        if self._engines.engine_name.startswith("PPStructure"):
            return _parse_legacy_structure(raw)
        return _parse_text_engine(raw)

    # ---------------- 启发式评分：判断是否需要二值化重试/择优 ----------------
    @staticmethod
    def _needs_preprocess(res: Dict[str, Any]) -> bool:
        """行数过少或置信度过低 -> 认为原图识别不佳，值得二值化重试。"""
        if res["line_count"] == 0:
            return True
        return res["line_count"] < 3 or res["mean_confidence"] < 0.55

    @staticmethod
    def _is_better(new: Dict[str, Any], old: Dict[str, Any]) -> bool:
        """择优：行数相差 2 以上取行数多者，否则取平均置信度高者。"""
        if new["line_count"] != old["line_count"]:
            if abs(new["line_count"] - old["line_count"]) > 2:
                return new["line_count"] > old["line_count"]
        return (new["mean_confidence"], new["line_count"]) > (
            old["mean_confidence"], old["line_count"])

    # ------------------------------------------------------------------ 便捷
    def to_json(self, payload: Dict[str, Any], pretty: bool = True) -> str:
        return json.dumps(payload, ensure_ascii=False, indent=2 if pretty else None)


class _PlainProgress:
    """无 tqdm 时的降级进度显示（线程安全）。"""

    def __init__(self, total: int, lock: threading.Lock):
        self.total = total
        self.done = 0
        self.lock = lock
        self.t0 = time.time()

    def update(self, n: int = 1) -> None:
        with self.lock:
            self.done += n
            pct = self.done * 100.0 / self.total
            cost = time.time() - self.t0
            eta = cost / self.done * (self.total - self.done) if self.done else 0
            sys.stdout.write(
                f"\r[OCR {self.done}/{self.total}] {pct:5.1f}%  "
                f"已用 {cost:.1f}s 剩余约 {eta:.1f}s   ")
            sys.stdout.flush()

    def close(self) -> None:
        sys.stdout.write("\n")
        sys.stdout.flush()


# ==========================================================================
# 命令行入口
# ==========================================================================
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ad_ocr.py",
        description="广告图片 OCR（PaddleOCR + PPStructure 版面分析）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python ad_ocr.py -i images/demo.jpg -o out/demo.json\n"
            "  python ad_ocr.py -i images/ -o out/result.json --workers 4\n"
            "  python ad_ocr.py -i images/ --preprocess adaptive    # 艺术字多\n"
            "  python ad_ocr.py -i images/ --mode text             # 只要文字\n"
        ),
    )
    parser.add_argument("--input", "-i", required=True,
                        help="图片文件或文件夹路径")
    parser.add_argument("--output", "-o", default="ocr_result.json",
                        help="结果 JSON 输出路径（默认 ocr_result.json）")
    parser.add_argument("--mode", choices=("structure", "text"),
                        default="structure",
                        help="structure=PPStructure 版面分析(默认)；text=纯文本识别")
    parser.add_argument("--preprocess", default="auto",
                        choices=("none", "otsu", "adaptive", "fixed", "auto"),
                        help="二值化预处理：none/otsu/adaptive/fixed；auto 为启发式自动(默认)")
    parser.add_argument("--lang", default="ch", help="识别语言，默认 ch（中文+英文）")
    parser.add_argument("--model-level", default="server",
                        choices=("server", "mobile"),
                        help="server=精度优先(默认)；mobile=PP-OCRv5 轻量模型，内存/耗时更小")
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"),
                        help="推理设备，默认 cpu；GPU 需安装 paddlepaddle-gpu")
    parser.add_argument("--workers", type=int, default=0,
                        help="并发线程数，默认自动(<=4)")
    parser.add_argument("--min-confidence", type=float, default=0.0,
                        help="过滤置信度低于该值的文本行")
    parser.add_argument("--no-sort", action="store_true",
                        help="不按阅读顺序排序输出块")
    parser.add_argument("--no-recursive", action="store_true",
                        help="只扫描目录第一层，不递归")
    parser.add_argument("--no-progress", action="store_true",
                        help="关闭进度条显示")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="输出调试日志")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    # Windows 控制台默认 GBK，统一改 UTF-8 输出，避免中文乱码
    if sys.platform == 'win32':
        for _stream_name in ('stdout', 'stderr'):
            try:
                getattr(sys, _stream_name).reconfigure(encoding='utf-8')
            except Exception:
                pass
    args = build_parser().parse_args(argv)
    setup_logging(args.verbose)

    try:
        config = OcrConfig.from_args(args)
    except ValueError as exc:
        logger.error("配置错误: %s", exc)
        return 2

    try:
        files = collect_image_files(args.input, recursive=not args.no_recursive)
    except FileNotFoundError as exc:
        logger.error("%s", exc)
        return 2

    payload: Dict[str, Any] = {
        "generator": "ad_ocr.py v1.1",
        "input": args.input,
        "config": {
            "mode": config.mode,
            "lang": config.lang,
            "model_level": config.model_level,
            "preprocess": config.preprocess,
            "device": config.device,
            "workers": config.workers,
            "sort_blocks": config.sort_blocks,
            "min_confidence": config.min_confidence,
        },
    }

    logger.info("共 %d 张图片，%s 引擎，%d 线程并发",
                len(files), config.mode, config.workers)
    try:
        service = AdOcrService(config)
    except Exception as exc:
        logger.error("OCR 引擎初始化失败（首次运行会下载模型，请检查网络）: %s", exc)
        return 1
    else:
        batch = service.recognize_batch(files, verbose_progress=not args.no_progress)

    payload.update(batch)

    out_path = Path(args.output)
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError as exc:
        logger.error("写入结果文件失败 %s: %s", out_path, exc)
        return 2

    print(f"\n完成：成功 {batch['succeeded']}/{batch['total']}，"
          f"失败 {batch['failed']}，总耗时 {batch['elapsed_ms'] / 1000:.1f}s")
    print(f"结果已写入: {out_path.resolve()}")
    if batch["failed"]:
        print("失败文件:")
        for err in batch["errors"]:
            print(f"  - {err['file']}: {err['error']}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
