"""把一张正脸的五官投到纯享版的三维表情轨迹，保留模板头发、手指和衣服。"""

import hashlib
import os
import tempfile
import urllib.request

import cv2 as cv
import numpy as np
from stage import read_image

URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
CHECKSUM = '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
SIZE = 512
ORIGIN = np.float32([256, 182])
EYE_DISTANCE = SIZE / 3
# 两眼、眉弓、鼻翼、嘴角、下颌的稳定特征点。用局部曲面拟合平滑地投影纹理。
KEYS = [
    10,
    21,
    54,
    67,
    103,
    109,
    127,
    234,
    93,
    132,
    172,
    150,
    152,
    377,
    397,
    361,
    323,
    454,
    356,
    251,
    284,
    297,
    332,
    338,
    151,
    168,
    6,
    1,
    2,
    98,
    327,
    33,
    133,
    159,
    145,
    263,
    362,
    386,
    374,
    70,
    300,
    107,
    336,
    50,
    280,
    205,
    425,
    61,
    291,
    0,
    17,
    14,
    13,
    78,
    308,
    199,
]
GRID = np.mgrid[0:SIZE:8, 0:SIZE:8][::-1].reshape(2, -1).T.astype(np.float32) + 3.5


def model_file(cache):
    path = cache / 'face_landmarker.task'
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == CHECKSUM:
        return path
    cache.mkdir(parents=True, exist_ok=True)
    print('首次使用照片模式，下载约 3.8 MB 的人脸网格模型。只请求模型，不上传照片。', flush=True)
    try:
        with urllib.request.urlopen(URL, timeout=45) as response:
            raw = response.read(4_000_000)
        if hashlib.sha256(raw).hexdigest() != CHECKSUM:
            raise ValueError('网格模型文件不完整，校验失败')
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as tmp:
            tmp.write(raw)
        os.replace(tmp.name, path)
    except (OSError, ValueError) as exc:
        raise ValueError(f'无法取得网格模型。可把 {URL} 下载到 {path} 再试。{exc}') from exc
    return path


def detect(path, cache):
    try:
        import mediapipe as mp
    except ImportError as exc:
        raise ValueError('照片模式需要 requirements-photo.txt，请使用 run.py photo') from exc
    if path.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
        raise ValueError('头像格式应为 JPG、PNG 或 WebP')
    img = read_image(path)
    scale = min(1.0, 1800 / max(img.shape[:2]))
    if scale < 1.0:
        img = cv.resize(img, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
    opts = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model_file(cache).read_bytes()),
        num_faces=3,
        min_face_detection_confidence=0.53,
    )
    with mp.tasks.vision.FaceLandmarker.create_from_options(opts) as landmarker:
        rgb = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv.cvtColor(img, cv.COLOR_BGR2RGB))
        faces = landmarker.detect(rgb).face_landmarks
    if len(faces) != 1:
        raise ValueError(f'检测到 {len(faces)} 张脸。请使用一张清晰无遮挡的单人正脸照')
    h, w = img.shape[:2]
    xyz = np.float32([(p.x * w, p.y * h, p.z * w) for p in faces[0][:468]])
    delta = xyz[263] - xyz[33]
    if np.linalg.norm(delta[:2]) < 64 or abs(delta[2]) > 0.55 * np.linalg.norm(delta[:2]):
        raise ValueError('脸部太小或过于侧向，请换一张清晰的正脸近照')
    return img, xyz


def geometry(xyz):
    """用双眼确定拍摄坐标系，用深度、下颌与额头确定转头和俯仰。"""
    left, right = xyz[[33, 133]].mean(0), xyz[[263, 362]].mean(0)
    eyes = (left + right) / 2
    line = right - left
    x, y = line[:2]
    scale = EYE_DISTANCE / np.hypot(x, y)
    rot = np.float32([[x, y, 0], [-y, x, 0], [0, 0, np.hypot(x, y)]]) / np.hypot(x, y)
    mat = np.column_stack((rot[:2, :2] * scale, ORIGIN - rot[:2, :2] @ eyes[:2] * scale))
    points = ((xyz - eyes) @ rot.T) * scale

    def unit(v):
        return v / max(np.linalg.norm(v), 1e-6)

    across = unit(rot @ line)
    front = unit(np.cross(across, points[152] - points[10]))
    basis = np.stack([across, np.cross(front, across), front])
    length = np.linalg.norm(line) * scale
    return mat, points @ basis.T / length, basis * length


def project(uv, points):
    # 从目标投影反查源纹理。邻近特征共同决定曲面，降低逐三角形拼接的边界抖动。
    diff = GRID[:, None, :] - points[None, :, :]
    dist = np.einsum('ijk,ijk->ij', diff, diff)
    weights = (dist + 920.0) ** -2
    delta = (weights @ (uv - points)) / weights.sum(1, keepdims=True)
    return cv.resize(delta.reshape(64, 64, 2), (SIZE, SIZE), interpolation=cv.INTER_CUBIC)


class Portrait:
    def __init__(self, path, data, cache):
        img, xyz = detect(path, cache)
        mat, self.shape, pose = geometry(xyz)
        self.texture = cv.warpAffine(
            img, mat, (SIZE, SIZE), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REFLECT_101
        )
        self.uv = self.shape[KEYS] @ pose[:, :2] + ORIGIN
        self.grid = np.mgrid[:SIZE, :SIZE][::-1].transpose(1, 2, 0).astype(np.float32)
        with np.load(data, allow_pickle=False) as archive:
            self.row = {int(i): j for j, i in enumerate(archive['index'])}
            self.xyz = archive['xyz'].astype(np.float32) / 8
            self.mask = archive['mask']
            self.fade = archive['fade']
        self.neutral = geometry(self.xyz[self.row[713]])[1]
        self.count = 0

    def apply(self, image, i):
        if i not in self.row:
            return
        j = self.row[i]
        mat, target, pose = geometry(self.xyz[j])
        # 以模板的中性表情为原点，保留用户的五官比例、演员的目光和转头。
        mesh = target + (self.shape - self.neutral) * 0.72
        points = mesh[KEYS] @ pose[:, :2] + ORIGIN
        offsets = project(self.uv, points)
        color = cv.remap(
            self.texture, self.grid + offsets, None, cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT_101
        )
        base = cv.warpAffine(image, mat, (SIZE, SIZE), flags=cv.INTER_LINEAR)
        opacity = (
            cv.resize(self.mask[j], (SIZE, SIZE), interpolation=cv.INTER_LINEAR).astype(np.float32) / 255
        )
        # 限定到面部内侧，保留模板发丝、猫耳和挡在脸前的手。
        x, y = self.grid[:, :, 0] - 256, self.grid[:, :, 1] - 245
        opacity *= np.clip((1.0 - (x / 191) ** 2 - (y / 213) ** 2) * 4.0, 0.0, 1.0)
        reliable = (opacity > 0.86) & (base[:, :, 2] > 120) & (color[:, :, 2] > 95)
        if reliable.sum() < 400:
            return
        shift = cv.mean(base.astype(np.float32) - color, mask=reliable.astype(np.uint8))
        color = np.clip(color + np.clip(np.float32(shift[:3]), -46, 46) * 0.86, 0, 255)
        # 发丝、手指可能在面部分区的边界；仅将前景可见部分送回原始分辨率。
        opacity *= self.fade[j]
        inv = cv.invertAffineTransform(mat)
        corners = cv.transform(np.float32([[[0, 0], [0, 512], [512, 512], [512, 0]]]), inv)[0]
        x0, y0 = np.maximum(np.floor(corners.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(corners.max(0)).astype(int), image.shape[:2][::-1])
        if x1 <= x0 or y1 <= y0:
            return
        inv[:, 2] -= [x0, y0]
        wh = (int(x1 - x0), int(y1 - y0))
        patch = cv.warpAffine(color, inv, wh)
        alpha = cv.warpAffine(opacity, inv, wh)[:, :, None]
        roi = image[y0:y1, x0:x1]
        roi[:] = np.clip(roi + (patch - roi) * alpha + 0.5, 0, 255).astype(np.uint8)
        self.count += 1
