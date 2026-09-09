# -*- coding: utf-8 -*-
"""版面分析（纯算法，无第三方依赖）：文本行去重、分块、阅读顺序。

设计目标：
- 不依赖任何深度学习库，方便单测与移植；
- 采用“列检测 + 行分组 + 空隙合并”的启发式，CPU 开销可忽略（O(n*K)）。
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


@dataclass
class TextLine:
    """一条 OCR 识别出的文本行。"""

    idx: int = 0
    text: str = ""
    score: float = 1.0
    bbox: List[List[float]] = field(
        default_factory=lambda: [[0, 0], [0, 0], [0, 0], [0, 0]]
    )
    source: str = "direct"  # 来源策略：direct / bin-otsu / bin-adaptive / clahe / sharpen

    @property
    def xyxy(self) -> Tuple[float, float, float, float]:
        xs = [p[0] for p in self.bbox]
        ys = [p[1] for p in self.bbox]
        return (min(xs), min(ys), max(xs), max(ys))

    def width(self) -> float:
        x0, _, x1, _ = self.xyxy
        return max(0.0, x1 - x0)

    def height(self) -> float:
        _, y0, _, y1 = self.xyxy
        return max(0.0, y1 - y0)

    def center(self) -> Tuple[float, float]:
        x0, y0, x1, y1 = self.xyxy
        return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)


@dataclass
class TextBlock:
    """版面块：由若干文本行组成，整体作为一个排版单元。"""

    index: int = 0
    type: str = "text"       # 后端 layout 模型给出的区域类型（如 title/table）
    area_type: str = "text"  # 版面分类：text/title/table/figure/...，无模型时一律 text
    lines: List[TextLine] = field(default_factory=list)

    @property
    def xyxy(self) -> Tuple[float, float, float, float]:
        if not self.lines:
            return (0.0, 0.0, 0.0, 0.0)
        x0 = min(l.xyxy[0] for l in self.lines)
        y0 = min(l.xyxy[1] for l in self.lines)
        x1 = max(l.xyxy[2] for l in self.lines)
        y1 = max(l.xyxy[3] for l in self.lines)
        return (x0, y0, x1, y1)

    def width(self) -> float:
        x0, _, x1, _ = self.xyxy
        return max(0.0, x1 - x0)

    def height(self) -> float:
        _, y0, _, y1 = self.xyxy
        return max(0.0, y1 - y0)

    def text(self) -> str:
        return "\n".join(l.text for l in self.lines)

    def avg_score(self) -> float:
        if not self.lines:
            return 0.0
        return sum(l.score for l in self.lines) / len(self.lines)


def _box(a: Sequence, b: Sequence) -> Optional[Tuple[float, float, float, float]]:
    x0, y0, x1, y1 = a[0], a[1], a[2], a[3]
    x2, y2, x3, y3 = b[0], b[1], b[2], b[3]
    ix0, iy0 = max(x0, x2), max(y0, y2)
    ix1, iy1 = min(x1, x3), min(y1, y3)
    if ix1 <= ix0 or iy1 <= iy0:
        return None
    return (ix0, iy0, ix1, iy1)


def intersection_area(a_bounds: Sequence, b_bounds: Sequence) -> float:
    inter = _box(a_bounds, b_bounds)
    if inter is None:
        return 0.0
    return (inter[2] - inter[0]) * (inter[3] - inter[1])


def iou_box(a_bounds: Sequence, b_bounds: Sequence) -> float:
    """交并比（用于去重）。"""
    area_a = (a_bounds[2] - a_bounds[0]) * (a_bounds[3] - a_bounds[1])
    area_b = (b_bounds[2] - b_bounds[0]) * (b_bounds[3] - b_bounds[1])
    if area_a <= 0 or area_b <= 0:
        return 0.0
    inter = intersection_area(a_bounds, b_bounds)
    union = area_a + area_b - inter
    if union <= 0:
        return 0.0
    return inter / union


def overlap_min(a_bounds: Sequence, b_bounds: Sequence) -> float:
    """交集面积 / 较小面积（对“包含”情况更友好）。"""
    area_a = (a_bounds[2] - a_bounds[0]) * (a_bounds[3] - a_bounds[1])
    area_b = (b_bounds[2] - b_bounds[0]) * (b_bounds[3] - b_bounds[1])
    if area_a <= 0 or area_b <= 0:
        return 0.0
    inter = intersection_area(a_bounds, b_bounds)
    return inter / min(area_a, area_b)


def text_sim(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def dedupe_lines(
    lines: List[TextLine],
    iou_thr: float = 0.55,
    text_sim_thr: float = 0.5,
) -> List[TextLine]:
    """合并来自不同策略的重复文本行（如原图 + 二值化变体都识别出同一行）。

    规则：按 (置信度, 文本长度) 降序保留；与已保留行 IoU 高且文本相似
    度也高，则认为重复，丢弃得分较低的一个。
    """
    kept: List[TextLine] = []
    ordered = sorted(lines, key=lambda l: (l.score, len(l.text.strip())), reverse=True)
    for ln in ordered:
        dup = False
        for k in kept:
            if iou_box(ln.xyxy, k.xyxy) >= iou_thr and text_sim(ln.text, k.text) >= text_sim_thr:
                dup = True
                break
        if not dup:
            kept.append(ln)
    kept.sort(key=lambda l: (l.xyxy[1], l.xyxy[0]))
    for i, ln in enumerate(kept):
        ln.idx = i
    return kept


def group_into_blocks(
    lines: List[TextLine],
    gap_factor: float = 0.9,
    min_gap: float = 12.0,
    col_overlap: float = 0.30,
    neighbor_k: int = 12,
) -> List[TextBlock]:
    """把文本行聚合为版面块。

    思路：
    1. 按纵向从上到下排序（同 y 再按 x）；
    2. 只与最近 K 行比较（控制复杂度 O(n*K)），纵向空隙 <= 阈值且
       横向重叠较明显（或左对齐且略有重叠），视为同一段落/块；
    3. 借助并查集完成合并，最后按阅读顺序输出文本。
    """
    if not lines:
        return []
    lines = sorted(lines, key=lambda ln: (round(ln.xyxy[1], 1), ln.xyxy[0]))
    n = len(lines)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        a = lines[i]
        ax0, ay0, ax1, ay1 = a.xyxy
        aw = max(1e-6, ax1 - ax0)
        ah = max(1e-6, ay1 - ay0)
        for j in range(i + 1, min(n, i + neighbor_k + 1)):
            b = lines[j]
            bx0, by0, bx1, by1 = b.xyxy
            bw = bx1 - bx0
            bh = by1 - by0
            gap = by0 - ay1
            thr = max(min_gap, gap_factor * min(ah, bh))
            if gap > thr:
                break  # 之后的行只会更远
            if gap < -max(8.0, thr * 0.9):
                continue  # 大幅纵向重叠的行一般不是同一段落（防跨栏粘连）
            x_overlap = min(ax1, bx1) - max(ax0, bx0)
            if x_overlap <= 0:
                continue
            ratio = x_overlap / min(aw, bw)
            if ratio >= col_overlap:
                union(i, j)
                continue
            # 左对齐/居中排列、宽度差异较大（标题 vs 正文）也允许合并
            left_diff = abs(ax0 - bx0)
            if left_diff <= max(12.0, 0.35 * min(bw, aw)) and ratio >= 0.05:
                union(i, j)

    groups: Dict[int, List[int]] = {}
    for idx in range(n):
        groups.setdefault(find(idx), []).append(idx)

    blocks: List[TextBlock] = []
    for idxs in groups.values():
        idxs.sort(key=lambda k: (lines[k].xyxy[1], lines[k].xyxy[0]))
        blocks.append(TextBlock(index=0, lines=[lines[k] for k in idxs]))
    blocks.sort(key=lambda b: (b.xyxy[1], b.xyxy[0]))
    for i, b in enumerate(blocks):
        b.index = i
    return blocks


def _construct_rows(blocks: List[TextBlock]) -> List[List[TextBlock]]:
    """把竖直方向彼此重叠（同一水平带）的块归入同一行。"""
    rows: List[List[TextBlock]] = []
    bottoms: List[float] = []
    for b in sorted(blocks, key=lambda x: (x.xyxy[1], x.xyxy[0])):
        placed = False
        for ri, row in enumerate(rows):
            if b.xyxy[1] <= bottoms[ri] + 1.0:
                row.append(b)
                bottoms[ri] = max(bottoms[ri], b.xyxy[3])
                placed = True
                break
        if not placed:
            rows.append([b])
            bottoms.append(b.xyxy[3])
    rows.sort(key=lambda r: min(b.xyxy[1] for b in r))
    return rows


def detect_columns(blocks: List[TextBlock], gap_ratio: float = 0.5) -> List[List[TextBlock]]:
    """按水平空隙把块划分为若干列。"""
    if len(blocks) <= 1:
        return [list(blocks)]
    xs = sorted(blocks, key=lambda b: (b.xyxy[0], b.xyxy[1]))
    cols: List[List[TextBlock]] = [[xs[0]]]
    for b in xs[1:]:
        last = cols[-1][-1]
        gap = b.xyxy[0] - last.xyxy[2]
        thr = max(16.0, gap_ratio * min(b.height(), last.height()))
        if gap > thr:
            cols.append([b])
        else:
            cols[-1].append(b)
    return cols


def _is_column_layout(cols: List[List[TextBlock]], total: int) -> bool:
    """真正的多栏并排排版（至少两栏竖直范围有重叠）才使用列优先顺序。"""
    if len(cols) < 2:
        return False
    spans = []
    for col in cols:
        spans.append((min(b.xyxy[1] for b in col), max(b.xyxy[3] for b in col)))
    overlaps = 0
    for i in range(len(spans)):
        for j in range(i + 1, len(spans)):
            a0, a1 = spans[i]
            b0, b1 = spans[j]
            if min(a1, b1) - max(a0, b0) > 2.0:
                overlaps += 1
    return overlaps >= 1


def compute_reading_order(
    blocks: List[TextBlock],
    read_mode: str = "auto",  # auto / row / column
) -> List[TextBlock]:
    """计算阅读顺序。

    - row:    行优先（每行内从左到右）
    - column: 列优先（先左栏从上到下，再右栏……），适合中文/报纸排版
    - auto:   自动判断多栏并排则用列优先，否则用行优先
    """
    if len(blocks) <= 1:
        return list(blocks)
    mode = read_mode
    if mode == "auto":
        cols = detect_columns(blocks)
        mode = "column" if _is_column_layout(cols, len(blocks)) else "row"
    ordered: List[TextBlock] = []
    if mode == "column":
        cols = detect_columns(blocks)
        cols.sort(key=lambda c: min(b.xyxy[0] for b in c))
        for col in cols:
            ordered.extend(sorted(col, key=lambda b: (b.xyxy[1], b.xyxy[0])))
    else:
        for row in _construct_rows(blocks):
            ordered.extend(sorted(row, key=lambda b: (b.xyxy[0], b.xyxy[1])))
    for i, b in enumerate(ordered):
        b.index = i
    return ordered


def join_text(blocks: List[TextBlock]) -> str:
    """按阅读顺序拼接全文（块与块之间空一行）。"""
    return "\n\n".join(b.text() for b in blocks if b.text().strip())
