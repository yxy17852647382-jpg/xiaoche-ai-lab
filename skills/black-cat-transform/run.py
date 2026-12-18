"""用独立的 Python 环境运行黑猫变装工具。首次运行时安装锁定范围内的依赖。"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = ROOT / "requirements.txt"


def main():
    if sys.version_info < (3, 10):
        sys.exit("请使用 Python 3.10 或更高版本，推荐 3.11 或 3.12")
    key = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()[:12]
    name = f"py{sys.version_info.major}{sys.version_info.minor}-{key}"
    cache = Path(os.getenv("BLACK_CAT_CACHE", str(Path.home() / ".cache" / "xiaoche-ai-lab")))
    env = cache.expanduser().resolve() / "black-cat-transform" / name
    py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    marker = env / ".installed"
    if not py.is_file():
        print(f"创建独立环境 {env}", flush=True)
        venv.EnvBuilder(with_pip=True).create(env)
    if not marker.exists() or subprocess.call(
        [str(py), "-I", "-c", "import numpy, cv2, imageio_ffmpeg"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ) != 0:
        print("首次准备依赖，需要联网下载 Python 包。", flush=True)
        subprocess.run([str(py), "-I", "-m", "pip", "install", "--disable-pip-version-check",
                        "--only-binary=:all:", "-r", str(REQUIREMENTS)], check=True)
        marker.write_text(key, encoding="ascii")
    cmd = [str(py), "-E", "-s", "-B", str(ROOT / "scripts/black_cat.py"), *sys.argv[1:]]
    return subprocess.call(cmd)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"环境准备失败，请检查 Python、venv、磁盘和网络。{exc}")
