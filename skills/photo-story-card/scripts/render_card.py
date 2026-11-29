#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
3:4 白底图文卡渲染器（确定性本地计算，供 photo-story-card skill 调用）

版式：
  · 照片等比缩放，绝不裁剪、绝不变形
  · 横版照片：铺满宽度（左右白边 2.4%），居中于上 2/3 区域；文案居中于画布高 69.5%
  · 竖版照片：尽量撑满（上边 2.5%、左右留白、底部 21.5% 画布高留白带放大文案）；文案居中于留白带
  · 文案为第一行水平居中；可选第二行对照语种（藏文等）；日期为最后一行紧跟文案，右对齐到照片右缘
  · 中藏混排按「整段整形」绘制（藏文用 RAQM，叠字/紧音符正确），拉丁数字走主字体
  · 文案过长自动换行；内容超出留白带时自动等比缩小
  · 输出 1500x2000 (3:4)

依赖：Python3 + Pillow（本环境预装）；藏文需 assets/fonts/NotoSerifTibetan.ttf（技能包内置）

用法：
  python3 render_card.py --photo a.jpg --caption "今天的风很甜" --date 2026-11-28 --out card.jpg
  python3 render_card.py --photo a.jpg --caption "..." --caption2 "བོད་སྐད་..." --date 2026-11-28 --out card.jpg
  python3 render_card.py --manifest jobs.json
"""
import argparse
import json
import os
import re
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
# 藏文等第二语种字体：包内 base64 内嵌版优先（分发平台只收文本文件）
TIBETAN_CANDIDATES = [
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "NotoSerifTibetan.ttf"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "NotoSerifTibetan.ttf"),
    "/workspace/.skills/photo-story-card/assets/fonts/NotoSerifTibetan.ttf",
    "/usr/share/fonts/opentype/noto/NotoSerifTibetan-Regular.ttf",
]
BLACK = (34, 33, 32)

# 同目录的内嵌字体模块（base64 文本）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import tibetan_font_data
except Exception:          # 包内缺该模块时走常规查找
    tibetan_font_data = None

# ---------- 版式参数（占画布比例） ----------
MARGIN_RATIO = 0.024        # 横版：照片左右白边 / 画布宽
VERT_PAD_RATIO = 0.05       # 横版：照片在上 2/3 区域内的上下留白 / 区域高
CAP_CENTER_RATIO = 0.695    # 横版：文案中心线 / 画布高
DATE_GAP_RATIO = 0.042      # 文案 → 日期间距 / 画布高
P_TOP_RATIO = 0.025         # 竖版：顶部白边 / 画布高
P_BAND_RATIO = 0.215        # 竖版：底部文案留白带 / 画布高
P_MIN_SIDE_RATIO = 0.024    # 竖版：照片左右最小白边 / 画布宽
CAP2_SIZE_RATIO = 0.78      # 第二语种字号 / 主文案字号
CAP2_GAP_RATIO = 0.30       # 主文案 → 第二语种间距 / 主文案字号
TEXT_MARGIN_RATIO = 0.055   # 文字区左右留白 / 画布宽
LINE_LEADING = 1.18         # 多行行距系数（相对于行高）
MIN_SCALE = 0.62            # 自动缩小的下限

# ---------- 藏文切分规则 ----------
TIB_COMBINING = set(range(0x0F71, 0x0F85)) | set(range(0x0F87, 0x0FBD))  # 元音符号/子附字母
TIB_TSHEG = {0x0F0B, 0x0F0E}   # ་ ༎ 紧音符
TIB_SHAD = {0x0F0D, 0x0F0F}    # ། ༏ 句号


def pick_font():
    for p in SERIF_CANDIDATES:
        if os.path.exists(p):
            return p
    raise RuntimeError("未找到可用的中文字体，请安装 Noto CJK 或文泉驿字体")


def pick_tibetan_font():
    for p in TIBETAN_CANDIDATES:
        if os.path.exists(p):
            return p
    # 兜底：用包内 base64 内嵌的字体（分发平台不允许 .ttf 二进制，故以文本随包）
    if tibetan_font_data is not None:
        try:
            return tibetan_font_data.get_font_path()
        except Exception as e:
            raise RuntimeError("内嵌藏文字体解码失败：%s" % e)
    raise RuntimeError("未找到藏文字体：请把 NotoSerifTibetan.ttf 放进技能包 assets/fonts/ 目录")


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


# ---------- 文本工具 ----------
def is_tibetan(ch):
    return 0x0F00 <= ord(ch) <= 0x0FFF


def split_runs(text):
    """把文本切成 (片段, 是否藏文) 的连续段；同种文字不打断，保证藏文整段整形"""
    runs = []
    cur, cur_tib = "", None
    for ch in text:
        t = is_tibetan(ch)
        if cur and t == cur_tib:
            cur += ch
        else:
            if cur:
                runs.append((cur, cur_tib))
            cur, cur_tib = ch, t
    if cur:
        runs.append((cur, cur_tib))
    return runs


def tibetan_clusters(text):
    """藏文切音节：字基 + 组合符（子附字母/元音符号）作为一个单元，
       紧音符 ་ / 句号 ། 粘在前一音节上；组合符绝不会落到下一个字基头上"""
    clusters, cur = [], ""
    for ch in text:
        o = ord(ch)
        if o in TIB_TSHEG or o in TIB_SHAD:
            if cur:
                clusters.append(cur + ch)
                cur = ""
            else:
                clusters.append(ch)
            continue
        combining = 0x0F71 <= o <= 0x0F84 or 0x0F87 <= o <= 0x0FBC
        if cur and not combining:
            clusters.append(cur)      # 遇到新字基，收束上一个音节
            cur = ""
        cur += ch
    if cur:
        clusters.append(cur)
    return clusters


def make_fonts(main_path, main_size, tib_path=None, tib_size=None):
    """主字体 + 可选藏文字体；藏文用 RAQM 做字形堆叠，拉丁数字仍走主字体"""
    main = ImageFont.truetype(main_path, main_size, index=0)
    tib = None
    if tib_path:
        try:
            tib = ImageFont.truetype(tib_path, tib_size, layout_engine=ImageFont.Layout.RAQM)
        except Exception:
            tib = ImageFont.truetype(tib_path, tib_size)
    return main, tib


def measure_mixed(text, f_main, f_tib):
    """按「整段」测量宽度：藏文片段用藏文字体量，拉丁/中文用主字体量"""
    if f_tib is None:
        return f_main.getlength(text)
    total = 0.0
    for run, is_t in split_runs(text):
        total += (f_tib if is_t else f_main).getlength(run)
    return total


def draw_mixed(draw, x, baseline_y, text, f_main, f_tib, fill=BLACK):
    """整段绘制：藏文片段整串交给 RAQM 整形（叠字/紧音符才不会散架）"""
    if f_tib is None:
        draw.text((x, baseline_y), text, font=f_main, fill=fill, anchor="ls")
        return x + f_main.getlength(text)
    for run, is_t in split_runs(text):
        f = f_tib if is_t else f_main
        draw.text((x, baseline_y), run, font=f, fill=fill, anchor="ls")
        x += f.getlength(run)
    return x


def tokenize(text):
    """换行用的最小单元：藏文按音节，中文按字，拉丁/数字按词；
       空格并入前一个单元，保证换行时不丢词间距"""
    tokens = []
    for run, is_t in split_runs(text):
        if is_t:
            tokens.extend(tibetan_clusters(run))
        else:
            for part in re.findall(r"[A-Za-z0-9]+[.,]?|\s+|.", run):
                if part.isspace() and tokens:
                    tokens[-1] += part
                else:
                    tokens.append(part)
    return tokens


def breakable(tok):
    """藏文只能在紧音符/句号后断行（不能拆音节），中文与拉丁逐字可断"""
    core = tok.rstrip()
    if core and is_tibetan(core[0]):
        return core[-1] in "་༎།༏"
    return True


def wrap_mixed(text, f_main, f_tib, max_w):
    """中藏混排自动换行；
       - 断行宽度按「整行实测」（藏文连写与孤立字形宽度不同，累加会失真）
       - 藏文只在紧音符/句号后断行，绝不拆散音节"""
    if not text:
        return []
    tokens = tokenize(text)
    lines = []
    i, n = 0, len(tokens)
    while i < n:
        lo, hi, best = i + 1, n, i + 1
        while lo <= hi:                       # 二分找这一行最多能装多少 token
            mid = (lo + hi) // 2
            if measure_mixed("".join(tokens[i:mid]), f_main, f_tib) <= max_w:
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
        brk = best
        if brk < n:
            k = brk
            while k > i and not breakable(tokens[k - 1]):
                k -= 1
            if k > i:
                brk = k
        lines.append("".join(tokens[i:brk]).rstrip())
        i = brk
    lines = [l for l in lines if l] or [text]
    return rebalance(lines, f_main, f_tib, max_w)


def rebalance(lines, f_main, f_tib, max_w):
    """末行过短（孤行）时，从上一行借词，让各行长度更均匀"""
    def lw(line):
        return measure_mixed(line, f_main, f_tib)

    guard = 0
    while len(lines) > 1 and lw(lines[-1]) < max_w * 0.45 and guard < 400:
        guard += 1
        toks = tokenize(lines[-2])
        if len(toks) <= 1:
            break
        moved = toks[-1]
        new_last = moved + lines[-1]
        if lw(new_last) > max_w:
            break
        lines[-2] = "".join(toks[:-1]).rstrip()
        lines[-1] = new_last
    return lines


def line_metrics(draw, text, font):
    """返回以基线为参照的 (上沿, 下沿, 高度)"""
    b = draw.textbbox((0, 0), text, font=font, anchor="ls")
    return b[1], b[3], b[3] - b[1]


def ink_extent(draw, text, f_main, f_tib):
    """混排行的墨迹范围：返回 (相对起点的左边距, 墨迹宽度)，用于精确居中/右对齐"""
    off = 0.0
    ink_left = None
    ink_right = None
    for run, is_t in split_runs(text):
        f = f_tib if (is_t and f_tib is not None) else f_main
        b = draw.textbbox((0, 0), run, font=f, anchor="ls")
        if ink_left is None:
            ink_left = off + b[0]
        ink_right = off + b[2]
        off += f.getlength(run)
    if ink_left is None:
        return 0.0, 0.0
    return ink_left, ink_right - ink_left


def build(photo_path, caption, date_str, out_path, size=(1500, 2000), flip_h=False,
          caption2=None):
    W, H = size
    s = W / 1500.0
    font_path = pick_font()
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    src = Image.open(photo_path).convert("RGB")
    if flip_h:
        src = ImageOps.mirror(src)          # 源图是镜像时用它纠正文字方向
    portrait = src.height > src.width

    # ---------- 照片：等比缩放 + 定位（先算，用来决定文案可用空间）----------
    if portrait:
        top = round(H * P_TOP_RATIO)
        band = round(H * P_BAND_RATIO)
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
    photo_bottom = py + ph

    # ---------- 文字排版（过长自动换行 / 自动缩小）----------
    text_w = W - 2 * round(W * TEXT_MARGIN_RATIO)
    scale = 1.0
    for _ in range(24):
        cap_size = max(16, round(46 * s * scale))
        cap2_size = max(12, round(cap_size * CAP2_SIZE_RATIO))
        date_size = max(12, round(34 * s * scale))
        f_main = ImageFont.truetype(font_path, cap_size, index=0)
        f_main2 = ImageFont.truetype(font_path, cap2_size, index=0)
        f_tib = None
        if caption2:
            f_tib = ImageFont.truetype(pick_tibetan_font(), cap2_size,
                                       layout_engine=ImageFont.Layout.RAQM)
        f_date = ImageFont.truetype(font_path, date_size, index=0)

        cap_lines = wrap_mixed(caption, f_main, None, text_w)
        cap2_lines = wrap_mixed(caption2, f_main2, f_tib, text_w) if caption2 else []

        cap_m = [line_metrics(tmp, l, f_main) for l in cap_lines]
        cap2_m = [line_metrics(tmp, l, f_main2 if not f_tib else f_tib) for l in cap2_lines]
        date_text = f"{date_str}（{season_of(date_str)}）"
        d_top, d_bot, date_h = line_metrics(tmp, date_text, f_date)
        d_ink_l, d_ink_w = ink_extent(tmp, date_text, f_date, None)

        cap_h = sum(m[2] for m in cap_m)
        cap2_h = sum(m[2] for m in cap2_m)
        gap_cap2 = round(cap_size * CAP2_GAP_RATIO) if caption2 else 0
        gap2 = round(H * DATE_GAP_RATIO * scale)
        block_h = cap_h + gap_cap2 + cap2_h + gap2 + date_h

        if portrait:
            band_h = H - photo_bottom
            fits = block_h <= band_h - 8
        else:
            fits = True   # 横版下方空间充足，后面单独兜底
        if fits or scale <= MIN_SCALE:
            break
        scale *= 0.92

    # ---------- 版面定位 ----------
    if portrait:
        band_h = H - photo_bottom
        block_top = photo_bottom + (band_h - block_h) / 2
        cap_ink_top = block_top
    else:
        # 第一行文案中心对齐画布高 69.5%
        cap_ink_top = H * CAP_CENTER_RATIO - cap_m[0][2] / 2

    cur_y = cap_ink_top
    cap_bases = []
    for (t_off, b_off, h) in cap_m:
        base = cur_y - t_off
        cap_bases.append(base)
        cur_y += h * LINE_LEADING if len(cap_m) > 1 else h
    cap_block_bottom = cur_y

    cap2_bases = []
    if caption2:
        cur_y = cap_block_bottom + gap_cap2
        for (t_off, b_off, h) in cap2_m:
            base = cur_y - t_off
            cap2_bases.append(base)
            cur_y += h * LINE_LEADING if len(cap2_m) > 1 else h
        cap2_block_bottom = cur_y
    else:
        cap2_block_bottom = cap_block_bottom

    date_base = cap2_block_bottom + gap2 - d_top

    # ---------- 绘制 ----------
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    photo = src.resize((pw, ph), Image.LANCZOS)
    canvas.paste(photo, (px, py))

    for line, base in zip(cap_lines, cap_bases):
        ink_l, ink_w = ink_extent(draw, line, f_main, None)
        draw.text(((W - ink_w) / 2 - ink_l, base), line, font=f_main, fill=BLACK, anchor="ls")

    for line, base in zip(cap2_lines, cap2_bases):
        ink_l, ink_w = ink_extent(draw, line, f_main2, f_tib)
        draw_mixed(draw, (W - ink_w) / 2 - ink_l, base, line, f_main2, f_tib)

    date_x = px + pw - (d_ink_l + d_ink_w)   # 墨迹右缘对齐到照片右缘
    draw.text((date_x, date_base), date_text, font=f_date, fill=BLACK, anchor="ls")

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
    print(f"     上留白 {ink[1]}px / 下留白 {H - ink[3]}px | 文案『{caption}』"
          + (f" | 对照『{caption2}』" if caption2 else "") + f" | 日期『{date_text}』右缘 x={px+pw}")
    print(f"     中文 {len(cap_lines)} 行" + (f" / 藏文 {len(cap2_lines)} 行" if caption2 else "")
          + f" | 文字块高 {block_h}px" + (f" / 留白带 {H-photo_bottom}px" if portrait else "")
          + (f" | 缩放 {scale:.2f}x" if scale < 1 else ""))
    if err > 0.5:
        print("     ⚠ 比例偏差超过 0.5%，请检查")
    return err


def main():
    ap = argparse.ArgumentParser(description="3:4 白底图文卡渲染器")
    ap.add_argument("--photo")
    ap.add_argument("--caption")
    ap.add_argument("--caption2", help="第二行对照语种（藏文等），可选")
    ap.add_argument("--date", help="YYYY-MM-DD")
    ap.add_argument("--out")
    ap.add_argument("--size", default="1500x2000")
    ap.add_argument("--flip-h", action="store_true",
                    help="水平翻转照片（源图是镜像、字反了时用）")
    ap.add_argument("--manifest", help="JSON 数组：[{photo,caption,caption2,date,out}, ...]")
    a = ap.parse_args()

    if a.manifest:
        jobs = json.load(open(a.manifest, encoding="utf-8"))
        for j in jobs:
            build(j["photo"], j["caption"], j["date"], j["out"],
                  caption2=j.get("caption2"))
        return

    if not (a.photo and a.caption and a.date and a.out):
        ap.error("需要 --photo --caption --date --out，或 --manifest")
    W, H = (int(x) for x in a.size.lower().split("x"))
    build(a.photo, a.caption, a.date, a.out, (W, H), flip_h=a.flip_h, caption2=a.caption2)


if __name__ == "__main__":
    main()
