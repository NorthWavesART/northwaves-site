"""Procedural textures, generated with numpy and saved through Blender's image API."""
import bpy, os, numpy as np
from wc_common import TEXTURES

rs = np.random.RandomState(7)

def fbm(n, octaves=5, base=4, seed=0, pers=0.5):
    """Seamless fractal noise 0..1 (FFT low-pass filtered white noise, periodic by construction)."""
    r = np.random.RandomState(seed)
    out = np.zeros((n, n)); amp = 1.0; tot = 0
    fx = np.fft.fftfreq(n)[:, None] * n; fy = np.fft.fftfreq(n)[None, :] * n
    for o in range(octaves):
        f = base * 2 ** o
        w = np.exp(-(fx ** 2 + fy ** 2) / (2 * f * f))
        x = np.real(np.fft.ifft2(np.fft.fft2(r.randn(n, n)) * w))
        x = (x - x.mean()) / (x.std() + 1e-9)
        out += x * amp; tot += amp; amp *= pers
    out /= tot
    return np.clip(out * 0.25 + 0.5, 0, 1)

def rgb(h):
    h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])

def save(name, img):
    """img: HxWx3 float sRGB 0..1, row 0 = top."""
    h, w = img.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(img[::-1], 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = os.path.join(TEXTURES, name + '.png')
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)

def speckle(n, seed, strength):
    r = np.random.RandomState(seed)
    return (r.rand(n, n) - 0.5) * strength

def colorize(v, lo, hi):
    return lo[None, None, :] * (1 - v[..., None]) + hi[None, None, :] * v[..., None]

def ground(name, lo, hi, n=512, seed=1, grain=0.08, base=6):
    v = fbm(n, 6, base, seed) + speckle(n, seed + 1, grain)
    save(name, colorize(np.clip(v, 0, 1), rgb(lo), rgb(hi)))

def pavers(name, n, cells, c1, c2, seed, joint=0.55, checker=False):
    v = fbm(n, 5, 8, seed) * 0.35 + speckle(n, seed, 0.06)
    cs = n // cells
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.random.RandomState(seed)
    tone = r.rand(cells, cells)
    if checker:
        tone = ((np.arange(cells)[:, None] + np.arange(cells)[None, :]) % 2) * 0.8 + tone * 0.2
    v = v + tone[yy // cs % cells, xx // cs % cells] * 0.5
    img = colorize(np.clip(v, 0, 1), rgb(c1), rgb(c2))
    j = ((xx % cs) < 2) | ((yy % cs) < 2)
    img[j] *= joint
    save(name, img)

def facade(name, style, n=1024, seed=3):
    """4 bays x 4 floors, neutral wall (tinted by the material colour). Returns emission mask."""
    r = np.random.RandomState(seed)
    wall = 0.86 + fbm(n, 5, 10, seed) * 0.12 + speckle(n, seed, 0.03)
    img = np.repeat(wall[..., None], 3, 2)
    yy, xx = np.mgrid[0:n, 0:n]
    bw, fh = n // 4, n // 4
    if style == 'brick':
        bh, bl = 8, 32
        row = yy // bh
        off = (row % 2) * (bl // 2)
        bx = (xx + off) % bl
        mortar = (yy % bh < 1) | (bx < 1)
        tone = r.rand(n // bh + 1, n // bl + 2)[row, ((xx + off) // bl) % (n // bl)]
        img *= (0.82 + tone * 0.2)[..., None]
        img[mortar] *= 0.8
    emis = np.zeros((n, n, 3))
    for fy in range(4):
        for bx_ in range(4):
            x0, y0 = bx_ * bw, fy * fh
            if style == 'office':
                wx0, wx1, wy0, wy1 = 10, bw - 10, 34, fh - 26
            elif style == 'brick':
                wx0, wx1, wy0, wy1 = 62, bw - 62, 52, fh - 60
            else:
                wx0, wx1, wy0, wy1 = 70, bw - 70, 60, fh - 70
            X0, X1, Y0, Y1 = x0 + wx0, x0 + wx1, y0 + wy0, y0 + wy1
            # frame
            fr = 5 if style != 'office' else 3
            img[Y0 - fr:Y1 + fr, X0 - fr:X1 + fr] = (0.93, 0.93, 0.92) if style != 'office' else (0.30, 0.32, 0.35)
            if style != 'office':
                img[Y1 + fr:Y1 + fr + 6, X0 - fr - 6:X1 + fr + 6] = 0.72   # sill
                img[Y1 + fr + 6:Y1 + fr + 12, X0 - fr - 4:X1 + fr + 4] *= 0.8  # sill shadow
            # glass: vertical sky-ish gradient
            g = np.linspace(0.34, 0.18, Y1 - Y0)[:, None]
            glass = np.stack([g * 0.80, g * 0.95, g * 1.12], -1) * np.ones((1, X1 - X0, 1))
            glass += (fbm(n, 3, 3, seed + 9)[Y0:Y1, X0:X1, None] - 0.5) * 0.10
            img[Y0:Y1, X0:X1] = glass
            mid = (X0 + X1) // 2
            if style == 'office':
                img[Y0:Y1, mid - 1:mid + 2] = (0.30, 0.32, 0.35)
            else:
                img[Y0:Y1, mid - 2:mid + 2] = 0.9
                my = Y0 + (Y1 - Y0) * 2 // 5
                img[my - 2:my + 2, X0:X1] = 0.9
            lit = r.rand()
            if lit < 0.42:
                warm = np.array([1.0, 0.82, 0.52]) if r.rand() < 0.75 else np.array([0.75, 0.88, 1.0])
                emis[Y0:Y1, X0:X1] = warm * (0.55 + 0.45 * r.rand())
                if r.rand() < 0.5:   # half-drawn blind
                    emis[Y0:Y0 + (Y1 - Y0) // 3, X0:X1] *= 0.45
    if style == 'office':
        for fy in range(4):  # spandrel band
            img[fy * fh:fy * fh + 22] *= 0.78
        for bx_ in range(4):
            img[:, bx_ * bw:bx_ * bw + 5] *= 0.8
    else:
        for fy in range(4):
            img[fy * fh:fy * fh + 5] *= 0.86
    save(name, img)
    e = emis.reshape(n // 2, 2, n // 2, 2, 3).mean((1, 3))
    save(name + '_e', e)

def shopfront(name, n=1024, h=512, seed=5):
    """4 bays x 1 ground floor (9.6 x 3.2 m): big panes, a door, signage band. Neutral, tinted."""
    r = np.random.RandomState(seed)
    wall = 0.80 + fbm(n, 5, 10, seed)[:h] * 0.14
    img = np.repeat(wall[..., None], 3, 2)
    emis = np.zeros((h, n, 3))
    bw = n // 4
    img[40:110] = img[40:110] * 0.0 + np.array([0.22, 0.24, 0.28])   # fascia band
    for b in range(4):
        x0 = b * bw
        X0, X1, Y0, Y1 = x0 + 18, x0 + bw - 18, 140, h - (10 if b == 1 else 70)
        img[Y0 - 6:Y1 + 6, X0 - 6:X1 + 6] = (0.16, 0.17, 0.19)
        g = np.linspace(0.30, 0.14, Y1 - Y0)[:, None]
        img[Y0:Y1, X0:X1] = np.stack([g * 0.85, g * 0.98, g * 1.1], -1) * np.ones((1, X1 - X0, 1))
        if b == 1:
            mid = (X0 + X1) // 2
            img[Y0:Y1, mid - 3:mid + 3] = (0.16, 0.17, 0.19)
            img[Y0 + 150:Y0 + 190, mid + 10:mid + 16] = 0.8
        emis[Y0:Y1, X0:X1] = np.array([1.0, 0.9, 0.7]) * (0.35 + 0.3 * r.rand())
        # fascia light strip
        emis[100:108, X0:X1] = (1.0, 0.95, 0.85)
    img[h - 60:] *= 0.8
    save(name, img)
    save(name + '_e', emis.reshape(h // 2, 2, n // 2, 2, 3).mean((1, 3)))

def build_all():
    ground('asphalt', '#2c2e32', '#4a4c51', seed=11, grain=0.16, base=12)
    ground('lot', '#404246', '#5e6166', seed=12, grain=0.14, base=6)
    ground('grass', '#2f5a20', '#6aa244', seed=13, grain=0.22, base=10)
    ground('sand', '#c2ad74', '#eadcae', seed=14, grain=0.12, base=8)
    ground('roof', '#4a4a4c', '#77777a', seed=15, grain=0.2, base=14)
    ground('concrete', '#8d8d89', '#b9b9b4', seed=16, grain=0.06, base=5)
    ground('water', '#1b5d83', '#2f86a8', n=256, seed=17, grain=0.02, base=4)
    pavers('pave', 512, 8, '#8b8b86', '#b4b4ae', 21)
    pavers('plaza', 512, 4, '#a09585', '#c4b9a9', 22, checker=True)
    # roof tiles
    n = 512
    yy, xx = np.mgrid[0:n, 0:n]
    v = 0.55 + 0.25 * np.abs(np.sin(xx / n * np.pi * 16)) - 0.25 * ((yy % 32) < 4) + speckle(n, 31, 0.08) + (fbm(n, 4, 6, 31) - 0.5) * 0.3
    save('roof_tile', colorize(np.clip(v, 0, 1), rgb('#5a2c20'), rgb('#b0583c')))
    # wood planks
    v = 0.5 + (fbm(n, 5, 20, 41) - 0.5) * 0.6 + 0.1 * np.sin(yy / n * np.pi * 64) - 0.3 * ((xx % 64) < 2)
    save('wood', colorize(np.clip(v, 0, 1), rgb('#5b3d22'), rgb('#a3794a'))[::2, ::2])
    facade('facade_office', 'office', seed=51)
    facade('facade_brick', 'brick', seed=52)
    facade('facade_stucco', 'stucco', seed=53)
    shopfront('shopfront')

if __name__ == '__main__':
    build_all()
