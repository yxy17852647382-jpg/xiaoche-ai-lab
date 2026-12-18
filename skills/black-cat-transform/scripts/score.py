"""按镜头节拍合成原创音轨。所有波形在本机生成。"""
import math
import wave
import numpy as np

RATE = 48000
BPM = 128
BEAT = 60 / BPM
BEATS = 26


def compose(path, duration):
    rng = np.random.default_rng(249)
    track = np.zeros((int(round(RATE * duration)), 2))
    tau = 2 * math.pi

    def put(beat, seconds, fn, gain, pan=0., attack=.004):
        start = round(beat * BEAT * RATE)
        count = min(round(seconds * RATE), len(track) - start)
        if count <= 0:
            return
        t = np.arange(count) / RATE
        env = np.minimum(1., t / attack) * np.clip((seconds - t) / .034, 0., 1.)
        s = fn(t) * env * gain
        track[start:start + count] += s[:, None] * np.sqrt([1 - pan, 1 + pan])

    def note(key, bright=0.):
        hz = 440 * 2 ** ((key - 69) / 12)
        def tone(t):
            phase = tau * hz * t + .12 * np.sin(tau * t * 4)
            return (np.sin(phase) + .2 * np.sin(phase * 2.01)
                    + bright * np.sin(phase * 3.003)) * np.exp(-(4.8 + bright * 17) * t)
        return tone

    def kick(t):
        return np.sin(tau * (48 * t + 2.8 * (1 - np.exp(-t * 39)))) * np.exp(-t * 11)

    def noise(t):
        n = rng.normal(size=len(t))
        return (n - np.roll(n, 1)) * np.exp(-t * 37)

    def sweep(t):
        air = np.convolve(rng.normal(size=len(t)), np.ones(13) / 13, mode='same')
        return air * np.sin(t * np.pi / .245) ** 2

    # 每两拍一组。跳远时留出停顿，换装落点为第八拍。
    roots = [45, 41, 43, 40, 45, 41, 43, 40, 45, 41, 43, 40, 45]
    lead = [81, 79, 76, 72, 69, 72, 76, 79, 81, 84, 83, 79, 76, 74, 72, 69]
    for i in range(BEATS):
        if i == 7:
            continue
        base = roots[i // 2]
        if not i % 2 or i >= 8:
            put(i, .31, kick, .67, attack=.001)
        if i % 2:
            put(i, .14, noise, .102, -.16, .001)
            put(i, .19, note(57), .115)
        put(i + .5, .08, noise, .052, .36, .001)
        if i >= 8:
            put(i + .75, .067, noise, .029, -.3, .001)
        put(i + .07, .38, note(base - 12), .30)
        put(i + .53, .20, note(base), .18)
        for j in [0, 1]:
            k = 2 * (i - 8) + j
            if i < 8 and j or k % 8 == 5:
                continue
            if i >= 24:
                key = [76, 79, 81, 93][k - 32]
            else:
                key = lead[k % 16] - (12 if i < 8 else 0)
            offset = i + j * .5
            put(offset, .32, note(key, .23), .19, .18 * (-1) ** i)
            put(offset + .365, .25, note(key, .19), .047, -.48 * (-1) ** i)
    for cue in (5.5, 8, 10.85, 12, 14.6, 16, 18, 21.8, 24.5):
        put(cue - .48, .245, sweep, .25)
    # 合成两声带滑音的猫叫，不使用采样文件。
    for start in (6.87, 23.78):
        def call(t):
            freq = 574 + 320 * np.sin(np.pi * np.minimum(1., t / .283)) - 296 * t
            phase = tau * np.cumsum(freq) / RATE
            return (np.sin(phase) + .28 * np.sin(phase * 2)) * np.sin(t * np.pi / .39) ** 1.55
        put(start, .39, call, .133, .13)
    fade = min(len(track), int(.135 * RATE))
    track[-fade:] *= np.linspace(1., 0., fade)[:, None]
    audio = .84 * np.tanh(1.12 * track)
    with wave.open(str(path), 'wb') as out:
        out.setparams((2, 2, RATE, len(audio), 'NONE', ''))
        out.writeframes((audio * 32767).astype('<i2').tobytes())
