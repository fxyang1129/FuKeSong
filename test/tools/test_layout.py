# -*- coding: utf-8 -*-
"""版面分析算法单元测试（无第三方依赖，python -m unittest 即可运行）。"""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ocr_layout import (  # noqa: E402
    TextLine,
    compute_reading_order,
    dedupe_lines,
    group_into_blocks,
    join_text,
    text_sim,
)


def make_layout(idx, x0, y0, x1, y1, text="line", score=0.99, source="direct"):
    return TextLine(
        idx=idx, text=text, score=score, source=source,
        bbox=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
    )


class TestTextSim(unittest.TestCase):
    def test_similar(self):
        self.assertGreater(text_sim("爆款手机", "爆款手机"), 0.9)
        self.assertLess(text_sim("爆款手机", "home phone"), 0.5)


class TestDedupe(unittest.TestCase):
    def test_duplicate_same_box(self):
        a = make_layout(0, 0, 0, 100, 20, text="爆款手机", source="direct")
        b = make_layout(1, 0, 0, 100, 20, text="殄款手机", source="bin-otsu")
        merged = dedupe_lines([a, b])
        self.assertEqual(len(merged), 1)
        self.assertIn(merged[0].text, ("爆款手机", "殄款手机"))

    def test_distinct_lines_kept(self):
        a = make_layout(0, 0, 0, 100, 20, text="标题一")
        b = make_layout(1, 200, 0, 300, 20, text="标题二")
        merged = dedupe_lines([a, b])
        self.assertEqual(len(merged), 2)


class TestGroupBlocks(unittest.TestCase):
    def test_single_column_paragraph(self):
        lines = [
            make_layout(0, 50, 0, 350, 24, "第一行"),
            make_layout(1, 50, 34, 350, 58, "第二行"),
            make_layout(2, 50, 68, 350, 92, "第三行"),
            make_layout(3, 420, 130, 720, 160, "远隔区域"),
        ]
        blocks = group_into_blocks(lines)
        self.assertEqual(len(blocks), 2)
        col = [b for b in blocks if b.xyxy[2] < 400]
        self.assertEqual(len(col[0].lines), 3)

    def test_two_columns(self):
        col_a = [
            make_layout(0, 4, 0, 350, 60, "A1"),
            make_layout(1, 4, 70, 350, 130, "A2"),
        ]
        col_b = [
            make_layout(2, 420, 0, 760, 60, "B1"),
            make_layout(3, 420, 70, 760, 130, "B2"),
        ]
        blocks = group_into_blocks(col_a + col_b)
        self.assertEqual(len(blocks), 2)

    def test_empty(self):
        self.assertEqual(group_into_blocks([]), [])


class TestReadingOrder(unittest.TestCase):
    def test_row_mode(self):
        blocks = [
            make_block("A", 0, 0, 40, 20),
            make_block("B", 60, 0, 100, 20),
            make_block("C", 0, 40, 40, 60),
            make_block("D", 60, 40, 100, 60),
        ]
        ordered = compute_reading_order(blocks, read_mode="row")
        self.assertEqual(joined_texts(ordered), ["A", "B", "C", "D"])

    def test_column_mode(self):
        blocks = [
            make_block("A", 0, 0, 40, 20),
            make_block("B", 60, 0, 100, 20),
            make_block("C", 0, 40, 40, 60),
            make_block("D", 60, 40, 100, 60),
        ]
        ordered = compute_reading_order(blocks, read_mode="column")
        self.assertEqual(joined_texts(ordered), ["A", "C", "B", "D"])

    def test_auto_column_detected(self):
        blocks = [
            make_block("A", 0, 0, 40, 20),
            make_block("B", 60, 0, 100, 20),
            make_block("C", 0, 40, 40, 60),
            make_block("D", 60, 40, 100, 60),
        ]
        ordered = compute_reading_order(blocks, read_mode="auto")
        self.assertEqual(joined_texts(ordered), ["A", "C", "B", "D"])

    def test_join_text(self):
        blocks = [
            make_block("标题", 0, 0, 40, 20),
            make_block("正文一", 0, 40, 40, 60),
        ]
        joined = join_text(blocks)
        self.assertIn("标题", joined)
        self.assertIn("正文一", joined)


def make_block(txt, x0, y0, x1, y1):
    from ocr_layout import TextBlock

    return TextBlock(
        lines=[make_layout(0, x0, y0, x1, y1, text=txt)],
    )


def joined_texts(blocks):
    return [b.text() for b in blocks]


if __name__ == "__main__":
    unittest.main()
