# 小澈 AI 实验室

**黑猫变装** · 一张头像，16 个全身动作，12 秒卡点短片。

## 把这句话发给 Agent

```text
请从 GitHub 仓库 yxy17852647382-jpg/xiaoche-ai-lab 安装 skills/black-cat-transform，用独立环境装好依赖并运行示例。
```

安装后，上传自己有权使用的清晰正脸照或半身照，发送下面这句话。

```text
$black-cat-transform 用这张照片做黑猫变装
```

[下载有声示例](https://github.com/yxy17852647382-jpg/xiaoche-ai-lab/raw/refs/heads/main/media/demo.mp4) · [只拿中文提示词](skills/black-cat-transform/references/prompt.md) · [查看 Skill](skills/black-cat-transform/SKILL.md) · [下载源码 ZIP](https://github.com/yxy17852647382-jpg/xiaoche-ai-lab/archive/refs/heads/main.zip)

| 输入头像 | 实际输出 · 无声预览 |
| :---: | :---: |
| <img src="./skills/black-cat-transform/assets/demo/input.png" width="256" alt="AI 生成的虚构人物头像"> | <img src="./media/preview.gif" width="184" alt="从抬眼、腾空、变装到猫爪定格的完整示例"> |

## 它是怎么工作的

**跑示例**只需要本地 Python。安装好依赖后，内置虚构人物、黑猫素材和合成配乐都能离线使用。

**换成自己的头像**需要带参考图生成功能的 Agent 或图像工具。Agent 将同一张头像分别附到四组提示词，生成 16 个完整姿态。本地脚本再按 128 BPM 编排俯拍推拉、换装、扑镜、回眸、鞋底遮镜与猫爪收尾，导出有声 MP4。无需提供原视频。

这是按节拍切换全身姿态的定格动画。身份一致性、手指和面部细节取决于生图结果。图像服务可能收费，处理个人照片前请确认使用的服务和数据范围。仓库里的 Python 脚本不会自行把头像发给外部服务。

## 安装与试跑

推荐 Python 3.11 或 3.12。能执行本地命令的 Agent 可以按 [Codex 的技能安装说明](https://developers.openai.com/codex/skills/) 安装子目录 `skills/black-cat-transform`，保留目录内全部文件。首次使用会建立独立虚拟环境并联网下载 Python 依赖。系统中没有 FFmpeg 时会尝试使用 `imageio-ffmpeg` 自带的可执行文件。

让 Codex 安装也可以直接发送这条指令。

```text
$skill-installer 从 https://github.com/yxy17852647382-jpg/xiaoche-ai-lab/tree/main/skills/black-cat-transform 安装，进入安装后的技能目录，执行 python3 run.py demo --out demo-film 并把 demo-film 换成新的绝对路径，验证 output.mp4 有画面和声音。
```

只想试跑，可以下载源码解压，或在终端执行下面的命令。Windows 上可以用 `py -3` 代替 `python3`。

```sh
git clone https://github.com/yxy17852647382-jpg/xiaoche-ai-lab.git
cd xiaoche-ai-lab/skills/black-cat-transform
python3 run.py demo --out demo-film
```

输出目录内有短片 `output.mp4` 和精确到秒的镜头表 `timeline.json`。每次指定一个新目录，原文件会保留。

## 自定义头像的命令行流程

在技能目录执行下面的命令，文件路径按实际位置替换。

```sh
python3 run.py prepare --avatar ~/Pictures/me.jpg --work my-poses
```

用自己的图像工具分别打开 `my-poses/sheet1.txt` 到 `sheet4.txt`。每次都附上同一张头像，按两行两列、纯白背景生成 **4 张四格图**，按顺序放入以下位置。使用已配置生图功能的 Agent 时，这一步由 Agent 执行。

```text
my-poses/sheets/sheet1.png
my-poses/sheets/sheet2.png
my-poses/sheets/sheet3.png
my-poses/sheets/sheet4.png
```

检查四页人物是否一致、手脚是否完整，再执行合成。

```sh
python3 run.py render --avatar ~/Pictures/me.jpg --work my-poses --out my-film --ratio 9:16 --width 1080
```

| 参数 | 用法 |
| --- | --- |
| `--avatar` | 自定义人物原图，支持 PNG、JPG、WebP。换照片后新建任务，防止混用分镜 |
| `--ratio` | 默认 `1:2`，也可选 `9:16` |
| `--width` | 360、540、720、1080，默认 720 |
| `--fps` | 30 或 60，默认 30 |
| `--music` | 可选有权使用的本地音频，按片长截断或循环。建议 128 BPM |

默认缓存位于用户目录下的 `.cache/xiaoche-ai-lab`，可通过 `BLACK_CAT_CACHE` 改位置。已有 Python 环境也可以安装 [requirements.txt](skills/black-cat-transform/requirements.txt)，将 `python3 run.py` 换为 `python3 scripts/black_cat.py`。

## 素材与许可

代码和说明采用 [MIT](LICENSE)。示例头像、全身姿态和黑猫均为专门生成的虚构素材，可随本项目试跑和改编，配乐由 [本地脚本](skills/black-cat-transform/scripts/score.py) 合成。仓库不分发第三方短视频、录音或用户照片。请将自己的照片、分镜和成片保存在私人目录。
