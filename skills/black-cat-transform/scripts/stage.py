"""以节拍控制摄影机、演员的十六个全身姿态以及独立的黑猫轨道。"""
import math
from bisect import bisect_right
from pathlib import Path

import cv2 as cv
import numpy as np

from score import BEAT, BEATS

cv.setNumThreads(1)
BASE = Path(__file__).resolve().parents[1]
STARTS = (0, 2.68, 4.23, 5.39, 7.32, 9.99, 10.77, 11.99,
          13.92, 15.99, 18.13, 20.22, 20.96, 21.91, 23.54, 24.51)
LABELS = ('抬眼', '低头', '蓄力', '腾空', '猫耳亮相', '提领', '扑镜', '回眸',
          '靴底遮镜', '托腮', '探爪', '收手', '转肩', '点脸', '低头握拳', '猫爪定格')


def read_image(filename):
    path = Path(filename)
    if not path.is_file() or path.stat().st_size > 40 * 1024**2:
        raise ValueError(f'图片不存在或超过 40 MB，请检查 {path.name}')
    pic = cv.imdecode(np.fromfile(path, dtype=np.uint8), cv.IMREAD_COLOR)
    if pic is None or min(pic.shape[:2]) < 128:
        raise ValueError(f'{path.name} 无法解码或短边小于 128 像素')
    return pic


def locate(parent, stem):
    choices = [p for p in parent.iterdir() if p.stem == stem and p.suffix.lower()
               in ('.jpg', '.jpeg', '.webp', '.png') and p.is_file()]
    if len(choices) != 1:
        raise ValueError(f'{parent.name} 中需要唯一一张 {stem}.png 或同名 JPG、WebP')
    return choices[0]


class Subject:
    """记录摄影棚里一个完整轮廓及其透明通道，内部的白色领口保留。"""

    def __init__(self, frame, label):
        grey = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        h, w = grey.shape
        silhouette = np.uint8(grey < 237)
        radius = max(5, min(h, w) // 26) | 1
        shape = cv.getStructuringElement(cv.MORPH_ELLIPSE, (radius, radius))
        silhouette = cv.morphologyEx(silhouette, cv.MORPH_CLOSE, shape)
        _, indexes, boxes, _ = cv.connectedComponentsWithStats(silhouette, 8)
        areas = boxes[1:, cv.CC_STAT_AREA]
        if not len(areas) or areas.max() < .05 * w * h or np.mean(grey > 240) < .15:
            raise ValueError(f'{label} 找不到白底上的完整主体，请单独重做这一页')
        main = areas.argmax() + 1
        x, y, width, height, _ = boxes[main]
        if height < .37 * h or width < .14 * w or np.sum(areas > .24 * areas.max()) > 1:
            raise ValueError(f'{label} 主体过小或一格多人，请按两行两列重新生成')
        connected = cv.dilate(np.uint8(indexes == main), np.ones((9, 9), np.uint8))
        # 保留轮廓范围内的眼睛、白色衣领和衣服图案。
        alpha = np.clip((248. - grey.astype(np.float32)) / 34, 0, 1) * connected
        holes = np.uint8(grey > 221)
        _, lab, stats, _ = cv.connectedComponentsWithStats(holes, 8)
        internal = ((stats[:, 0] > 0) & (stats[:, 1] > 0)
                    & (stats[:, 0] + stats[:, 2] < w) & (stats[:, 1] + stats[:, 3] < h))
        internal[0] = False
        alpha[internal[lab]] = 1
        alpha = cv.GaussianBlur(alpha, (3, 3), .47)
        self.rgba = np.dstack((frame, np.uint8(alpha * 255)))
        self.width, self.height = int(width), int(height)
        self.center = (x + width * .5, y + height * .5)

    def draw(self, target, x, y, height, radians, fit=0):
        # 四周的猫和主角在同一机位下独立透视。每个姿态只做刚体旋转与等比投影。
        H, W = target.shape[:2]
        mag = height / self.height
        co, si = math.cos(radians), math.sin(radians)
        if fit:
            span = self.width * abs(co) + self.height * abs(si)
            mag = min(mag, W * fit / span)
        h, w = self.rgba.shape[:2]
        rx, ry = abs(co) * w + abs(si) * h, abs(si) * w + abs(co) * h
        cx, cy = self.center
        dx = x - mag * (co * cx - si * cy)
        dy = y - mag * (si * cx + co * cy)
        mx, my = dx + mag * (co*w - si*h)/2, dy + mag * (si*w + co*h)/2
        x0, x1 = max(0, int(mx-mag*rx/2)-1), min(W, int(mx+mag*rx/2)+2)
        y0, y1 = max(0, int(my-mag*ry/2)-1), min(H, int(my+mag*ry/2)+2)
        if x0 >= x1 or y0 >= y1:
            return
        camera = np.float32([[mag*co, -mag*si, dx-x0], [mag*si, mag*co, dy-y0]])
        patch = cv.warpAffine(self.rgba, camera, (x1-x0, y1-y0), flags=cv.INTER_LINEAR)
        view = target[y0:y1, x0:x1]
        a = patch[:, :, 3]
        solid = a == 255
        cv.copyTo(patch[:, :, :3], np.uint8(solid), view)
        boundary = (a > 0) & ~solid
        coverage = a[boundary, None] / 255.
        view[boundary] = (view[boundary] * (1-coverage) + patch[boundary, :3] * coverage)


def panels(path):
    sheet = read_image(path)
    h, w = sheet.shape[:2]
    if min(h, w) < 600 or not .47 <= w/h <= 1.13:
        raise ValueError(f'{path.name} 需要短边至少 600 像素的竖版或方形四格图')
    cells = []
    for row in range(2):
        for col in range(2):
            cut = sheet[h*row//2:h*(row+1)//2, w*col//2:w*(col+1)//2]
            cells.append(Subject(cut, f'{path.name} 第 {len(cells)+1} 格'))
    return cells


def smooth(x):
    t = max(0., min(1., x))
    return t*t*(3.-2.*t)


def curve(x, *keys):
    for (a, u), (b, v) in zip(keys, keys[1:]):
        if x <= b:
            return u + (v-u)*smooth((x-a)/(b-a))
    return keys[-1][1]


def beats(i):
    return STARTS[i], STARTS[i+1] if i+1 < len(STARTS) else BEATS


def blocking(index, beat):
    """距离按画幅高度的倒数计算，蹲起段采用重力抛物线。"""
    a, b = beats(index)
    t = (beat-a)/(b-a)
    x, y, size, angle = .5, .509, .65, 0.
    if index < 3:
        x += .021*math.sin(beat*1.22)
        angle = .094 * math.cos(.99*beat)
        size = curve(beat,(0,.61),(1.25,.693),(2.8,.644),(4.17,.683),(4.84,.60),(5.39,.79))
        y += .064*math.exp(-((beat-4.84)/.39)**2)-.077*smooth((beat-4.9)/.5)
    elif index == 3:
        y = .432 - .26*t + .61*t*t
        size = curve(t,(0,.79),(.23,.83),(.77,.106),(1,.079))
        angle = -.14 + .48*t
    elif index == 4:
        entry = smooth(t/.235)
        size = .078 + .815*entry + .055*math.exp(-((t-.24)/.07)**2) + .022*math.cos(10*t)
        y = .78-.286*entry
        angle = .16-.256*entry+.093*math.sin(7*t)
    else:
        # 各姿态的镜头起点、近景高度、旋转起止角度。
        h0, h1, r0, r1 = (
            (.38,.53,.23,-.04), (.56,.878,-.24,.06), (.32,.87,-.56,.045),
            (.42,1.76,.04,-.09), (.40,.87,.40,-.12), (.48,.89,-.19,.025),
            (.78,.58,.05,.24), (.41,.72,.46,-.10), (.54,.82,-.25,.08),
            (.41,.53,-.11,.05), (.56,.91,.13,-.03)
        )[index-5]
        p = smooth(t/.51)
        size = h0 + (h1-h0)*p + .029*math.sin(2*math.pi*t)
        angle = r0+(r1-r0)*smooth(t/.7)+.04*math.sin(5*t)
        x += .026*math.sin(beat*2)
        y += .016*math.cos(beat*3)
        if index == 8:
            # 抬靴时把前脚的鞋底对准镜头。
            x += .24*p
            y -= .33*p
        if index == 10:
            y -= .104*(1-p)
    return x, y, max(.052,size), angle


class Stage:
    def __init__(self, sheets, width, height):
        self.width, self.height = width, height
        self.poses = [actor for path in sheets for actor in panels(path)]
        self.cats = panels(BASE / 'assets' / 'cats.png')
        self.background = np.full((height, width, 3), 255, np.uint8)

    def orbit(self, frame, beat):
        if beat < 6.28:
            return
        W, H = self.width, self.height
        progress = smooth((beat-6.28)/1.14)
        sector = max(0, (beat - 8) / 2)
        spin = math.floor(sector) + smooth(((sector % 1)-.78)/.22)
        items = []
        for i in range(5):
            angle = -math.pi/2 + (i+.46*spin)*2*math.pi/5 + .07*math.sin(beat*1.9+i)
            # 五只猫在镜头外圈沿椭圆运行，纵深改变大小和遮挡顺序。
            z = 1.74 + .27*math.cos(beat*.8+i*1.5)
            scale = (1.77 / z) * (.14+.86*progress)
            x = .5 + .588*math.cos(angle)*progress
            y = .5 + .529*math.sin(angle)*progress + .235*(1-progress)
            x += .035*math.sin(i*4+beat*2.)*progress
            y += .029*math.cos(i*2+beat*1.7)*progress
            tilt = angle + math.pi/2 + .24*math.sin(beat+i)
            items.append((z, i, x, y, (.204+.025*(i%3))*scale, tilt))
        for _, i, x, y, height, tilt in sorted(items, reverse=True):
            self.cats[(0,2,1,3,0)[i]].draw(frame, x*W, y*H, height*H, tilt)

    def frame(self, seconds):
        beat = seconds / BEAT
        i = min(len(STARTS)-1,bisect_right(STARTS,beat)-1)
        W, H = self.width, self.height
        out = self.background.copy()
        self.orbit(out, beat)
        for k in (i+1, i):
            if k >= len(self.poses):
                continue
            a, b = beats(k)
            if k != i and (a-beat > .38 or k not in (5,7,9,10,12,14)):
                continue
            x, y, size, roll = blocking(k, max(beat,a))
            if k in (5,7,9,10,12,14):
                side = 1 if k in (7,10,14) else -1
                amount = 1-smooth((beat-a+.38)/.52)
                x += side*.97*amount
                y -= .61*amount
                roll += side*.68*amount
            if k+1 in (5,7,9,10,12,14):
                side = -1 if k+1 in (7,10,14) else 1
                amount = smooth((beat-b+.33)/.33)
                x += side*1.04*amount
                y += .69*amount
                roll += side*.60*amount
            self.poses[k].draw(out, x*W, y*H, size*H, roll, fit=0 if k==8 else 1.04)
        return out
