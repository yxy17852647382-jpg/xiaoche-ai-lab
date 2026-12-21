"""黑猫变装。纯享表演与可选的全身重绘。"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

try:
    import cv2 as cv
    import imageio_ffmpeg
    from pure import RATE, bind, pure
    from score import BEAT, BEATS, compose
    from stage import BASE, LABELS, STARTS, Stage, locate, read_image
except ImportError as exc:
    sys.exit(f'缺少运行依赖，请先在技能目录安装 requirements.txt。{exc}')

DEMO = BASE / 'assets' / 'demo'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def identity(path):
    if path.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
        raise ValueError('头像格式应为 JPG、PNG 或 WebP')
    read_image(path)
    return digest(path)


def prepare(args):
    fingerprint = identity(args.avatar)
    book = json.loads((BASE / 'references' / 'poses.json').read_text(encoding='utf8'))
    if len(book.get('shots', [])) != 4 or not all(isinstance(p, str) and p.strip() for p in book['shots']):
        raise ValueError('分镜模板不完整，请重新安装这个 Skill')
    root = args.work
    if root.exists():
        raise ValueError('分镜目录已存在，请为这次创作指定新目录')
    root.mkdir(parents=True, mode=0o700)
    (root / '.gitignore').write_text('*\n', encoding='utf8')
    (root / 'sheets').mkdir()
    data = {'schema': 1, 'avatar_sha256': fingerprint}
    (root / 'project.json').write_text(json.dumps(data, indent=2), encoding='utf8')
    for i, action in enumerate(book['shots'], 1):
        desc = book['studio'] + (book['wardrobe'] if i > 1 else '') + action
        (root / f'sheet{i}.txt').write_text(desc + '\n', encoding='utf8')
    print(
        f'已准备四组分镜。将同一张头像作为每组的第一张参考图，按四份提示词生成全身动作，保存到 {root / "sheets"}。'
    )


def sources(args):
    avatar_hash = identity(args.avatar)
    plan = json.loads((args.work / 'project.json').read_text(encoding='utf8'))
    if plan.get('schema') != 1 or plan.get('avatar_sha256') != avatar_hash:
        raise ValueError('头像已变化。请用新头像重新 prepare 并生成对应分镜，避免串用上一位人物')
    folder = args.work / 'sheets'
    files = [locate(folder, f'sheet{i}') for i in range(1, 5)]
    if len({digest(p) for p in files}) < 4:
        raise ValueError('四组分镜中存在重复文件，请检查对应动作')
    if avatar_hash != digest(DEMO / 'input.png'):
        demo_ids = {digest(locate(DEMO, f'sheet{i}')) for i in range(1, 5)}
        if any(digest(p) in demo_ids for p in files):
            raise ValueError('检测到示例人物。请用自己的头像生成四组分镜')
    return files


def render(args):
    out = args.out
    if out.exists():
        raise ValueError('输出目录已存在，请指定一个新目录以保留已有文件')
    width = args.width
    height = width * 2 if args.ratio == '1:2' else width * 16 // 9
    frames = round(BEATS * BEAT * args.fps)
    duration = frames / args.fps
    scene = Stage(sources(args), width, height)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.black-cat-', dir=out.parent) as temp:
        temp = Path(temp)
        result = temp / 'film'
        result.mkdir()
        movie = result / 'output.mp4'
        music = args.music
        if music is None:
            music = temp / 'beat.wav'
            compose(music, duration)
        elif not music.is_file() or music.suffix.lower() not in (
            '.wav',
            '.mp3',
            '.m4a',
            '.flac',
            '.aac',
            '.ogg',
        ):
            raise ValueError('请用本地的 WAV、MP3、M4A、FLAC、AAC 或 OGG 配乐')
        ffmpeg = shutil.which('ffmpeg') or imageio_ffmpeg.get_ffmpeg_exe()
        command = [
            ffmpeg,
            '-v',
            'error',
            '-nostdin',
            '-f',
            'rawvideo',
            '-pixel_format',
            'bgr24',
            '-s',
            f'{width}x{height}',
            '-framerate',
            str(args.fps),
            '-i',
            'pipe:0',
            '-protocol_whitelist',
            'file,pipe',
            '-stream_loop',
            '-1',
            '-i',
            str(music.resolve()),
            '-map',
            '0:v:0',
            '-map',
            '1:a:0',
            '-map_metadata',
            '-1',
            '-map_chapters',
            '-1',
            '-t',
            str(duration),
            '-vf',
            'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
            '-colorspace',
            'bt709',
            '-color_primaries',
            'bt709',
            '-color_trc',
            'bt709',
            '-c:v',
            'libx264',
            '-threads',
            '4',
            '-crf',
            '16',
            '-preset',
            'fast',
            '-af',
            f'atrim=duration={duration},afade=t=out:st={duration - 0.1}:d=0.1',
            '-c:a',
            'aac',
            '-b:a',
            '192k',
            '-ar',
            '48000',
            '-movflags',
            '+faststart',
            str(movie),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
            try:
                for f in range(frames):
                    proc.stdin.write(scene.frame(f / args.fps).tobytes())
            except BaseException:
                proc.kill()
                raise
            finally:
                proc.stdin.close()
            if proc.wait() != 0:
                raise ValueError('视频合成失败，请检查 FFmpeg 的 H.264 编码器和输入音频')
        check = cv.VideoCapture(str(movie))
        actual = int(check.get(cv.CAP_PROP_FRAME_COUNT))
        ok, first = check.read()
        check.release()
        if not ok or first.shape[:2] != (height, width) or actual != frames:
            raise ValueError(f'成片校验失败，目标 {frames} 帧，读到 {actual} 帧')
        record = {
            'width': width,
            'height': height,
            'fps': args.fps,
            'frames': frames,
            'duration': duration,
            'mode': args.command,
            'shots': [
                {'name': name, 'seconds': round(beat * BEAT, 3)} for name, beat in zip(LABELS, STARTS)
            ],
        }
        (result / 'timeline.json').write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8'
        )
        result.rename(out)
    print(f'完成 {out / "output.mp4"}，共 {frames} 帧，时长 {duration:.2f} 秒')


def main():
    parser = argparse.ArgumentParser(description='黑猫变装 · 纯享版')
    subs = parser.add_subparsers(dest='command', required=True)
    attach = subs.add_parser('bind', help='为当前用户关联本地纯享母版，保留原声和边饰')
    attach.add_argument('--master', type=Path, required=True)
    for action, label in [
        ('demo', '运行纯享版示例'),
        ('photo', '单张正脸照套用纯享表演'),
        ('prepare', '准备全身重绘分镜'),
        ('render', '合成重绘的分镜'),
    ]:
        cmd = subs.add_parser(action, help=label)
        if action != 'demo':
            cmd.add_argument('--avatar', type=Path, required=True, help='有权使用的单人头像')
        if action in ('prepare', 'render'):
            cmd.add_argument('--work', type=Path, required=True, help='分镜工作目录')
        if action == 'prepare':
            continue
        main_mode = action in ('photo', 'demo')
        if main_mode:
            source = cmd.add_mutually_exclusive_group()
            source.add_argument('--master', type=Path, help='本次使用的本地纯享母版')
            source.add_argument('--portable', action='store_true', help='仅使用随技能分发的素材')
        cmd.add_argument(
            '--out',
            type=Path,
            default=Path('black-cat-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f')),
            help='新输出目录，省略则在当前目录创建',
        )
        cmd.add_argument(
            '--width', type=int, choices=[360, 540, 720, 1080], default=1080 if main_mode else 720
        )
        cmd.add_argument('--ratio', choices=['1:2', '9:16'], default='1:2')
        if main_mode:
            cmd.add_argument('--fps', type=float, choices=[30, RATE, 60], default=RATE)
        else:
            cmd.add_argument('--fps', type=int, choices=[30, 60], default=30)
        cmd.add_argument('--music', type=Path, help='有权使用的本地配乐')
    args = parser.parse_args()
    try:
        if args.command == 'bind':
            bind(args.master)
        elif args.command == 'prepare':
            prepare(args)
        elif args.command == 'render':
            render(args)
        else:
            pure(args)
    except (ValueError, OSError, cv.error, subprocess.CalledProcessError) as err:
        parser.error(str(err))


if __name__ == '__main__':
    main()
