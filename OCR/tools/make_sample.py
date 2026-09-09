# -*- coding: utf-8 -*-
"""生成用于自测的广告样例图（中英混合 / 艺术字 / 两栏 / 深色底）。

用法: python tools/make_sample.py [输出目录]
"""
from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = [
    r"C:\Windows\Fonts\msyh.ttc",      # 微软雅黑
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",    # 黑体
    r"C:\Windows\Fonts\msyhl.ttc",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [FONTS[1] if bold else FONTS[0], FONTS[2], FONTS[4], FONTS[5]]
    for path in candidates:
        if path and os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def gradient_bg(w: int, h: int, top=(255, 210, 90), bottom=(255, 120, 60)) -> Image.Image:
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / float(max(1, h - 1))
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=color)
    return img


def rotated_text(img: Image.Image, xy, text, font, fill, angle=0):
    """把一段文字旋转后贴到 img 上（模拟艺术字排版）。"""
    tmp = Image.new("RGBA", (img.size[0] * 2, img.size[1] * 2), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    td.text((img.size[0], img.size[1]), text, font=font, fill=fill)
    tmp = tmp.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(tmp, (int(xy[0]), int(xy[1])), tmp)


def _text(d, xy, text, font, fill, **kw):
    d.text(xy, text, font=font, fill=fill, **kw)


def sample1(out: str) -> None:
    W, H = 1200, 560
    img = gradient_bg(W, H)
    d = ImageDraw.Draw(img)
    f_title = load_font(88, bold=True)
    f_sub = load_font(40, bold=True)
    f_body = load_font(28)
    f_small = load_font(18)

    _text(d, (50, 30), "6.18 年中大促", f_title, (170, 0, 0), stroke_width=3,
          stroke_fill=(255, 255, 255))
    _text(d, (70, 150), "SUMMER SALE 50% OFF!", f_sub, (255, 255, 255),
          stroke_width=2, stroke_fill=(0, 0, 0))

    d.rectangle([60, 230, 760, 520], fill=(255, 255, 255), outline=(200, 40, 40), width=3)
    _text(d, (90, 250), "限时特惠", f_sub, (200, 40, 40))
    for i, it in enumerate(["爆款手机 直降 800 元",
                            "全场满 300 减 50",
                            "会员专享 9 折 + 双倍积分",
                            "包邮到家 无忧退换"]):
        _text(d, (90, 310 + i * 48), it, f_body, (40, 40, 40))

    d.rectangle([800, 250, 1140, 520], fill=(255, 250, 230), outline=(0, 90, 160), width=3)
    _text(d, (830, 260), "优惠券", f_body, (0, 90, 160))
    rotated_text(img, (870, 320), "立减 100 元", load_font(44, bold=True),
                 fill=(220, 30, 30), angle=-15)
    img.save(out, "PNG")


def sample2(out: str) -> None:
    """深色底 + 白字，测反色/二值化路径。"""
    W, H = 900, 640
    img = Image.new("RGB", (W, H), (18, 18, 26))
    d = ImageDraw.Draw(img)
    _text(d, (50, 60), "黑五狂欢 全场低至3折", load_font(70, bold=True), (245, 230, 130))
    _text(d, (50, 170), "BLACK FRIDAY MEGA SALE", load_font(30, bold=True), (255, 255, 255))
    for i, it in enumerate(["智能手表 · 降噪耳机 · 电竞键盘",
                            "每日整点限量秒杀",
                            "支持 7 天无理由退换"]):
        _text(d, (50, 260 + i * 50), "· " + it, load_font(28), (220, 220, 220))
    _text(d, (50, 470), "customer service: 400-123-4567", load_font(22), (160, 160, 160))
    img.save(out, "PNG")


def sample3(out: str) -> None:
    """双栏文案，验证版面分块与阅读顺序。"""
    W, H = 640, 520
    img = Image.new("RGB", (W, H), (250, 250, 252))
    d = ImageDraw.Draw(img)
    _text(d, (40, 30), "新品发布会", load_font(34, bold=True), (10, 10, 10))
    _text(d, (40, 90), "左栏：新品特性介绍、参数说明。", load_font(24), (30, 30, 30))
    _text(d, (40, 130), "价格：3999 元起", load_font(24), (30, 30, 30))
    _text(d, (40, 170), "预售时间 9 月 10 日。", load_font(24), (30, 30, 30))
    _text(d, (360, 90), "右栏：常见问题答疑", load_font(24), (30, 30, 30))
    _text(d, (360, 130), "FAQ 见官网页面", load_font(24), (30, 30, 30))
    _text(d, (360, 170), "客服电话 400-600-8000", load_font(24), (30, 30, 30))
    img.save(out, "PNG")


def main() -> int:
    default_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples"
    )
    out_dir = sys.argv[1] if len(sys.argv) > 1 else default_dir
    os.makedirs(out_dir, exist_ok=True)
    out1 = os.path.join(out_dir, "sample_ad_1.png")
    out2 = os.path.join(out_dir, "sample_ad_2.png")
    out3 = os.path.join(out_dir, "sample_ad_3.png")
    sample1(out1)
    sample2(out2)
    sample3(out3)
    print(out1)
    print(out2)
    print(out3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
