# -*- coding: utf-8 -*-
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).resolve().parent / "generated"
OUTPUT.mkdir(parents=True, exist_ok=True)


def convert(source: Path, target: Path) -> None:
    image = Image.open(source).convert("RGBA")
    side = max(image.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    square.resize((256, 256), Image.Resampling.LANCZOS).save(
        target,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


convert(ROOT / "LOGO-old.png", OUTPUT / "elder.ico")
convert(ROOT / "LOGO-fam.png", OUTPUT / "family.ico")
print(OUTPUT / "elder.ico")
print(OUTPUT / "family.ico")
