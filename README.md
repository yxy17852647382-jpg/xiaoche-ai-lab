# 小澈 AI 实验室

**黑猫变装 · 纯享版**　上传一张正脸照，做一条带音乐的 12 秒竖屏变装视频。猫耳亮相、双手扑镜、回头、鞋底遮镜、托腮、点脸和猫爪收尾，全程没有口播或字幕。

[查看有声示例](media/demo.mp4) · [技能说明](skills/black-cat-transform/SKILL.md) · [只取提示词](skills/black-cat-transform/references/prompt.md)

<img src="./media/preview.gif" width="216" alt="内置虚构成年演员的黑猫变装表演，无声预览">

## 发给能运行本地命令的助手

```text
请从 GitHub 仓库 yxy17852647382-jpg/xiaoche-ai-lab 安装 skills/black-cat-transform，用独立环境装好依赖并运行示例。
```

示例里是虚构的成年模特。试跑后上传一张你有权使用的清晰单人照片，再说一句。

```text
用 $black-cat-transform 把这张正脸照做成黑猫变装纯享版，直接给我有声视频。
```

## 在电脑上直接运行

保留技能子目录里全部资源。推荐 Python 3.11 或 3.12，Windows 上可把 python3 换成 py -3。

```sh
git clone https://github.com/yxy17852647382-jpg/xiaoche-ai-lab.git
cd xiaoche-ai-lab/skills/black-cat-transform
python3 run.py demo --out demo-film
python3 run.py photo --avatar ~/Pictures/me.jpg --out my-film
```

只想验证照片流程时，把第二条命令里的照片路径替换为 `assets/demo/input.png`。这张旧版的虚构测试头像与纯享版演员不同，可以直接看出五官变化。每次使用新目录，省略 `--out` 时会按时间新建。输出为 `output.mp4` 和 `timeline.json`。

| 用途 | 实际效果 |
| --- | --- |
| `demo` | 使用内置演员层、黑猫和合成音乐。已关联母版时复用母版原声和画面 |
| `photo --avatar 文件` | 本地检测单人脸，将五官融合到可见面部，沿用固定发型、服装、身体和机位 |
| `--portable` | 忽略本机母版，仅用技能内置素材 |
| `--master 文件` | 仅本次使用你有权使用的同版纯享母片，校验时长、画幅、帧数和关键画面 |
| `--music 文件` | 用本地音乐替代原音轨，依片长截断或循环 |
| `--ratio 9:16` | 在白色摄影棚背景上补足两侧，保留完整的头顶和脚部 |
| `--width` / `--fps` | 默认 1080×2160、59.94 帧/秒、732 帧，另支持宽 360、540、720 及 30 或 60 帧/秒 |

## 这条视频怎么做的

内置演员层在制片阶段就完成了身体动作、表情、景深和运镜渲染，包含 25 个姿态和 15 段动作补间。技能在本机逐帧合成黑猫和节拍。照片模式额外使用三维面部轨迹与遮挡蒙版，自动保留挡在脸前的头发和手。无需自己画四页分镜、提供参考视频或购买生图服务。

低头、快速转身、远景和遮挡时会保留模板画面。尽量选正对镜头、没有遮挡、光线均匀的照片。若要更改发型、体型或服装，另有[全身重绘](skills/black-cat-transform/references/redraw.md)，需要参考图生成工具，采用十六姿态定格剪辑。

## 环境与素材

首次执行时自动在用户缓存中创建隔离环境。基础流程读取 [requirements.txt](skills/black-cat-transform/requirements.txt)，照片流程读取 [requirements-photo.txt](skills/black-cat-transform/requirements-photo.txt) 并下载约 3.8 MB 的 [MediaPipe 人脸网格模型](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)。缓存可用时无需联网。优先使用系统 FFmpeg，缺少时使用 imageio-ffmpeg 提供的版本。用环境变量 `BLACK_CAT_CACHE` 可改缓存根目录。

脚本只在本地处理头像，不上传照片或成片。代码与说明采用 [MIT](LICENSE)。仓库中的虚构人物和黑猫为专门生成的素材，配乐由[本地脚本](skills/black-cat-transform/scripts/score.py)合成。第三方模型、个人照片、私人母片和外部音轨不随仓库分发。只使用有权使用的素材，对外分享时说明合成情况。
