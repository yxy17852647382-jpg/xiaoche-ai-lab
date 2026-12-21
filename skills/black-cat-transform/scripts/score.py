"""按镜头节拍合成原创音轨。所有波形在本机生成。"""

import math
import wave

import numpy as np

RATE = 48000
BPM = 128
BEAT = 60 / BPM
BEATS = 26


def compose(path, duration, pure=False):
    rng = np.random.default_rng(249)
    track = np.zeros((round(RATE * duration), 2))
    tau = 2 * math.pi

    def put(beat, seconds, fn, gain, pan=0.0, attack=0.004):
        start = round(beat * BEAT * RATE)
        count = min(round(seconds * RATE), len(track) - start)
        if count <= 0:
            return
        t = np.arange(count) / RATE
        env = np.minimum(1.0, t / attack) * np.clip((seconds - t) / 0.034, 0.0, 1.0)
        s = fn(t) * env * gain
        track[start : start + count] += s[:, None] * np.sqrt([1 - pan, 1 + pan])

    def note(key, bright=0.0):
        hz = 440 * 2 ** ((key - 69) / 12)

        def tone(t):
            phase = tau * hz * t + 0.12 * np.sin(tau * t * 4)
            return (np.sin(phase) + 0.2 * np.sin(phase * 2.01) + bright * np.sin(phase * 3.003)) * np.exp(
                -(4.8 + bright * 17) * t
            )

        return tone

    def kick(t):
        return np.sin(tau * (48 * t + 2.8 * (1 - np.exp(-t * 39)))) * np.exp(-t * 11)

    def noise(t):
        n = rng.normal(size=len(t))
        return (n - np.roll(n, 1)) * np.exp(-t * 37)

    def sweep(t):
        air = np.convolve(rng.normal(size=len(t)), np.ones(13) / 13, mode='same')
        return air * np.sin(t * np.pi / 0.245) ** 2

    # 每两拍一组。跳远时留出停顿，换装落点为第八拍。
    roots = [45, 41, 43, 40, 45, 41, 43, 40, 45, 41, 43, 40, 45]
    lead = [81, 79, 76, 72, 69, 72, 76, 79, 81, 84, 83, 79, 76, 74, 72, 69]
    for i in range(BEATS):
        if i == 7:
            continue
        base = roots[i // 2]
        if not i % 2 or i >= 8:
            put(i, 0.31, kick, 0.67, attack=0.001)
        if i % 2:
            put(i, 0.14, noise, 0.102, -0.16, 0.001)
            put(i, 0.19, note(57), 0.115)
        put(i + 0.5, 0.08, noise, 0.052, 0.36, 0.001)
        if i >= 8:
            put(i + 0.75, 0.067, noise, 0.029, -0.3, 0.001)
        put(i + 0.07, 0.38, note(base - 12), 0.30)
        put(i + 0.53, 0.20, note(base), 0.18)
        for j in [0, 1]:
            k = 2 * (i - 8) + j
            if i < 8 and j or k % 8 == 5:
                continue
            if i >= 24:
                key = [76, 79, 81, 93][k - 32]
            else:
                key = lead[k % 16] - (12 if i < 8 else 0)
            offset = i + j * 0.5
            put(offset, 0.32, note(key, 0.23), 0.19, 0.18 * (-1) ** i)
            put(offset + 0.365, 0.25, note(key, 0.19), 0.047, -0.48 * (-1) ** i)
    for cue in (5.5, 8, 10.85, 12, 14.6, 16, 18, 21.8, 24.5):
        put(cue - 0.48, 0.245, sweep, 0.25)
    # 合成两声带滑音的猫叫，不使用采样文件。
    for start in (6.87, 23.78):

        def call(t):
            freq = 574 + 320 * np.sin(np.pi * np.minimum(1.0, t / 0.283)) - 296 * t
            phase = tau * np.cumsum(freq) / RATE
            return (np.sin(phase) + 0.28 * np.sin(phase * 2)) * np.sin(t * np.pi / 0.39) ** 1.55

        put(start, 0.39, call, 0.133, 0.13)
    if pure:
        # 给纯享表演的抬眼、回头、落靴和猫爪落点加短促的低鼓和拨弦。
        def bass(key):
            hz = 440 * 2 ** ((key - 69) / 12)

            def pluck(t):
                ph = tau * hz * t
                return np.tanh(1.4 * np.sin(ph) + 0.6 * np.sin(ph * 2) + 0.23 * np.sin(ph * 3)) * np.exp(
                    -8 * t
                )

            return pluck

        def paw(t):
            phrase = tau * (t * 224 + 11 * (1 - np.exp(-t * 27)))
            return np.sin(phrase + 1.2 * np.sin(2 * phrase)) * np.exp(-23 * t)

        for i in range(26):
            if i in (6, 7):
                continue
            if i >= 8:
                put(i + 0.30, 0.14, bass(roots[i // 2]), 0.16, 0.06)
                put(i + 0.54, 0.19, bass(roots[i // 2] + 7), 0.14, -0.1)
                for step in (3, 7, 10):
                    put(i + 0.50, 0.115, note(roots[i // 2] + 12 + step, 0.15), 0.047, (step - 6) * 0.105)
            if i % 2:
                for k in range(3):
                    put(i + k * 0.024, 0.093, noise, 0.058, 0.11 * k, 0.001)
        for k, n in enumerate((12, 67, 110, 135, 222, 308, 365, 421, 475, 536, 589, 645, 704)):
            beat = n / (59.94 * BEAT)
            put(beat, 0.176, paw, 0.125, (-1) ** k * 0.23)
        put(421 / (59.94 * BEAT), 0.4, kick, 0.73, attack=0.001)
        put(7.02, 0.39, call, 0.145, -0.15)

    fade = min(len(track), int(0.135 * RATE))
    track[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    audio = 0.84 * np.tanh(1.12 * track)
    with wave.open(str(path), 'wb') as out:
        out.setparams((2, 2, RATE, len(audio), 'NONE', ''))
        out.writeframes((audio * 32767).astype('<i2').tobytes())
