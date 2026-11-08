"""Synthesise the video's original soundtrack with numpy: a slow pad in D minor, a soft low
pulse under the data scenes and a quiet bell at each scene change. No samples, no third-party audio.

  uv run python video/audio.py OUT.wav
"""
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import SCENES, START, TOTAL  # noqa: E402

P0, P1 = float(START["chart"]), float(START["meaning"])  # the pulse runs under the data scenes

SR = 48000
DUR = TOTAL
rng = np.random.default_rng(73)  # fixed seed: the same file every run


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


# i - VI - III - VII in D minor, voiced low and open
CHORDS = [
    [50, 57, 62, 65, 69, 76],   # Dm add9 colour on top (E5)
    [46, 53, 58, 62, 65, 72],   # Bb maj
    [41, 48, 53, 57, 60, 67],   # F maj (add9 colour)
    [48, 55, 60, 64, 67, 74],   # C maj add9
]
CHORD_LEN = 8.0


def pad(t):
    out = np.zeros((2, t.size))
    n_chords = int(np.ceil(DUR / CHORD_LEN)) + 1
    for k in range(n_chords):
        start = k * CHORD_LEN - 1.5
        env = np.clip((t - start) / 2.5, 0, 1) * np.clip((start + CHORD_LEN + 3.0 - t) / 2.5, 0, 1)
        env = np.sin(env * np.pi / 2) ** 2
        idx = np.nonzero(env > 0)[0]
        if idx.size == 0:
            continue
        tt = t[idx]
        for j, m in enumerate(CHORDS[k % len(CHORDS)]):
            f = hz(m)
            amp = 0.11 / (1 + 0.35 * j)
            for ch, det in ((0, -0.18), (1, 0.21)):
                ph = rng.uniform(0, 2 * np.pi)
                trem = 1 + 0.08 * np.sin(2 * np.pi * (0.07 + 0.013 * j) * tt + ph)
                s = np.sin(2 * np.pi * (f + det) * tt + ph) + 0.18 * np.sin(2 * np.pi * 2 * (f + det) * tt + ph)
                out[ch, idx] += amp * env[idx] * trem * s
    return out


def pulse(t):
    """Soft low D at 72 bpm, only under the data scenes (chart to map)."""
    out = np.zeros(t.size)
    beat = 60 / 72
    f = hz(38)
    for b in np.arange(P0, P1, beat):
        i0 = int(b * SR)
        n = int(1.2 * SR)
        tt = np.arange(n) / SR
        env = (1 - np.exp(-tt / 0.012)) * np.exp(-tt / 0.28)
        seg = 0.16 * env * np.sin(2 * np.pi * f * tt)
        out[i0:i0 + n] += seg[: max(0, min(n, t.size - i0))]
    gate = np.clip((t - P0) / 3, 0, 1) * np.clip((P1 - t) / 3, 0, 1)
    return out * gate


def bells(t):
    out = np.zeros((2, t.size))
    notes = [74, 77, 81, 76, 74, 72, 69, 74]
    for k, (_, a, _) in enumerate(SCENES):
        if a == 0:
            continue
        i0 = int(a * SR)
        n = int(3.0 * SR)
        tt = np.arange(n) / SR
        f = hz(notes[k % len(notes)])
        env = (1 - np.exp(-tt / 0.004)) * np.exp(-tt / 0.9)
        s = 0.05 * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.76 * f * tt) * np.exp(-tt / 0.3))
        m = max(0, min(n, t.size - i0))
        pan = 0.35 if k % 2 else 0.65
        out[0, i0:i0 + m] += s[:m] * (1 - pan) * 2
        out[1, i0:i0 + m] += s[:m] * pan * 2
    return out


def reverb(x, seconds=2.2):
    n = int(seconds * SR)
    tt = np.arange(n) / SR
    out = np.empty_like(x)
    size = 1 << int(np.ceil(np.log2(x.shape[1] + n)))
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-tt / 0.55)
        ir[0] = 0
        ir /= np.sqrt(np.sum(ir ** 2))
        wet = np.fft.irfft(np.fft.rfft(x[ch], size) * np.fft.rfft(ir, size), size)[: x.shape[1]]
        out[ch] = 0.72 * x[ch] + 0.28 * wet
    return out


def main():
    out = Path(sys.argv[1])
    t = np.arange(int(DUR * SR)) / SR
    mix = pad(t) + pulse(t)[None, :] + bells(t)
    mix = reverb(mix)
    fade = np.clip(t / 2.5, 0, 1) * np.clip((DUR - t) / 5.0, 0, 1)
    mix *= fade
    peak = np.max(np.abs(mix))
    mix *= 10 ** (-14 / 20) / peak          # peak at -14 dBFS: present but low under reading
    rms = 20 * np.log10(np.sqrt(np.mean(mix ** 2)))
    pcm = (np.clip(mix.T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"{out}: {DUR:.1f} s, peak -14.0 dBFS, rms {rms:.1f} dBFS")


if __name__ == "__main__":
    main()
