"""纯享版的表演时间线、模板选择、黑猫分层合成和有声视频输出。"""

import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import imageio_ffmpeg
import numpy as np
from score import compose
from stage import BASE, panels, smooth

ASSETS = BASE / 'assets' / 'pure'
ACTOR = ASSETS / 'actor.mp4'
CACHE = (
    Path(os.getenv('BLACK_CAT_CACHE', Path.home() / '.cache' / 'xiaoche-ai-lab')).expanduser().resolve()
    / 'black-cat-transform'
)
BINDING = CACHE / 'reference.json'
FRAMES = 732
RATE = 2997 / 50
DURATION = FRAMES / RATE
# 首帧编号从零开始。交接段前后两个姿态有同时在场的时刻。
SHOTS = [
    (0, '抬眼'),
    (65, '低头'),
    (109, '收手'),
    (135, '起跳'),
    (160, '腾空拉远'),
    (181, '黑猫入场'),
    (210, '落地变装'),
    (223, '猫耳近景'),
    (280, '提领'),
    (302, '前扑'),
    (306, '双手扑镜'),
    (334, '转身'),
    (362, '回眸'),
    (393, '抬靴'),
    (414, '鞋底遮镜'),
    (447, '俯身入画'),
    (473, '仰望'),
    (504, '侧身'),
    (534, '托腮'),
    (562, '蹲下'),
    (587, '探爪'),
    (617, '转肩'),
    (640, '点脸'),
    (672, '收手低头'),
    (700, '猫爪收尾'),
]


def check_template(path):
    """脸部轨迹只适用于同一条表演，拒绝错位、插入片头或长度相同的无关视频。"""
    if not path.is_file():
        raise ValueError('找不到纯享模板。可重新绑定，或用 --portable 选内置版')
    video, actor = cv.VideoCapture(str(path)), cv.VideoCapture(str(ACTOR))
    try:
        if (
            video.get(cv.CAP_PROP_FRAME_WIDTH),
            video.get(cv.CAP_PROP_FRAME_HEIGHT),
            video.get(cv.CAP_PROP_FRAME_COUNT),
        ) != (1080, 2160, FRAMES) or abs(video.get(cv.CAP_PROP_FPS) - RATE) > 0.002:
            raise ValueError('需使用无片头的 1080×2160、59.94 帧、732 帧纯享母版')
        for i in (20, 245, 320, 370, 437, 600, 716):
            regions = []
            for cap in (actor, video):
                cap.set(cv.CAP_PROP_POS_FRAMES, i)
                ok, frame = cap.read()
                if not ok:
                    raise ValueError(f'模板第 {i} 帧不可读')
                tile = cv.resize(frame[510:1490, 310:770], (46, 98), interpolation=cv.INTER_AREA)
                regions.append(cv.cvtColor(tile, cv.COLOR_BGR2GRAY))
            if cv.absdiff(*regions).mean() > 12:
                raise ValueError(f'模板第 {i} 帧与动作轨迹不匹配，请使用未剪辑的纯享母版')
    finally:
        video.release()
        actor.release()


def bind(path):
    path = path.expanduser().resolve()
    check_template(path)
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=CACHE, mode='w', encoding='utf8', delete=False) as f:
        json.dump({'master': str(path)}, f, ensure_ascii=False)
    os.replace(f.name, BINDING)
    print('本机已关联纯享母版，原文件不移动。可用 --portable 运行内置版。')


def master_path(args):
    if args.portable:
        return None
    path = args.master
    private = ASSETS.parent / 'private' / 'master.mp4'
    if path is None and private.is_file():
        path = private
    if path is None and BINDING.is_file():
        value = json.loads(BINDING.read_text(encoding='utf8'))
        if not isinstance(value, dict) or not isinstance(value.get('master'), str):
            raise ValueError('本机母版配置不可用，请重新绑定或用 --portable')
        path = Path(value['master'])
    if path:
        path = path.expanduser().resolve()
        check_template(path)
    return path


class Cats:
    """五个独立机位。动作切换时换位，猫从边缘向画心探头。"""

    def __init__(self):
        self.cats = panels(BASE / 'assets' / 'cats.png')

    def draw(self, bgr, i):
        if i < 181:
            return
        t = smooth((i - 181) / 27)
        spin = sum(smooth((i - start) / 12) for start in [274, 330, 387, 440, 498, 555, 612, 668])
        w, h = 1080, 2160
        bg = np.full_like(bgr, 255)
        for j, cat in enumerate([0, 1, 2, 3, 1]):
            a = math.tau * (j + 0.42 * spin) / 5 + 0.038 * math.sin(i * 0.044 + j) - math.pi / 2
            dx, dy = math.cos(a), math.sin(a)
            # 沿矩形边缘布置，角落和边中都保留黑猫的眼睛。
            edge = max(abs(dx), abs(dy))
            x = w * (0.5 + dx * (0.509 * t + 0.13 * (1 - t)) / edge)
            y = h * (0.5 + dy * (0.486 * t + 0.14 * (1 - t)) / edge + 0.15 * (1 - t))
            size = (474 + 51 * math.sin(i * 0.054 + j * 2)) * (0.34 + 0.66 * t)
            roll = math.atan2(-dx, dy) + 0.14 * math.cos(i * 0.05 - j)
            self.cats[cat].draw(bg, x, y, size, roll)
        # 演员层来自白色摄影棚。仅替换与画面外缘连通的背景，保留白领。
        white = cv.inRange(bgr, (241, 241, 241), (255, 255, 255))
        white = cv.copyMakeBorder(white, 1, 1, 1, 1, cv.BORDER_CONSTANT, value=255)
        cv.floodFill(white, None, (0, 0), 120)
        cv.copyTo(bg, cv.compare(white[1:-1, 1:-1], 120, cv.CMP_EQ), bgr)


def frames_into(stream, source, face, cats):
    cap = cv.VideoCapture(str(source))
    try:
        for i in range(FRAMES):
            ok, image = cap.read()
            if not ok:
                raise ValueError(f'读取表演第 {i} 帧失败')
            if face is not None:
                face.apply(image, i)
            if cats is not None:
                cats.draw(image, i)
            stream.write(memoryview(image))
    finally:
        cap.release()


def generate(args, out):
    master = master_path(args)
    source = master or ACTOR
    portrait = None
    if args.command == 'photo':
        from portrait import Portrait

        portrait = Portrait(args.avatar, ASSETS / 'track.npz', CACHE)
    music = args.music
    if music and (
        not music.is_file() or music.suffix.lower() not in ('.wav', '.mp3', '.m4a', '.flac', '.aac', '.ogg')
    ):
        raise ValueError('请提供本地 WAV、MP3、M4A、FLAC、AAC 或 OGG 配乐')
    if not music and not master:
        music = out.parent / '节拍.wav'
        compose(music, DURATION, pure=True)
    width = args.width
    height = width * 2 if args.ratio == '1:2' else width * 16 // 9
    movie = out / 'output.mp4'
    ffmpeg = shutil.which('ffmpeg') or imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ffmpeg, '-v', 'error', '-nostdin', '-threads', '3']
    process = portrait is not None or master is None
    if process:
        cmd += [
            '-f',
            'rawvideo',
            '-pix_fmt',
            'bgr24',
            '-video_size',
            '1080x2160',
            '-framerate',
            '2997/50',
            '-i',
            'pipe:0',
        ]
    else:
        cmd += ['-protocol_whitelist', 'file,pipe', '-i', str(source)]
    if music:
        cmd += ['-stream_loop', '-1']
    cmd += [
        '-protocol_whitelist',
        'file,pipe',
        '-i',
        str(music or source),
        '-map',
        '0:v:0',
        '-map',
        '1:a:0',
        '-map_metadata',
        '-1',
        '-map_chapters',
        '-1',
        '-t',
        f'{DURATION:.9f}',
    ]
    if not process and width == 1080 and height == 2160 and args.fps == RATE:
        cmd += ['-c:v', 'copy']
    else:
        filters = [
            f'scale={height // 2}:{height}:flags=lanczos:out_color_matrix=bt709:out_range=tv',
            f'pad={width}:{height}:(ow-iw)/2:0:white',
            'setsar=1',
            'format=yuv420p',
        ]
        if args.fps != RATE:
            filters.insert(0, f'fps={args.fps:g}')
        cmd += [
            '-filter_threads',
            '2',
            '-vf',
            ','.join(filters),
            '-colorspace',
            'bt709',
            '-color_primaries',
            'bt709',
            '-color_trc',
            'bt709',
            '-c:v',
            'libx264',
            '-threads:v',
            '4',
            '-crf',
            '15',
            '-preset',
            'fast',
        ]
    if music:
        cmd += [
            '-af',
            f'atrim=duration={DURATION},afade=t=out:st={DURATION - 0.09}:d=0.09',
            '-c:a',
            'aac',
            '-ar',
            '48000',
            '-b:a',
            '224k',
        ]
    else:
        cmd += ['-c:a', 'copy']
    cmd += ['-movflags', '+faststart', str(movie)]
    if process:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            try:
                frames_into(proc.stdin, source, portrait, None if master else Cats())
            finally:
                proc.stdin.close()
            if proc.wait():
                raise ValueError('视频合成失败，请检查上方 FFmpeg 错误')
    else:
        subprocess.run(cmd, check=True)
    if portrait is not None and portrait.count < 350:
        raise ValueError('有效人像帧不足，请换一张无遮挡、光线均匀的正脸照')
    cap = cv.VideoCapture(str(movie))
    count = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
    ok, first = cap.read()
    cap.release()
    if not ok or first.shape[:2] != (height, width) or count != round(DURATION * args.fps):
        raise ValueError(f'视频校验失败，实际帧数 {count}')
    subprocess.run(
        [ffmpeg, '-v', 'error', '-xerror', '-i', str(movie), '-map', '0:a:0', '-f', 'null', '-'], check=True
    )
    record = {
        'mode': args.command,
        'template': '本机纯享母版' if master else '内置纯享动作',
        'width': width,
        'height': height,
        'fps': args.fps,
        'frames': count,
        'duration': count / args.fps,
        'audio': '外部配乐' if args.music else ('母版原声' if master else '合成节拍'),
        'portrait_frames': portrait.count if portrait is not None else 0,
        'shots': [
            {'name': label, 'frame': round(i / RATE * args.fps), 'seconds': round(i / RATE, 4)}
            for i, label in SHOTS
        ],
    }
    (out / 'timeline.json').write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8'
    )
    return record


def pure(args):
    out = args.out.expanduser().resolve()
    if out.exists():
        raise ValueError('指定输出目录已存在。换一个新目录，原片会保留')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='.black-cat-') as td:
        staged = Path(td) / 'film'
        staged.mkdir()
        rec = generate(args, staged)
        staged.rename(out)
    print(f'完成 {out / "output.mp4"}，{rec["template"]}，{rec["frames"]} 帧，{rec["duration"]:.3f} 秒')
