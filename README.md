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
| 对照行 | 可选的第二语种行（藏文等），字号 0.78×，与主文案同一基线 |
| 日期 | 最后一行紧跟文案，右对齐到照片右缘，格式 `YYYY-MM-DD（季节）` |

## 通过链接分享 / 安装

### 方式一：一条命令装上（推荐，零门槛）

把下面这段直接发给对方（对方在终端里跑）：

```bash
git clone --depth 1 https://github.com/Peanut2026/photo-story-card.git /tmp/photo-story-card \
  && mkdir -p ~/.agents/skills ~/.minimax/skills \
  && cp -r /tmp/photo-story-card/plugin/skills/photo-story-card ~/.agents/skills/ \
  && cp -r /tmp/photo-story-card/plugin/skills/photo-story-card ~/.minimax/skills/ \
  && echo "装好了，重启 MiniMax Code 就能用"
```

不想用命令行的话：下载 [仓库 ZIP](https://github.com/Peanut2026/photo-story-card/archive/refs/heads/main.zip)，
解压后把 `plugin/skills/photo-story-card/` 整个文件夹放进下面任一目录即可。

### MiniMax Code 的技能目录

| 范围 | 目录 |
|---|---|
| 全局 | `~/.agents/skills/` 或 `~/.minimax/skills/` |
| 当前项目 | `<项目>/.agents/skills/`、`<项目>/.minimax/skills/`（也可放 `.claude/skills/`） |

装好后重启 MiniMax Code，输入 `/skills` 可以看到它；之后直接说「把这张照片做成卡片」就会自动触发。

> `mcode plugin add` 只能从官方插件目录安装，不接受 GitHub 地址，所以走链接分享时用上面这招。

### 方式二：提交插件市场（面向所有人）

本仓库的 `plugin/` 子目录就是完整的插件包（`.minimax-plugin/plugin.json` + `skills/`），
提交表单这样填：

| 表单字段 | 填什么 |
|---|---|
| 操作类型 | 上架新 Plugin |
| 目标区域 | CN（要上全球再加 US，两份分开提交） |
| 启用端 | 桌面端 + 云端 |
| 包来源 | 公开 GitHub 仓库 |
| 仓库 URL | `https://github.com/Peanut2026/photo-story-card` |
| Ref | `v1.1.1` |
| Plugin 子目录 | `plugin` |

提交后系统会冻结来源并自动校验（目录结构 / Manifest / Skill / 安全检查），
校验通过自动创建 Release MR → 人工审核 → owner 合入 → 打包分发到所选区域。
注意「已发布」不代表市场里一定可见，展示顺序和上下架由运营管理；新插件默认上架但**不会自动安装**。

### 方式三：只发插件包 ZIP

`photo-story-card-1.1.1.zip` 的根目录直接含 `.minimax-plugin/plugin.json`，
可直接作为插件提交来源（ZIP 不能多套一层目录），也可以让对方自己解压到技能目录。

### 方式四：上架龙蜥 SkillHub

仓库顶层 `skills/photo-story-card/` 就是龙蜥 SkillHub 的规范结构，
另有现成合规包 `skillhub/photo-story-card-1.1.1.zip`（根目录即技能目录）。

| 提交路径 | 怎么做 |
|---|---|
| A · ZIP 上传（最简单） | 登录 [skillhub.openanolis.cn](https://skillhub.openanolis.cn) → 首页「提交技能」→ ZIP 上传 → 选 `photo-story-card-1.1.1.zip` |
| B · Gitee 仓库 PR | fork [gitee.com/anolis/anolis-skills](https://gitee.com/anolis/anolis-skills) → 在 `skills/` 下建 `photo-story-card/` 目录放入本仓库 `skills/photo-story-card/` 的内容 → 提 PR，SkillHub-Bot 自动审核并在 PR 评论反馈 |
| C · 仓库 URL 提交 | 首页「提交技能」→ 选「URL」→ 填本仓库地址，后台自动拉取 |

提交后：SkillHub-Bot 自动审核（frontmatter 完整性 / Markdown 结构 / 实操价值 / 安全 / 合规）
→ 管理员确认（通常 1–2 个工作日）→ 上线并同步推送到 Gitee 仓库。
审核不通过会带具体反馈，在「我的技能」页查看后修改重提。

## 依赖

- Python 3
- Pillow：`pip install Pillow`
- 中文字体：优先 Noto Serif CJK，其次 Noto Sans CJK / 文泉驿
  （`apt-get install fonts-noto-cjk`）
- 藏文对照行需要 Pillow 带 RAQM（`libraqm`），否则藏文叠字无法正确整形
  藏文字体以 base64 文本内嵌在 `scripts/tibetan_font_data.py`（SIL OFL 1.1，许可证全文见 `assets/fonts/OFL.md`）

## 用法

```bash
python3 scripts/render_card.py \
  --photo /path/to/photo.jpg \
  --caption "雨刚停，操场空着，只有跑道红得认真。" \
  --date 2026-11-29 \
  --out card.jpg
```

中藏对照：

```bash
python3 scripts/render_card.py \
  --photo /path/to/photo.jpg \
  --caption "海拔3650米的门口，一支烟一部电话，坐一下午。" \
  --caption2 "3650མི་ཚད་མཐོའི་སྒོ་མ་འདབ་སུ། ཐ་མག་གཅིག་དང་ཁ་པར་གཅིག། ཉི་མ་དེ་བར་བསྡད་ནས་འདས།" \
  --date 2026-08-13 \
  --out card.jpg
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--photo` | 照片路径（必填） |
| `--caption` | 文案（必填） |
| `--caption2` | 第二行对照语种（藏文等），可选 |
| `--date` | `YYYY-MM-DD`，季节字自动判定（必填） |
| `--out` | 输出路径（必填） |
| `--size` | 画布尺寸，默认 `1500x2000`，例如 `1080x1440` |
| `--flip-h` | 水平翻转照片（源图是镜像、字反了时用） |
| `--manifest` | 批量模式：传一个 JSON 数组文件 |

渲染脚本会自动校验照片比例误差（> 0.5% 会告警）并打印上下留白。
文案过长会自动换行；藏文只在紧音符（་）后断行，不会拆散音节。

## 版本

当前版本：**1.1.2**

## License

MIT，见 [LICENSE](LICENSE)。
