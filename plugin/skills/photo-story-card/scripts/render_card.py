#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3:4 白底图文卡渲染器（确定性本地计算，供 photo-story-card skill 调用）

版式：
  · 照片等比缩放，绝不裁剪、绝不变形
  · 横版照片：铺满宽度（左右白边 2.4%），居中于上 2/3 区域；文案居中于画布高 69.5%
  · 竖版照片：尽量撑满（上边 2.5%、左右留白、底部 21.5% 画布高留白带放大文案）；文案居中于留白带
  · 文案为第一行水平居中；日期为第二行紧跟文案，右对齐到照片右缘
  · 输出 1500x2000 (3:4)

依赖：Python3 + Pillow（本环境预装）
用法：
  python3 render_card.py --photo a.jpg --caption "今天的风很甜" --date 2026-11-28 --out card.jpg
  python3 render_card.py --manifest jobs.json      # [{"photo":..,"caption":..,"date":..,"out":..}]
"""
import argparse
import json
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageOps
except ImportError:
    sys.exit("需要 Pillow：pip install Pillow")

# ---------- 字体 ----------
SERIF_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
BLACK = (34, 33, 32)

# ---------- 版式参数（占画布比例） ----------
MARGIN_RATIO = 0.024        # 横版：照片左右白边 / 画布宽
VERT_PAD_RATIO = 0.05       # 横版：照片在上 2/3 区域内的上下留白 / 区域高
CAP_CENTER_RATIO = 0.695    # 横版：文案中心线 / 画布高
DATE_GAP_RATIO = 0.042      # 文案 → 日期间距 / 画布高
P_TOP_RATIO = 0.025         # 竖版：顶部白边 / 画布高
P_BAND_RATIO = 0.215        # 竖版：底部文案留白带 / 画布高
P_MIN_SIDE_RATIO = 0.024    # 竖版：照片左右最小白边 / 画布宽


def pick_font():
    for p in SERIF_CANDIDATES:
        if os.path.exists(p):
            return p
    raise RuntimeError("未找到可用的中文字体，请安装 Noto CJK 或文泉驿字体")


def season_of(date_str):
    """按月份划分季节（用户参考图习惯：8 月标『夏』）"""
    month = int(date_str.split("-")[1])
    if 3 <= month <= 5:
        return "春"
    if 6 <= month <= 8:
        return "夏"
    if 9 <= month <= 11:
        return "秋"
    return "冬"


def build(photo_path, caption, date_str, out_path, size=(1500, 2000), flip_h=False):
    W, H = size
    s = W / 1500.0
    font_path = pick_font()
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    src = Image.open(photo_path).convert("RGB")
    if flip_h:
        src = ImageOps.mirror(src)          # 源图是镜像时用它纠正文字方向
    portrait = src.height > src.width

    # ---------- 文字度量 ----------
    cap_font = ImageFont.truetype(font_path, round(46 * s), index=0)
    b = tmp.textbbox((0, 0), caption, font=cap_font)
    cap_h = b[3] - b[1]

    date_text = f"{date_str}（{season_of(date_str)}）"
    date_font = ImageFont.truetype(font_path, round(34 * s), index=0)
    db = tmp.textbbox((0, 0), date_text, font=date_font)
    date_h = db[3] - db[1]
    gap2 = round(H * DATE_GAP_RATIO)            # 文案 → 日期

    # ---------- 照片：等比缩放 + 定位 ----------
    if portrait:
        top = round(H * P_TOP_RATIO)
        band = round(H * P_BAND_RATIO)          # 底部文案留白带
        ph = H - top - band
        pw = round(ph * src.width / src.height)
        max_w = W - 2 * round(W * P_MIN_SIDE_RATIO)
        if pw > max_w:
            pw = max_w
            ph = round(pw * src.height / src.width)
        px = (W - pw) // 2
        py = top
    else:
        upper_h = round(H * 2 / 3)
        margin_x = round(W * MARGIN_RATIO)
        pw = W - 2 * margin_x
        ph = round(pw * src.height / src.width)
        avail_h = round(upper_h * (1 - 2 * VERT_PAD_RATIO))
        if ph > avail_h:
            ph = avail_h
            pw = round(ph * src.width / src.height)
        px = (W - pw) // 2
        py = (upper_h - ph) // 2
    photo = src.resize((pw, ph), Image.LANCZOS)

    # ---------- 文案 / 日期位置 ----------
    photo_bottom = py + ph
    if portrait:
        band = H - photo_bottom
        block_h = cap_h + gap2 + date_h
        cap_center = photo_bottom + (band - block_h) / 2 + cap_h / 2
    else:
        cap_center = H * CAP_CENTER_RATIO
    cap_top = cap_center - cap_h / 2
    date_top = cap_top + cap_h + gap2

    # ---------- 绘制 ----------
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    canvas.paste(photo, (px, py))

    cap_x = (W - (b[2] - b[0])) // 2 - b[0]
    draw.text((cap_x, cap_top - b[1]), caption, font=cap_font, fill=BLACK)

    date_x = px + pw - (db[2] - db[0])          # 右对齐到照片右缘
    draw.text((date_x, date_top - db[1]), date_text, font=date_font, fill=BLACK)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    canvas.save(out_path, quality=95, subsampling=0)

    # ---------- 自检 ----------
    ink = ImageChops.difference(canvas, Image.new("RGB", (W, H), (255, 255, 255))).getbbox()
    src_ratio = src.width / src.height
    err = abs(pw / ph - src_ratio) / src_ratio * 100
    print(f"[ok] {out_path}")
    print(f"     {'竖版' if portrait else '横版'} | 画布 {W}x{H} | 照片 {pw}x{ph} @{px},{py} | "
          f"比例 {pw/ph:.4f} vs 原图 {src_ratio:.4f} 误差 {err:.3f}%"
          + (" | 已水平翻转" if flip_h else ""))
    print(f"     上留白 {ink[1]}px / 下留白 {H - ink[3]}px | 文案『{caption}』| 日期『{date_text}』右缘 x={px+pw}")
    if err > 0.5:
        print("     ⚠ 比例偏差超过 0.5%，请检查")
    return err


def main():
    ap = argparse.ArgumentParser(description="3:4 白底图文卡渲染器")
    ap.add_argument("--photo")
    ap.add_argument("--caption")
    ap.add_argument("--date", help="YYYY-MM-DD")
    ap.add_argument("--out")
    ap.add_argument("--size", default="1500x2000")
    ap.add_argument("--flip-h", action="store_true",
                    help="水平翻转照片（源图是镜像、字反了时用）")
    ap.add_argument("--manifest", help="JSON 数组：[{photo,caption,date,out}, ...]")
    a = ap.parse_args()

    if a.manifest:
        jobs = json.load(open(a.manifest, encoding="utf-8"))
        for j in jobs:
            build(j["photo"], j["caption"], j["date"], j["out"], flip_h=j.get("flip_h", False))
        return

    if not (a.photo and a.caption and a.date and a.out):
        ap.error("需要 --photo --caption --date --out，或 --manifest")
    W, H = (int(x) for x in a.size.lower().split("x"))
    build(a.photo, a.caption, a.date, a.out, (W, H), flip_h=a.flip_h)


if __name__ == "__main__":
    main()
