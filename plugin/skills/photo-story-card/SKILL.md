---
name: photo-story-card
version: 1.0.0
description: |
  Turn one or more photos into 3:4 white-background social cards (photo on top,
  one short story-like Chinese caption, one dated line beneath it). Use this skill
  whenever the user wants to "做一张卡片" / "做成图文卡" / "加一句文案" /
  "生成小红书图" / "排成 3:4" / "make a photo card" from attached photos, or asks to
  re-render a card with new wording, spacing, or a different photo.
  Also use it for batches of photos that need the same layout.
  Do NOT use it for AI image generation or retouching (restoration, style transfer,
  object removal — that is image-generation), and do NOT use it for infographics,
  slides, or graphic-design posters.
---

# Photo Story Card

把照片排成 3:4 白底图文卡：上照片、下文案、再下一行日期。

## Inputs to collect

- **照片路径**：用户附加的图（`/workspace/attachments/...`）。多张就逐张处理，每张一张卡
- **文案**：用户给的就直接用；没给就先按下面的规则起草候选让用户挑（见 Procedure 第 2 步）
- **日期**：`YYYY-MM-DD`。优先从文件名（如 `SAVE_20261128_174455.jpg` → `2026-11-28`）或 EXIF 取；取不到就问用户，不要凭空编一个
- 照片没有 EXIF/文件名信息时，同批照片通常同一地点同一天，按同批第一张推断并在交付说明里写明这是推断

## Procedure

1. **先看图再写文案**。用 Read 打开每张照片看清内容（主体、季节、光线、有趣的细节）。
   原因：文案必须贴着画面写，泛泛的句子会让卡片失去故事感。

2. **检查照片是否左右镜像**。照片里只要有招牌、校名、门牌、路牌等文字，就要核验方向：
   - 裁出文字区域放大，同时生成**两张**对比图：原样 + 水平翻转，并排放进一张 PNG 再 Read：
     ```python
     from PIL import Image, ImageOps
     im = Image.open(src)
     c = im.crop((x1, y1, x2, y2)).resize(((x2-x1)*6, (y2-y1)*6), Image.LANCZOS)
     f = ImageOps.mirror(c)
     s = Image.new('RGB', (c.width*2+20, c.height), (255,255,255))
     s.paste(c,(0,0)); s.paste(f,(c.width+20,0)); s.save('/tmp/cmp.png')
     ```
   - 看**哪一张的字读起来正常**，不要凭单张裁剪图判断方向——镜像的中文照样能读，人眼和模型都容易判反
   - 判定镜像后：出两版给用户（`--flip-h` 纠正版 + 原图版），让用户选；不要自己悄悄翻转
   原因：镜像文字是发到社交平台的硬伤，但翻不翻是用户的内容决定权。

3. **出图前确认文案**。用户明确要求过"开始做图前先问文案要不要改"，所以：
   - 用户已给文案 → 直接用，不要再问
   - 用户没给 → 起草 2–3 条候选，用 `ask_user` 让用户挑；每条 15–20 字
   - 无法向用户提问时（子任务/批处理）→ 选最强的一条，交付说明里写清"文案为代选，可随时替换"
   候选要满足：把画面主体拟人化、有一个小剧情或反差、有一点幽默；不写"真美啊""太好看了"这类空话。

4. **每张照片调一次渲染脚本**（确定性计算，不要自己用 PIL 手搓版式）：

   ```bash
   python3 <本技能目录>/scripts/render_card.py \
     --photo <照片路径> --caption "<文案>" --date 2026-11-28 \
     --out <输出目录>/<序号>_<简短名>_card.jpg
   ```

   `<本技能目录>` 的实际路径：项目级安装是 `.skills/photo-story-card/`；作为插件安装时是插件包内的 `skills/photo-story-card/`。装在用户级目录时用该目录的绝对路径。
   源图是镜像时追加 `--flip-h`。多张图可以先写一个 JSON 数组再 `--manifest jobs.json` 一次跑完。
   脚本会打印照片尺寸、比例误差、上下留白，据此判断是否需要调参。

5. **读回成品自检**。用 Read 打开生成的 JPG，确认：照片没有被拉伸变形、文案没有溢出画布、日期没有贴到照片边缘上。

6. **交付**：每张图一个 1500×2000 的 JPG（3:4），用 `<deliver-assets>` 发出，并说明用了哪句文案。

## 版式契约

脚本已固定以下规则，除非用户提出新要求否则不要改：

| 元素 | 位置 |
|---|---|
| 画布 | 纯白 3:4 = 1500×2000 |
| 横版照片 | 铺满宽度（左右白边 2.4%），居中于上 2/3 区域，照片顶边约在画布高 9.5% |
| 竖版照片 | 尽量撑满：上边 2.5%、左右约 16%、底部 21.5% 画布高留给文案 |
| 文案 | 第一行，水平居中；横版在画布高 69.5% 处，竖版在底部留白带内居中；宋体风，15–20 字 |
| 日期 | 第二行，紧跟文案下方约 4.2% 画布高，右对齐到**照片右缘**（不是画布边缘） |
| 照片 | 只缩放不裁剪、不变形；比例误差应 < 0.5% |

季节字按月份判定：3–5 春 / 6–8 夏 / 9–11 秋 / 12–2 冬。

## Setup

渲染脚本需要 **Python 3 + Pillow**，以及至少一种中文字体（优先 Noto Serif CJK，其次 Noto Sans CJK、文泉驿）。
脚本会自动在候选字体列表里挑选，找不到时明确报错，不会静默出黑框。
缺少依赖时：`pip install Pillow`；字体可用 `apt-get install fonts-noto-cjk`。
换机器跑之前先自测一次：`python3 <本技能目录>/scripts/render_card.py --help`。

## Output contract

- 每张照片一个 `1500x2000` JPG，文件名形如 `01_clocktower_card.jpg`
- 一条交付说明：用了哪句文案、日期怎么来的（推断的要写明）

## Failure handling

- 脚本报"未找到可用的中文字体" → 装 `fonts-noto-cjk` 或文泉驿，或改 `SERIF_CANDIDATES` 指向已有字体
- 比例误差 > 0.5% → 照片可能被裁过或源图非标准尺寸，报给用户，别默默重画
- 照片里有反向文字 → 出两版（`--flip-h` 与不加），让用户选，不要只给一版就交差
- 用户对文案不满意 → 直接换文案重跑脚本，不要试图改脚本参数来"凑"文案
- 用户要双尺寸 → 同一脚本加 `--size 1080x1440` 再跑一遍，版式按宽度等比缩放

## Examples

Input: 用户附一张红旗星钟楼的照片，说"做成卡片，文案我自己写：红星在楼顶站岗，一站就是一整天。"
Output: 调脚本渲染 1500×2000 卡片，读回确认比例误差 < 0.5%，交付 JPG 并说明文案原样采用。
