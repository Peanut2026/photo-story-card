# photo-story-card

把照片排成 **3:4 白底图文卡**：上照片、下短文案、再下一行日期。横版竖版自动适配，
照片等比缩放不裁剪不变形。

![preview](preview.jpg)

## 它做什么

| 元素 | 规则 |
|---|---|
| 画布 | 纯白 3:4，1500×2000 |
| 横版照片 | 铺满宽度（左右白边 2.4%），居中于上 2/3 区域 |
| 竖版照片 | 尽量撑满：上边 2.5%、左右约 16%、底部 21.5% 留给文案 |
| 文案 | 第一行水平居中，15–20 字，宋体风格 |
| 日期 | 第二行紧跟文案，右对齐到照片右缘，格式 `YYYY-MM-DD（季节）` |

## 安装

### 方式一：作为技能目录（自己或同事用）

把 `plugin/skills/photo-story-card/` 整个目录放进技能目录：

- 项目级：`<项目>/.skills/photo-story-card/`
- 用户级：`<用户目录>/.skills/photo-story-card/`

### 方式二：提交插件市场（对外分发）

本仓库的 `plugin/` 子目录就是完整的插件包（`.minimax-plugin/plugin.json` + `skills/`），
可直接作为插件提交来源，指向本仓库的 `plugin` 子目录即可。

## 依赖

- Python 3
- Pillow：`pip install Pillow`
- 中文字体：优先 Noto Serif CJK，其次 Noto Sans CJK / 文泉驿
  （`apt-get install fonts-noto-cjk`）

## 用法

```bash
python3 scripts/render_card.py \
  --photo /path/to/photo.jpg \
  --caption "雨刚停，操场空着，只有跑道红得认真。" \
  --date 2026-11-29 \
  --out card.jpg
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--photo` | 照片路径（必填） |
| `--caption` | 文案（必填） |
| `--date` | `YYYY-MM-DD`，季节字自动判定（必填） |
| `--out` | 输出路径（必填） |
| `--size` | 画布尺寸，默认 `1500x2000`，例如 `1080x1440` |
| `--flip-h` | 水平翻转照片（源图是镜像、字反了时用） |
| `--manifest` | 批量模式：传一个 JSON 数组文件 |

渲染脚本会自动校验照片比例误差（> 0.5% 会告警）并打印上下留白。

## 版本

当前版本：**1.0.0**

## License

MIT，见 [LICENSE](LICENSE)。
