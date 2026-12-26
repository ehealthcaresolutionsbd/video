"""Original sound effects, synthesised from scratch (no samples, no licences)."""
import numpy as np
SR = 48000
def _t(d): return np.arange(int(SR * d)) / SR
def _noise(n, seed=0): return np.random.default_rng(seed).normal(0, 1, n)
def _band(x, lo, hi):
    F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(F * np.exp(-(np.maximum(lo - f, 0) / (lo * .4 + 1)) ** 2) * np.exp(-(np.maximum(f - hi, 0) / (hi * .4)) ** 2), len(x))
def _sweep(t, f0, f1, curve=1.0): f = f0 + (f1 - f0) * (t / t[-1]) ** curve; return np.sin(2 * np.pi * np.cumsum(f) / SR)
def _bell(t, fs, d): return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d * (1 + i * .6)) / (1 + i) for i, f in enumerate(fs))

def make():
    s = {}
    t = _t(.55); env = np.sin(np.pi * (t / .55) ** .7) ** 2
    lo, hi = _band(_noise(len(t), 1), 200, 900), _band(_noise(len(t), 2), 1200, 5000); m = t / .55
    s["whoosh"] = (lo * (1 - m) + hi * m * .7) * env
    t = _t(.24); s["swish"] = _band(_noise(len(t), 3), 2500, 8000) * np.sin(np.pi * (t / .24) ** .6) ** 3
    t = _t(.14); s["pop"] = _sweep(t, 330, 900, .5) * np.exp(-t * 32) * np.minimum(t * 900, 1)
    t = _t(.42); s["hit"] = _sweep(t, 125, 44, .35) * np.exp(-t * 10) + .12 * _band(_noise(len(t), 4), 1500, 5000) * np.exp(-t * 90)
    t = _t(.05); s["click"] = _band(_noise(len(t), 5), 1800, 6000) * np.exp(-t * 170)
    t = _t(.07); s["tick"] = np.sin(2 * np.pi * 1500 * t) * np.exp(-t * 80) + .4 * _band(_noise(len(t), 6), 3000, 7000) * np.exp(-t * 200)
    t = _t(.9); s["ding"] = _bell(t, (1318.5, 1975.5, 2637), 6) * np.minimum(t * 700, 1)
    t = _t(.26); s["buzz"] = np.tanh(3 * np.sin(2 * np.pi * 155 * t) + np.sin(2 * np.pi * 164 * t)) * np.minimum(t * 200, 1) * np.exp(-t * 9)
    t = _t(.32); a = np.where(t < .09, np.sin(2 * np.pi * 780 * t), np.sin(2 * np.pi * 1170 * t)); s["message"] = a * np.exp(-np.where(t < .09, t, t - .09) * 18) * np.minimum(t * 500, 1)
    t = _t(1.0); s["riser"] = (_sweep(t, 180, 900, 2) * .4 + _band(_noise(len(t), 7), 900, 5000) * .3) * t ** 2 * np.minimum((1 - t) * 40, 1)
    t = _t(1.1); s["shimmer"] = _bell(t, (2093, 2637, 3136, 4186), 5) * np.minimum(t * 60, 1) + .15 * _band(_noise(len(t), 8), 5000, 11000) * np.exp(-t * 5)
    t = _t(.9); beat = lambda a, f: np.where(t > a, np.sin(2 * np.pi * f * (t - a) * (1 - .25 * (t - a))) * np.exp(-np.maximum(t - a, 0) * 17) * np.minimum(np.maximum(t - a, 0) * 120, 1), 0)
    s["heart"] = beat(0, 58) + .75 * beat(.27, 50)
    t = _t(2.4); s["boom"] = _sweep(t, 78, 30, .4) * np.exp(-t * 2.6) + .35 * _band(_noise(len(t), 9), 40, 260) * np.exp(-t * 3.2) + .10 * _band(_noise(len(t), 10), 900, 3500) * np.exp(-t * 16)
    t = _t(5.0); e = np.minimum(t / 1.4, 1) * np.minimum((5.0 - t) / 1.6, 1); s["drone"] = e * (np.sin(2 * np.pi * 55 * t) + .7 * np.sin(2 * np.pi * 55.6 * t) + .4 * np.sin(2 * np.pi * 82.4 * t) + .25 * _band(_noise(len(t), 11), 90, 420))
    return {k: (v / np.abs(v).max() * .9).astype(np.float32) for k, v in s.items()}

LEVEL = dict(whoosh=.16, swish=.07, pop=.20, hit=.42, click=.25, tick=.11, ding=.13, buzz=.10, message=.17, riser=.13, shimmer=.11, heart=.34, boom=.42, drone=.13)

def track(events, dur, gain=1.0):
    out = np.zeros(int(SR * dur) + SR * 2, np.float32); bank = make(); last = {}
    for t, n, g in sorted(events):
        if t < 0 or t > dur or t - last.get(n, -1) < .045: continue
        last[n] = t; a = bank[n]; i = int(t * SR); out[i:i + len(a)] += a * LEVEL[n] * g * gain
    return np.clip(out[:int(SR * dur)], -1, 1)
