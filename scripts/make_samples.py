from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "samples"


def find_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def card(filename: str, title: str, lines: list[str], accent: str = "#b00020") -> None:
    img = Image.new("RGB", (900, 580), "#f7f3ea")
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((40, 40, 860, 540), radius=24, fill="white", outline="#d8d0c0", width=3)
    draw.rounded_rectangle((40, 40, 860, 150), radius=24, fill=accent)
    draw.rectangle((40, 100, 860, 150), fill=accent)
    draw.text((76, 68), title, fill="white", font=find_font(46))
    y = 195
    for i, line in enumerate(lines):
        color = "#1a1a1a" if i else "#8a3a12"
        draw.text((78, y), line, fill=color, font=find_font(40 if i == 0 else 34))
        y += 82
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / filename)


def main() -> int:
    # 5 image-QA fixtures
    card("qa_price.png", "山茶花精华液", ["规格：30ml", "新品价：¥199"], "#8a3a12")
    card("qa_spec.png", "便携榨汁杯", ["容量：400ml", "功率：45W"], "#1a5fb4")
    card("qa_promo.png", "周末特惠", ["满 200 减 30", "活动至 12 月 20 日"], "#8a3a12")
    card("qa_receipt.png", "收银小票", ["山茶花精华液  ¥199", "便携榨汁杯    ¥169", "合计          ¥368"], "#333333")
    card("qa_unknown.png", "山茶花精华液", ["净含量：30ml"], "#1a5fb4")

    # 3 frame-stream fixtures (timeline 0s / 10s / 20s)
    card("stream_00.png", "直播画面 · 00s", ["山茶花精华液 30ml", "新品价：¥199"], "#8a3a12")
    card("stream_10.png", "直播画面 · 10s", ["限时优惠：买一送一", "到手价：¥199"], "#b00020")
    card("stream_20.png", "直播画面 · 20s", ["扫码领券", "满 200 减 30"], "#1a5fb4")

    print(f"Wrote 8 sample images to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())