"""The background of the two glass looks: folds of silk in soft light, computed. Needs numpy and Pillow. python web/silk.py web/src"""
import sys
import numpy as np
from PIL import Image

W, H = 2560, 1600
hexa = lambda s: np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255
x, y = np.meshgrid(np.linspace(0, 1.6, W, dtype=np.float32), np.linspace(0, 1, H, dtype=np.float32))
s = np.sin


def folds(turn, p):
    c, d = np.cos(turn), np.sin(turn)
    u, v = x * c + y * d, -x * d + y * c
    u2 = u + .16 * s(2.1 * v + p) + .07 * s(4.3 * v - 1.3 * u + 2 * p)
    v2 = v + .20 * s(1.7 * u + 1.1 * p) + .08 * s(3.9 * u + 2.2 * v + p)
    ridge = lambda t, sharp: np.exp(sharp * (s(t) - 1))  # a narrow crest and a wide valley, as cloth falls
    h = .62 * ridge(6.2 * v2 + 1.5 * u2 + p, 1.5) + .34 * ridge(11.5 * v2 - 2.6 * u2 + 2.4 * p, 2.0) + .16 * ridge(19 * v2 + 3.1 * u2 + .7 * p, 1.6)
    return u2, v2, h


def paint(stops, turn, p, dark, light, gloss, seed):
    u, v, h = folds(turn, p)
    gy, gx = np.gradient(h, 1 / H, 1 / H)
    n = 1 / np.sqrt(1 + (gx * .17) ** 2 + (gy * .17) ** 2)
    nx, ny = -gx * .17 * n, -gy * .17 * n
    lit = np.clip(nx * -.42 + ny * -.62 + n * .66, 0, 1)
    shine = np.clip(nx * -.30 + ny * -.52 + n * .80, 0, 1) ** 26
    t = (v - v.min()) / (v.max() - v.min()) * .72 + .28 * (u - u.min()) / (u.max() - u.min()) + .05 * h
    t = np.clip((t - t.min()) / (t.max() - t.min()), 0, 1)
    at, cols = np.array([a for a, _ in stops]), np.array([hexa(b) for _, b in stops])
    img = np.stack([np.interp(t, at, cols[:, i]) for i in range(3)], -1).astype(np.float32)
    k = np.clip((lit - .28) / .62, 0, 1)[..., None]
    k = k * k * (3 - 2 * k)
    img = img * (hexa(dark) * (1 - k) + light * k) + (gloss * shine)[..., None]  # a shadow is a deeper colour, not grey
    img += np.random.default_rng(seed).normal(0, .004, h.shape).astype(np.float32)[..., None]
    return Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype("uint8"))


CLEAR = paint([(0, "eef5f9"), (.20, "c6e0ee"), (.40, "8cc6da"), (.53, "cfe0e4"), (.63, "ffd9c0"), (.75, "ffb595"), (.86, "a5d2e0"), (1, "e6f1f6")], .50, .9, "a9bccb", 1.0, .10, 1)
SMOKE = paint([(0, "0d1d27"), (.26, "134250"), (.46, "1f7482"), (.58, "245563"), (.68, "9c4d33"), (.77, "d9774c"), (.86, "1a5566"), (1, "0b1a22")], .50, .9, "2a3440", 1.06, .07, 2)
for name, im in (("clear", CLEAR), ("smoke", SMOKE)):
    im.save(f"{sys.argv[1]}/town-{name}.webp", quality=95, method=6)
    im.resize((204, 128), Image.LANCZOS).crop((0, 12, 204, 116)).save(f"{sys.argv[1]}/small-{name}.webp", quality=86, method=6)
