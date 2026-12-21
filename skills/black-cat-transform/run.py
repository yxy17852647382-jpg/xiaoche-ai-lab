"""隔离安装依赖。纯享示例和照片各用一套环境，不混装两种 OpenCV。"""

import hashlib
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    if sys.version_info < (3, 10):  # noqa: UP036  启动器先给出可操作的版本提示
        sys.exit('请使用 Python 3.10 或更高版本，推荐 3.11 或 3.12')
    args = sys.argv[1:]
    if args[:1] == ['render'] and not any(x.split('=')[0] == '--work' for x in args):
        args[0] = 'photo'
    photo = args[:1] == ['photo']
    requirements = ROOT / ('requirements-photo.txt' if photo else 'requirements.txt')
    key = hashlib.sha256(requirements.read_bytes()).hexdigest()[:12]
    name = f'py{sys.version_info.major}{sys.version_info.minor}-{key}'
    cache = Path(os.getenv('BLACK_CAT_CACHE', str(Path.home() / '.cache' / 'xiaoche-ai-lab')))
    env = cache.expanduser().resolve() / 'black-cat-transform' / name
    py = env / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    marker = env / '.installed'
    if not py.is_file():
        print(f'创建独立环境 {env}', flush=True)
        venv.EnvBuilder(with_pip=True).create(env)
    modules = 'import numpy, cv2, imageio_ffmpeg' + (', mediapipe' if photo else '')
    check = [str(py), '-I', '-B', '-c', modules]
    if (
        not marker.exists()
        or subprocess.call(check, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0
    ):
        print('准备依赖，先检查本地缓存，缺少的包由 pip 下载。', flush=True)
        flags = ['--only-binary=:all:', '-r', str(requirements)]
        uv = shutil.which('uv')
        if not uv or subprocess.call(
            [uv, 'pip', 'install', '--offline', '--quiet', '--python', str(py), *flags],
            stderr=subprocess.DEVNULL,
        ):
            subprocess.run(
                [
                    str(py),
                    '-I',
                    '-m',
                    'pip',
                    'install',
                    '--disable-pip-version-check',
                    '--timeout',
                    '45',
                    *flags,
                ],
                check=True,
            )
        subprocess.run(check, check=True)
        marker.write_text(key, encoding='ascii')
    return subprocess.call([str(py), '-E', '-s', '-B', str(ROOT / 'scripts/black_cat.py'), *args])


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f'环境准备失败，请检查 Python、venv、磁盘和网络。{exc}')
