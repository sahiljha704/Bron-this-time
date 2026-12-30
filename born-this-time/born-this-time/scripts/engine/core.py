"""Low level: SVG rasterising, hand-inked paths, palettes, fast compositor."""
import functools, io, math, os, random
from collections import OrderedDict
import numpy as np, cv2, resvg_py
from PIL import Image

W, H, FPS, PAD = 1080, 1920, 30, 140
INK = "#0b0d0a"
cv2.setNumThreads(1)

THEMES = {
    "green":   ["#060a05", "#0f190c", "#1a2a15", "#2a3c22", "#3f5035", "#5a6750", "#7b856f", "#a0a893", "#c6ccba", "#eef1e4"],
    "blue":    ["#05070d", "#0b1220", "#131f34", "#20314c", "#334763", "#4d607c", "#6f8099", "#98a6ba", "#c2ccda", "#ecf0f6"],
    "sepia":   ["#0b0704", "#1a1109", "#2b1d10", "#43301c", "#5c462d", "#776044", "#948063", "#b4a387", "#d5c8ae", "#f4ecd8"],
    "crimson": ["#0c0505", "#1c0b0b", "#2f1313", "#471f1e", "#60302d", "#7b4a45", "#976a63", "#b7928a", "#d8bfb7", "#f6e9e4"],
    "slate":   ["#07080a", "#111418", "#1d2228", "#2c333b", "#414a53", "#5c666f", "#7c858d", "#a1a9af", "#c8cdd1", "#eef0f2"],
}
GREY = ["#141613", "#262a24", "#3c4138", "#555b50", "#6f756a", "#8a9084", "#a5aa9e", "#c0c4b8", "#dce0d3", "#f4f6ec"]
G = GREY


class Ctx:
    """Render settings shared by all modules (set once per process)."""
    scale = 1.0
    theme = "green"
    accent = "#5cf52c"


def P(i):
    return THEMES[Ctx.theme][max(0, min(9, int(i)))]


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    x, y = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(int(p + (q - p) * t) for p, q in zip(x, y))


# ------------------------------------------------------------------ ink paths
def rough(pts, closed=True, smooth=True, j=1.6, seed=1):
    R = random.Random(seed)
    n, out = len(pts), []
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = [pts[(i + k) % n] if closed else pts[max(0, min(n - 1, i + k))] for k in (-1, 0, 1, 2)]
        m = max(2, int(math.dist(p1, p2) / 18))
        for q in range(m):
            u = q / m
            if smooth:
                x, y = [.5 * (2 * p1[d] + (p2[d] - p0[d]) * u + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * u * u
                              + (3 * p1[d] - p0[d] - 3 * p2[d] + p3[d]) * u ** 3) for d in (0, 1)]
            else:
                x, y = [p1[d] + (p2[d] - p1[d]) * u for d in (0, 1)]
            out.append((x + R.uniform(-j, j), y + R.uniform(-j, j)))
    if not closed:
        out.append(pts[-1])
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in out) + (" Z" if closed else "")


def shape(pts, fill, sw=6, seed=1, smooth=True, j=1.6, op=1, closed=True):
    s = f' stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"' if sw else ""
    return f'<path d="{rough(pts, closed, smooth, j, seed)}" fill="{fill}" opacity="{op}"{s}/>'


def line(pts, sw=4, col=INK, seed=2, op=1, smooth=True):
    return (f'<path d="{rough(pts, False, smooth, 1.0, seed)}" fill="none" stroke="{col}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" opacity="{op}"/>')


def box(x, y, w, h, fill, sw=5, seed=3, op=1):
    return shape([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fill, sw, seed, False, 1.4, op)


def circle(x, y, r, fill, sw=0, op=1):
    s = f' stroke="{INK}" stroke-width="{sw}"' if sw else ""
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" opacity="{op}"{s}/>'


def ellipse(x, y, rx, ry, fill, sw=0, op=1):
    s = f' stroke="{INK}" stroke-width="{sw}"' if sw else ""
    return f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" opacity="{op}"{s}/>'


def grad(id_, stops, kind="linear", attrs='x1="0" y1="0" x2="0" y2="1"'):
    s = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    if kind == "radial":
        return f'<defs><radialGradient id="{id_}">{s}</radialGradient></defs>'
    return f'<defs><linearGradient id="{id_}" {attrs}>{s}</linearGradient></defs>'


def mirror(pts, cx=0):
    return [(2 * cx - x, y) for x, y in pts]


# ------------------------------------------------------------------ sprites
class Sprite:
    """Premultiplied RGBA image plus an anchor point (in pixels)."""

    def __init__(self, arr, ax=0.0, ay=0.0):
        self.a, self.ax, self.ay = arr, ax, ay

    @property
    def w(self):
        return self.a.shape[1]

    @property
    def h(self):
        return self.a.shape[0]


def premultiply(rgba):
    out = rgba.copy()
    al = rgba[..., 3:4].astype(np.uint16)
    out[..., :3] = ((rgba[..., :3].astype(np.uint16) * al + 127) // 255).astype(np.uint8)
    return out


def raster(body, x0, y0, w, h, anchor=(0, 0), scale=None):
    """Rasterise SVG `body` over the design-space window (x0,y0,w,h)."""
    s = Ctx.scale if scale is None else scale
    pw, ph = max(1, int(round(w * s))), max(1, int(round(h * s)))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw}" height="{ph}" '
           f'viewBox="{x0} {y0} {w} {h}" preserveAspectRatio="none">{body}</svg>')
    png = bytes(resvg_py.svg_to_bytes(svg_string=svg))
    arr = np.array(Image.open(io.BytesIO(png)).convert("RGBA"))
    return Sprite(premultiply(arr), (anchor[0] - x0) * s, (anchor[1] - y0) * s)


def from_pil(im, ax=0, ay=0):
    return Sprite(premultiply(np.array(im.convert("RGBA"))), ax, ay)


# ------------------------------------------------------------------ compositor
class Camera:
    def __init__(self, zoom=1.0, dx=0.0, dy=0.0, rot=0.0):
        self.zoom, self.dx, self.dy, self.rot = zoom, dx, dy, rot


def blend(frame, src, x, y):
    """Blend premultiplied RGBA `src` onto RGB `frame` with top-left at (x,y) px."""
    fh, fw = frame.shape[:2]
    sh_, sw_ = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(fw, x + sw_), min(fh, y + sh_)
    if x1 <= x0 or y1 <= y0:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    d = frame[y0:y1, x0:x1]
    inv = cv2.cvtColor(255 - s[..., 3], cv2.COLOR_GRAY2RGB)
    frame[y0:y1, x0:x1] = cv2.add(cv2.multiply(d, inv, scale=1 / 255), s[..., :3])


def draw(frame, spr, x, y, scale=1.0, rot=0.0, alpha=1.0, flip=False, cam=None, depth=1.0, sy=None):
    """Draw `spr` with its anchor at design-space (x,y), through a parallax camera."""
    if alpha <= 0.004:
        return
    S = Ctx.scale
    px, py = x * S, y * S
    sx, sy = scale, scale if sy is None else scale * sy
    if cam is not None:
        z = 1 + (cam.zoom - 1) * depth
        cx, cy = W * S / 2, H * S * .46
        px = cx + (px - cx - cam.dx * S * depth) * z
        py = cy + (py - cy - cam.dy * S * depth) * z
        sx, sy = sx * z, sy * z
        if cam.rot:
            a = math.radians(cam.rot)
            qx, qy = px - cx, py - cy
            px, py = cx + qx * math.cos(a) - qy * math.sin(a), cy + qx * math.sin(a) + qy * math.cos(a)
            rot -= cam.rot
    src = spr.a
    if alpha < 1:
        src = cv2.multiply(src, (alpha,) * 4)
    if flip:
        sx = -sx
    if abs(sx - 1) < 1e-3 and abs(sy - 1) < 1e-3 and abs(rot) < 1e-3:
        blend(frame, src, int(round(px - spr.ax)), int(round(py - spr.ay)))
        return
    a = math.radians(-rot)
    ca, sa = math.cos(a), math.sin(a)
    M = np.array([[ca * sx, -sa * sy, 0], [sa * sx, ca * sy, 0]], np.float64)
    M[:, 2] = (px, py) - M[:, :2] @ (spr.ax, spr.ay)
    cor = np.array([[0, 0], [spr.w, 0], [spr.w, spr.h], [0, spr.h]], np.float64) @ M[:, :2].T + M[:, 2]
    fh, fw = frame.shape[:2]
    x0, y0 = np.floor(cor.min(0)).astype(int)
    x1, y1 = np.ceil(cor.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(fw, x1), min(fh, y1)
    if x1 <= x0 or y1 <= y0:
        return
    M[:, 2] -= (x0, y0)
    warped = cv2.warpAffine(src, M, (int(x1 - x0), int(y1 - y0)), flags=cv2.INTER_LINEAR)
    blend(frame, warped, int(x0), int(y0))


def ease(x, kind="out"):
    x = min(1.0, max(0.0, x))
    if kind == "out":
        return 1 - (1 - x) ** 3
    if kind == "inout":
        return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
    if kind == "back":
        c = 1.9
        return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
    return x


_CACHE, _USED = OrderedDict(), [0]
CACHE_LIMIT = int(os.environ.get("BTT_CACHE_MB", 800)) * 1_000_000


def _bytes(v):
    if isinstance(v, Sprite):
        return v.a.nbytes
    if isinstance(v, tuple):
        return sum(_bytes(x) for x in v)
    return 10_000


def cached(fn):
    """Least-recently-used cache limited by memory, shared by all sprite makers."""
    @functools.wraps(fn)
    def wrap(*args):
        key = (fn.__module__, fn.__name__, args, Ctx.scale, Ctx.theme, Ctx.accent)
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
        v = _CACHE[key] = fn(*args)
        _USED[0] += _bytes(v)
        while _USED[0] > CACHE_LIMIT and len(_CACHE) > 8:
            _USED[0] -= _bytes(_CACHE.popitem(last=False)[1])
        return v
    return wrap
