"""Effects, overlays, transitions, the globe opening and the phone-search ending."""
import functools, json, math, random
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from .core import (W, H, Ctx, P, G, INK, cached, raster, draw, blend, from_pil, Sprite, ease, rgb, mix,
                   shape, line, circle, ellipse, box, premultiply)

ASSETS = Path(__file__).resolve().parents[2] / "assets"
F_HAND = str(ASSETS / "fonts" / "PatrickHand-Regular.ttf")
F_SERIF = str(ASSETS / "fonts" / "CrimsonText-SemiBold.ttf")
FX, OVERLAYS, TRANSITIONS = {}, {}, {}


def fx(fn):
    FX[fn.__name__] = fn
    return fn


def overlay(fn):
    OVERLAYS[fn.__name__] = fn
    return fn


def transition(fn):
    TRANSITIONS[fn.__name__] = fn
    return fn


@cached
def font(path, size):
    return ImageFont.truetype(path, max(4, int(size)))


@cached
def text_sprite(s, size, color="#ffffff", path=F_SERIF, stroke=7, shadow=True):
    S = Ctx.scale
    shadow = shadow and stroke > 0
    ft = font(path, size * S)
    st = max(1, int(stroke * S)) if stroke else 0
    wd = int(ft.getlength(s) + 60 * S)
    ht = int(size * S * 1.9)
    im = Image.new("RGBA", (wd, ht))
    c = (wd / 2, ht / 2)
    if shadow:
        sh_ = Image.new("RGBA", (wd, ht))
        ImageDraw.Draw(sh_).text((c[0] + 4 * S, c[1] + 8 * S), s, font=ft, fill=(0, 0, 0, 210), anchor="mm", stroke_width=st, stroke_fill=(0, 0, 0, 210))
        arr = cv2.GaussianBlur(np.array(sh_), (0, 0), max(.6, 4 * S))
        im = Image.fromarray(arr)
    ImageDraw.Draw(im).text(c, s, font=ft, fill=rgb(color) + (255,), anchor="mm", stroke_width=st, stroke_fill=(8, 10, 7, 255))
    return from_pil(im, wd / 2, ht / 2)


def put_text(frame, s, x, y, size, color="#ffffff", path=F_SERIF, scale=1.0, alpha=1.0, rot=0, stroke=7, max_w=980):
    spr = text_sprite(s, size, color, path, stroke)
    wd = spr.w / Ctx.scale * scale
    if wd > max_w:
        scale *= max_w / wd
    draw(frame, spr, x, y, scale, rot, alpha)


@cached
def puff(color, seed, soft=True):
    R = random.Random(seed)
    pts = [(R.uniform(-110, 110), R.uniform(-45, 45), R.uniform(55, 100)) for _ in range(12)]
    o = [circle(x, y, r + 6, mix(color, "#000000", .7)) for x, y, r in pts]
    o += [circle(x, y, r, color) for x, y, r in pts]
    o += [circle(x - r * .2, y - r * .26, r * .56, mix(color, "#ffffff", .42), 0, .7) for x, y, r in pts[:9]]
    o += [line([(x - r * .62, y), (x - r * .1, y + r * .34), (x + r * .52, y - r * .05)], 5, mix(color, "#000000", .45), int(x) + seed) for x, y, r in pts[:7]]
    spr = raster("".join(o), -240, -170, 480, 340, (0, 0))
    if soft:
        k = max(.5, 5 * Ctx.scale)
        spr = Sprite(cv2.GaussianBlur(spr.a, (0, 0), k), spr.ax, spr.ay)
    return spr


@cached
def glow_sprite(color, hard=1.6):
    n = max(8, int(256))
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    a = np.clip(1 - np.sqrt(x * x + y * y), 0, 1) ** hard
    c = np.array(rgb(color), np.float32)
    arr = np.dstack([a * c[0], a * c[1], a * c[2], a * 255]).astype(np.uint8)
    return Sprite(arr, n / 2, n / 2)


def glow(frame, x, y, radius, color, alpha=1.0, cam=None, depth=1.0):
    draw(frame, glow_sprite(color), x, y, radius * 2 * Ctx.scale / 256, 0, alpha, cam=cam, depth=depth)


def add_light(frame, x, y, radius, color, amount):
    """Additive coloured light falling on everything already drawn (cinematic rim light)."""
    S = Ctx.scale
    h, w = frame.shape[:2]
    yy, xx = np.ogrid[0:h:4, 0:w:4]
    d = np.sqrt((xx - x * S) ** 2 + (yy - y * S) ** 2) / (radius * S)
    a = (np.clip(1 - d, 0, 1) ** 2 * amount).astype(np.float32)
    small = (a[..., None] * np.array(rgb(color), np.float32)).astype(np.uint8)
    frame[:] = cv2.add(frame, cv2.resize(small, (w, h)))


def color_of(p, default=None):
    c = p.get("color")
    return Ctx.accent if c in (None, "accent") else c if c.startswith("#") else default or Ctx.accent


# ------------------------------------------------------------------ effects: fx(frame, t, u, p, cam)
def _cloud(frame, t, p, cam, color, rise=False):
    n = int(p.get("density", 9))
    y = p.get("y", 1500)
    sc = p.get("size", 1.3)
    a = p.get("alpha", .82)
    spd = p.get("speed", 45)
    for i in range(n):
        if rise:
            k = (t * .22 + i / n) % 1
            draw(frame, puff(color, i % 4), p.get("x", 540) + math.sin(i * 2.1 + t) * 120 * k + (i % 3 - 1) * 40,
                 y - 620 * k, sc * (.35 + k), i * 40 + t * 9, a * math.sin(math.pi * min(1, k * 1.1)) , cam=cam)
        else:
            x = ((i * 1480 / n + t * spd) % 1480) - 200
            draw(frame, puff(color, i % 4), x, y + 42 * math.sin(t * 1.4 + i * 1.7) + (i % 3) * 75,
                 sc * (1 + .1 * math.sin(t * 1.8 + i)), 6 * math.sin(t + i), a, cam=cam, depth=1.05)


@fx
def gas(frame, t, u, p, cam):
    grow = ease(u * p.get("grow", 2.5))
    q = dict(p, y=p.get("y", 1500) + (1 - grow) * 320)
    glow(frame, 540, q["y"], 900, color_of(p), .28 * grow)
    _cloud(frame, t, q, cam, color_of(p))


@fx
def smoke(frame, t, u, p, cam):
    _cloud(frame, t, dict(p, alpha=p.get("alpha", .6), density=p.get("density", 10)), cam, color_of(p) if p.get("color") else P(5), p.get("rise", True))


@fx
def dust_cloud(frame, t, u, p, cam):
    _cloud(frame, t, dict(p, size=p.get("size", 1.2) * (.5 + ease(u * 1.5)), alpha=p.get("alpha", .85)), cam, P(6))


@fx
def fog(frame, t, u, p, cam):
    _cloud(frame, t, dict(p, alpha=p.get("alpha", .28), size=p.get("size", 2.1), speed=20), cam, P(7))


@fx
def fire(frame, t, u, p, cam):
    y, x0, x1 = p.get("y", 1500), p.get("x0", 0), p.get("x1", 1080)
    hgt = p.get("height", 420) * ease(u * 3 + .3)
    n = max(3, int((x1 - x0) / 120) + 1)
    glow(frame, (x0 + x1) / 2, y - 100, (x1 - x0) * .9 + 200, "#ff7a18", .55 + .12 * math.sin(t * 13))
    S = Ctx.scale
    for layer, col, k in ((0, (200, 50, 20), 1.0), (1, (255, 135, 25), .72), (2, (255, 222, 90), .42)):
        over = frame.copy()
        for i in range(n):
            x = x0 + (x1 - x0) * i / max(1, n - 1)
            h_ = hgt * k * (.7 + .3 * math.sin(t * 9 + i * 2.3 + layer))
            w_ = 90 * (1 - layer * .18)
            tip = x + 40 * math.sin(t * 6 + i)
            pts = [(x - w_, y), (x - w_ * .8, y - h_ * .35), (x - w_ * .25, y - h_ * .55), (tip, y - h_), (x + w_ * .2, y - h_ * .5),
                   (x + w_ * .75, y - h_ * .62), (x + w_ * .85, y - h_ * .25), (x + w_, y)]
            cv2.fillPoly(over, [np.array([(a * S, b * S) for a, b in pts], np.int32)], col, cv2.LINE_AA)
        cv2.addWeighted(over, .9, frame, .1, 0, frame)


def _particles(frame, t, n, seed, color, size, vx, vy, alpha=1.0, streak=0, wobble=0):
    R = random.Random(seed)
    S = Ctx.scale
    over = frame.copy()
    c = rgb(color)
    for i in range(n):
        x0, y0, k = R.uniform(0, 1200), R.uniform(0, 2000), R.uniform(.55, 1.35)
        x = (x0 + vx * t * k + wobble * math.sin(t * 2 + i)) % 1200 - 60
        y = (y0 + vy * t * k) % 2000 - 40
        if streak:
            cv2.line(over, (int(x * S), int(y * S)), (int((x - vx * streak) * S), int((y - vy * streak) * S)), c, max(1, int(size * k * S)), cv2.LINE_AA)
        else:
            cv2.circle(over, (int(x * S), int(y * S)), max(1, int(size * k * S)), c, -1, cv2.LINE_AA)
    cv2.addWeighted(over, alpha, frame, 1 - alpha, 0, frame)


@fx
def rain(frame, t, u, p, cam):
    _particles(frame, t, int(p.get("density", 220)), 1, "#cfd8d8", 3, -180, 2100, .5, .03)


@fx
def snow(frame, t, u, p, cam):
    _particles(frame, t, int(p.get("density", 200)), 2, "#ffffff", 7, 40, 170, .85, 0, 30)


@fx
def ash(frame, t, u, p, cam):
    _particles(frame, t, int(p.get("density", 150)), 3, "#a8aaa2", 7, -30, 120, .8, 0, 45)


@fx
def embers(frame, t, u, p, cam):
    _particles(frame, t, int(p.get("density", 90)), 4, "#ffb03a", 5, 30, -320, .95, .012, 40)


@fx
def dust(frame, t, u, p, cam):
    _particles(frame, t, int(p.get("density", 60)), 5, "#e6e8da", 4, 14, -26, .35, 0, 26)


@fx
def flood(frame, t, u, p, cam):
    S = Ctx.scale
    lvl = p.get("from", 1900) + (p.get("to", 1200) - p.get("from", 1900)) * ease(u * 1.2, "inout")
    for j, (col, a, off, amp) in enumerate(((P(3), .9, 0, 34), (P(5), .65, 40, 24))):
        pts = [(x * S, (lvl + off + amp * math.sin(x / 130 + t * 3 + j * 2)) * S) for x in range(-40, 1141, 40)]
        over = frame.copy()
        poly = np.array(pts + [(1140 * S, H * S + 9), (-40 * S, H * S + 9)], np.int32)
        cv2.fillPoly(over, [poly], rgb(col), cv2.LINE_AA)
        cv2.polylines(over, [np.array(pts, np.int32)], False, rgb(P(9)), max(1, int(7 * S)), cv2.LINE_AA)
        cv2.addWeighted(over, a, frame, 1 - a, 0, frame)


@fx
def light(frame, t, u, p, cam):
    """Coloured light source that washes over the scene (radioactive glow, lamp, furnace)."""
    pulse = 1 + p.get("pulse", .12) * math.sin(t * 4.2)
    x, y, r = p.get("x", 540), p.get("y", 1400), p.get("radius", 900)
    add_light(frame, x, y, r, color_of(p), .34 * p.get("strength", 1.0) * pulse * ease(u * 4 + .2))
    glow(frame, x, y, r * .2, color_of(p), .5 * pulse)


@fx
def sparkle(frame, t, u, p, cam):
    R = random.Random(8)
    S = Ctx.scale
    x, y, sp = p.get("x", 540), p.get("y", 1100), p.get("spread", 260)
    col = rgb(mix(color_of(p), "#ffffff", .45))
    glow(frame, x, y, sp * 1.3, color_of(p), .35, cam=cam)
    for i in range(int(p.get("count", 46))):
        a, d, ph = R.uniform(0, 6.28), R.uniform(0, 1) ** .7 * sp, R.uniform(0, 1)
        k = (t * R.uniform(.5, 1.1) + ph) % 1
        px, py = (x + math.cos(a) * d) * S, (y + math.sin(a) * d * .7 - 120 * k) * S
        r = R.uniform(7, 19) * math.sin(math.pi * k) * S
        cv2.line(frame, (int(px - r), int(py)), (int(px + r), int(py)), col, max(1, int(3 * S)), cv2.LINE_AA)
        cv2.line(frame, (int(px), int(py - r)), (int(px), int(py + r)), col, max(1, int(3 * S)), cv2.LINE_AA)


@fx
def pulse_rings(frame, t, u, p, cam):
    S = Ctx.scale
    x, y = p.get("x", 540), p.get("y", 960)
    over = frame.copy()
    for i in range(4):
        k = (t * .55 + i / 4) % 1
        cv2.circle(over, (int(x * S), int(y * S)), int((60 + 820 * k) * S), rgb(color_of(p)), max(1, int(16 * (1 - k) * S)), cv2.LINE_AA)
    cv2.addWeighted(over, .6, frame, .4, 0, frame)


@fx
def cracks(frame, t, u, p, cam):
    S = Ctx.scale
    R = random.Random(int(p.get("seed", 3)))
    x, y = p.get("x", 540), p.get("y", 960)
    k = ease(u * 3)
    for b in range(9):
        a, px, py = b * .7 + R.uniform(-.2, .2), x, y
        pts = [(px * S, py * S)]
        for s in range(7):
            a += R.uniform(-.6, .6)
            px, py = px + math.cos(a) * R.uniform(40, 120) * k, py + math.sin(a) * R.uniform(40, 120) * k
            pts.append((px * S, py * S))
        arr = np.array(pts, np.int32)
        cv2.polylines(frame, [arr], False, rgb(INK), max(1, int(11 * S)), cv2.LINE_AA)
        cv2.polylines(frame, [arr + int(5 * S)], False, rgb(P(8)), max(1, int(3 * S)), cv2.LINE_AA)


@fx
def lightning(frame, t, u, p, cam):
    k = (t * .9) % 1
    if k < .16:
        S = Ctx.scale
        R = random.Random(int(t * .9) + 2)
        x, y = R.uniform(150, 930), 0
        pts = [(x * S, 0)]
        while y < 1000:
            x += R.uniform(-90, 90)
            y += R.uniform(70, 160)
            pts.append((x * S, y * S))
        cv2.polylines(frame, [np.array(pts, np.int32)], False, (245, 250, 255), max(1, int(10 * S)), cv2.LINE_AA)
        frame[:] = cv2.add(frame, (70 * (1 - k / .16),) * 3)


@fx
def flash(frame, t, u, p, cam):
    at = p.get("at", 0)
    if u >= at:
        a = max(0, 1 - (u - at) * p.get("fade", 5))
        frame[:] = cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0)


@fx
def explosion(frame, t, u, p, cam):
    x, y = p.get("x", 540), p.get("y", 900)
    k = u - p.get("at", .1)
    if k < 0:
        return
    g = ease(k * 2.2)
    glow(frame, x, y, 200 + 1100 * g, "#ff8a20", max(0, 1 - k * .9))
    for i in range(16):
        a, d = i * 2.4, (110 + 330 * ((i % 4) / 3)) * g
        col = ("#ffd45a", "#ff8a20", "#6a6a60", "#3c3c36")[i % 4]
        draw(frame, puff(col, i % 4), x + math.cos(a) * d, y + math.sin(a) * d * .85 - 180 * g, .4 + 1.3 * g, i * 30, max(0, 1 - max(0, k - .45) * 1.8), cam=cam)
    flash(frame, t, k, {"fade": 6}, cam)


@fx
def speedlines(frame, t, u, p, cam):
    S = Ctx.scale
    R = random.Random(int(t * 14))
    over = frame.copy()
    for _ in range(34):
        a = R.uniform(0, 6.283)
        r0, r1 = R.uniform(620, 820), 1400
        for_ = [(540 + math.cos(a) * r0, 900 + math.sin(a) * r0 * 1.4), (540 + math.cos(a - .012) * r1, 900 + math.sin(a - .012) * r1 * 1.4),
                (540 + math.cos(a + .012) * r1, 900 + math.sin(a + .012) * r1 * 1.4)]
        cv2.fillPoly(over, [np.array([(x * S, y * S) for x, y in for_], np.int32)], (240, 244, 232), cv2.LINE_AA)
    cv2.addWeighted(over, .55, frame, .45, 0, frame)


@fx
def alarm(frame, t, u, p, cam):
    k = .5 + .5 * math.sin(t * 7)
    red = np.full_like(frame, (190, 20, 16))
    cv2.addWeighted(red, .3 * k, frame, 1 - .3 * k, 0, frame)


@fx
def flicker(frame, t, u, p, cam):
    R = random.Random(int(t * 12))
    if R.random() < .28:
        frame[:] = cv2.convertScaleAbs(frame, alpha=R.uniform(.45, .8))


@fx
def darken(frame, t, u, p, cam):
    a = 1 - p.get("amount", .6) * ease((u - p.get("at", 0)) * 2)
    frame[:] = cv2.convertScaleAbs(frame, alpha=max(0, min(1, a)))


@fx
def greyscale(frame, t, u, p, cam):
    g = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
    a = ease(u * 2)
    cv2.addWeighted(g, a, frame, 1 - a, 0, frame)


@fx
def eyes_in_dark(frame, t, u, p, cam):
    at = p.get("at", .65)
    frame[:] = cv2.convertScaleAbs(frame, alpha=max(0, 1 - ease((u - at + .25) * 3.5, "inout")))
    if u > at:
        S = Ctx.scale
        x, y, gap = p.get("x", 540), p.get("y", 740), p.get("gap", 92)
        blink = (t % 1.9) < .1
        for s in (-1, 1):
            c = (int((x + s * gap) * S), int(y * S))
            cv2.ellipse(frame, c, (int(42 * S), int((5 if blink else 30) * S)), 0, 0, 360, (240, 244, 230), -1, cv2.LINE_AA)
            if not blink:
                cv2.circle(frame, c, int(11 * S), (8, 10, 6), -1, cv2.LINE_AA)


# ------------------------------------------------------------------ overlays
def _pop(u, delay=0.0):
    k = (u - delay) * 6
    return 0 if k <= 0 else .6 + .4 * ease(k, "back")


@overlay
def title(frame, t, u, p):
    s = _pop(u, p.get("at", 0))
    if s:
        put_text(frame, p["text"], p.get("x", 540), p.get("y", 330), p.get("size", 110), "#f3efdf", F_HAND, s)
        if p.get("sub"):
            put_text(frame, p["sub"], p.get("x", 540), p.get("y", 330) + p.get("size", 110) * .82, p.get("size", 110) * .55, "#f2bd4e", F_HAND, s)


@overlay
def date(frame, t, u, p):
    title(frame, t, u, dict(p, size=p.get("size", 104), y=p.get("y", 320)))


@overlay
def counter(frame, t, u, p):
    k = ease((u - p.get("at", 0)) * 1.8)
    val = int(float(p.get("to", 0)) * k)
    s = f'{p.get("prefix", "")}{val:,}{p.get("suffix", "")}'
    put_text(frame, s, p.get("x", 540), p.get("y", 380), p.get("size", 140), "#ffffff", F_HAND)
    if p.get("text"):
        put_text(frame, p["text"], p.get("x", 540), p.get("y", 380) + p.get("size", 140) * .8, 56, "#f2bd4e", F_HAND)


@overlay
def stamp(frame, t, u, p):
    k = (u - p.get("at", .25)) * 7
    if k > 0:
        put_text(frame, p["text"].upper(), p.get("x", 540), p.get("y", 960), p.get("size", 130),
                 p.get("color", "#ff4a36"), F_HAND, 1 + 1.3 * max(0, 1 - k), min(1, k * 2), -9, 10)


@overlay
def label(frame, t, u, p):
    k = ease((u - p.get("at", .2)) * 4)
    if k <= 0:
        return
    S = Ctx.scale
    x, y = p.get("x", 540), p.get("y", 960)
    tx, ty = p.get("tx", 540 if abs(x - 540) < 100 else 1080 - x), p.get("ty", y - 330)
    a, b = (tx * S, (ty + 55) * S), ((tx + (x - tx) * k) * S, (ty + 55 + (y - ty - 55) * k) * S)
    for col, wd in (((8, 10, 7), 15), ((245, 246, 235), 7)):
        cv2.arrowedLine(frame, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), col, max(1, int(wd * S)), cv2.LINE_AA, 0, .14)
    put_text(frame, p["text"], tx, ty, p.get("size", 66), "#ffffff", F_HAND)


def _stroke(frame, pts, color, width):
    S = Ctx.scale
    arr = np.array([(x * S, y * S) for x, y in pts], np.int32)
    cv2.polylines(frame, [arr], False, rgb(INK), max(1, int((width + 10) * S)), cv2.LINE_AA)
    cv2.polylines(frame, [arr], False, rgb(color), max(1, int(width * S)), cv2.LINE_AA)


@overlay
def circle_mark(frame, t, u, p):
    k = ease((u - p.get("at", .2)) * 3)
    if k <= 0:
        return
    x, y, r = p.get("x", 540), p.get("y", 960), p.get("r", 170)
    pts = [(x + math.cos(a) * r * (1 + .04 * math.sin(a * 3)), y + math.sin(a) * r * .82) for a in np.linspace(-2, -2 + 6.6 * k, 50)]
    _stroke(frame, pts, Ctx.accent, 18)


@overlay
def x_mark(frame, t, u, p):
    k = (u - p.get("at", .2)) * 4
    if k <= 0:
        return
    x, y, r = p.get("x", 540), p.get("y", 960), p.get("r", 190)
    a, b = ease(k), ease(k - 1)
    _stroke(frame, [(x - r, y - r), (x - r + 2 * r * a, y - r + 2 * r * a)], Ctx.accent, 46)
    if b > 0:
        _stroke(frame, [(x + r, y - r), (x + r - 2 * r * b, y - r + 2 * r * b)], Ctx.accent, 46)
        _stroke(frame, [(x - r * .5, y - r * .4), (x - r * .5, y - r * .4 + 150 * b)], Ctx.accent, 14)


# ------------------------------------------------------------------ transitions: (old, new, k 0..1) -> frame
@transition
def cut(a, b, k):
    return b


@transition
def fade(a, b, k):
    return cv2.addWeighted(a, 1 - k, b, k, 0)


@transition
def black(a, b, k):
    return cv2.convertScaleAbs(a, alpha=1 - 2 * k) if k < .5 else cv2.convertScaleAbs(b, alpha=2 * k - 1)


@transition
def whip(a, b, k):
    w = a.shape[1]
    off = int(ease(k, "inout") * w)
    out = np.empty_like(a)
    out[:, :w - off] = a[:, off:]
    out[:, w - off:] = b[:, :off]
    blur = int(math.sin(math.pi * k) * w * .12)
    return cv2.blur(out, (blur, 1)) if blur > 1 else out


def _zoomed(img, z):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h * .46), 0, z)
    return cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)


@transition
def zoom(a, b, k):
    if k < .5:
        return _zoomed(a, 1 + 2.4 * (2 * k) ** 3)
    return _zoomed(b, 1 + .7 * (2 - 2 * k) ** 3)


@transition
def flash_cut(a, b, k):
    src = a if k < .3 else b
    w = max(0, 1 - abs(k - .3) * (3.3 if k < .3 else 1.45))
    return cv2.addWeighted(src, 1 - w, np.full_like(src, 255), w, 0)


@transition
def iris(a, b, k):
    h, w = a.shape[:2]
    src = a if k < .5 else b
    r = int(math.hypot(w, h) * .62 * abs(1 - 2 * k))
    m = np.zeros((h, w), np.uint8)
    cv2.circle(m, (w // 2, int(h * .45)), r, 255, -1, cv2.LINE_AA)
    return cv2.bitwise_and(src, src, mask=m)


@transition
def glitch(a, b, k):
    src = (a if k < .5 else b).copy()
    R = random.Random(int(k * 30))
    h, w = src.shape[:2]
    for _ in range(14):
        y, hh = R.randrange(h), R.randrange(8, max(9, h // 14))
        src[y:y + hh] = np.roll(src[y:y + hh], R.randrange(-w // 6, w // 6), axis=1)
    src[..., 0] = np.roll(src[..., 0], int(w * .02), axis=1)
    return src


# ------------------------------------------------------------------ globe opening
TEX_W, TEX_H = 8192, 4096


@functools.lru_cache(maxsize=1)
def world_textures():
    """Land and coastline masks (equirectangular), as mip levels 8192 / 4096 / 2048."""
    land = json.loads((ASSETS / "land.json").read_text(encoding="utf-8"))
    mask = np.zeros((TEX_H, TEX_W), np.uint8)
    coast = np.zeros((TEX_H, TEX_W), np.uint8)
    for feature in land["features"]:
        g = feature["geometry"]
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            rings, lines = [], []
            for ring in poly:
                r = np.array(ring, float)
                if r[:, 1].max() < -89.9:
                    continue
                lon = np.degrees(np.unwrap(np.radians(r[:, 0])))      # no jumps at the date line
                pts = np.stack([(lon + 180) / 360 * TEX_W, (90 - r[:, 1]) / 180 * TEX_H], 1)
                lines.append(pts)
                if abs(lon[-1] - lon[0]) > 180:                        # circles the pole (Antarctica)
                    pts = np.vstack([pts, [pts[-1, 0], TEX_H], [pts[0, 0], TEX_H]])
                rings.append(pts)
            for shift in (-TEX_W, 0, TEX_W):
                if rings:
                    cv2.fillPoly(mask, [np.round(p + (shift, 0)).astype(np.int32) for p in rings], 255)
                    cv2.polylines(coast, [np.round(p + (shift, 0)).astype(np.int32) for p in lines], False, 255, 7, cv2.LINE_AA)
    levels = [(mask, coast)]
    for _ in range(2):
        levels.append(tuple(cv2.resize(x, (x.shape[1] // 2, x.shape[0] // 2), interpolation=cv2.INTER_AREA) for x in levels[-1]))
    return levels


def draw_globe(frame, lon0, lat0, cx, cy, radius):
    """Orthographic globe computed pixel by pixel from the world map, so land is correct at every
    angle and stays sharp at any zoom. (cx, cy) is exactly the point (lat0, lon0)."""
    S = Ctx.scale
    h, w = frame.shape[:2]
    pcx, pcy, r = cx * S, cy * S, radius * S
    x0, x1 = max(0, int(pcx - r - 2)), min(w, int(pcx + r + 3))
    y0, y1 = max(0, int(pcy - r - 2)), min(h, int(pcy + r + 3))
    if x1 <= x0 or y1 <= y0:
        return
    x = ((np.arange(x0, x1, dtype=np.float32) - pcx) / r)[None, :]
    y = ((pcy - np.arange(y0, y1, dtype=np.float32)) / r)[:, None]
    rho2 = x * x + y * y
    z = np.sqrt(np.clip(1 - rho2, 0, 1))
    p0, l0 = math.radians(lat0), math.radians(lon0)
    sp, cp = math.sin(p0), math.cos(p0)
    lat = np.arcsin(np.clip(z * sp + y * cp, -1, 1))
    lon = l0 + np.arctan2(x * np.ones_like(y), z * cp - y * sp)
    level = 0 if r > 1500 else 1 if r > 700 else 2
    mask, coast = world_textures()[level]
    th, tw = mask.shape
    u = np.mod((lon + math.pi) / (2 * math.pi) * tw - .5, tw).astype(np.float32)
    v = ((math.pi / 2 - lat) / math.pi * th - .5).astype(np.float32)
    land = cv2.remap(mask, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)[..., None] / 255
    edge = cv2.remap(coast, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)[..., None] / 255
    col = np.array((86, 152, 208), np.float32) * (1 - land) + np.array((168, 196, 118), np.float32) * land
    # graticule every 30 degrees, constant width on screen
    step = math.pi / 6
    dlat = np.abs(lat - np.round(lat / step) * step)
    dlon = np.abs(lon - np.round(lon / step) * step) * np.cos(lat)
    grid = np.clip(1.6 * max(1.0, S) - np.minimum(dlat, dlon) * r * np.maximum(z, .15), 0, 1)[..., None]
    col += grid * (1 - land) * 34
    col = col * (1 - edge * .85) + np.array((34, 58, 38), np.float32) * edge * .85
    shade = np.clip(.46 + .68 * np.clip(-x * .45 + y * .5 + z * .74, 0, 1), 0, 1.12)[..., None]
    col = np.clip(col * shade, 0, 255)
    alpha = np.clip((1 - np.sqrt(rho2)) * r + .5, 0, 1)[..., None]
    roi = frame[y0:y1, x0:x1]
    roi[:] = (roi * (1 - alpha) + col * alpha).astype(np.uint8)
    cv2.circle(frame, (int(round(pcx)), int(round(pcy))), int(round(r)), (14, 24, 40), max(2, int(8 * S)), cv2.LINE_AA)


def spin_position(u, lat0, lon0):
    """Camera centre of the globe at progress u (0..1). One eased turn that ends exactly on the place.
    The tilt stays in the land-rich north mid-spin so the globe never looks empty."""
    u = min(1.0, max(0.0, u))
    lon = lon0 - 360 * (1 - u) ** 2
    s = u * u * (3 - 2 * u)
    return lat0 * s + 28 * (1 - s), lon


def intro_frame(t, dur, land_t, place, hook):
    """Spinning globe -> stops on the place -> pin drop -> names -> dive into that exact point."""
    S = Ctx.scale
    w, h = int(W * S), int(H * S)
    frame = np.zeros((h, w, 3), np.uint8)
    frame[:] = (36, 50, 78)
    glow(frame, 540, 1060, 1100, "#5574ac", .55)
    R = random.Random(5)
    for i in range(150):
        x, y = R.randrange(w), R.randrange(h)
        tw = .5 + .5 * math.sin(t * 3 + i)
        cv2.circle(frame, (x, y), max(1, int(R.uniform(1.5, 4.5) * S)), (int(120 + 100 * tw),) * 3, -1, cv2.LINE_AA)
    lat0, lon0 = float(place["lat"]), float(place["lon"])
    lat, lon = spin_position(t / land_t, lat0, lon0)
    k = t - land_t
    dive = ease((t - (dur - .65)) / .65, "inout") if t > dur - .65 else 0
    zoom_ = 1 + .06 * ease(k * 1.5) + 5.5 * dive ** 2
    rad, cx, cy = 440, 540, 1100
    glow(frame, cx, cy, rad * 1.32 * zoom_, "#8fc4ff", .6)
    draw_globe(frame, lon, lat, cx, cy, rad * zoom_)
    px, py = int(round(cx * S)), int(round(cy * S))
    if k > 0:
        for i in range(3):
            q = k * 1.4 - i * .25
            if 0 < q < 1:
                cv2.circle(frame, (px, py), int((20 + 260 * q) * S), (255, 255, 255), max(1, int(12 * (1 - q) * S)), cv2.LINE_AA)
        pulse = .5 + .5 * math.sin(k * 7)
        cv2.circle(frame, (px, py), int((26 + 12 * pulse) * S), (255, 214, 80), max(1, int(6 * S)), cv2.LINE_AA)
        cv2.circle(frame, (px, py), int(10 * S), (20, 22, 18), -1, cv2.LINE_AA)
    fall = ease(k * 5, "back") if k > 0 else 0
    tip_y = cy - (rad + 20) * (1 - fall)
    if dive < .3:
        hy, ty = int((tip_y - 150) * S), int(tip_y * S)
        cv2.fillPoly(frame, [np.array([(px - int(22 * S), hy), (px + int(22 * S), hy), (px, ty)], np.int32)], (222, 82, 62), cv2.LINE_AA)
        cv2.circle(frame, (px, hy), int(44 * S), (244, 244, 234), -1, cv2.LINE_AA)
        cv2.circle(frame, (px, hy), int(44 * S), (14, 16, 12), max(1, int(8 * S)), cv2.LINE_AA)
        cv2.circle(frame, (px, hy), int(15 * S), (30, 32, 28), -1, cv2.LINE_AA)
    if k > 0:
        if dive < .5:
            put_text(frame, place["country"].upper(), 540, 330, 180, "#faeeda", F_HAND, .7 + .3 * ease(k * 4, "back"))
            if k > .55:
                put_text(frame, place.get("city", ""), 540, 480, 104, "#f5be46", F_HAND, .7 + .3 * ease((k - .55) * 4, "back"))
                put_text(frame, f"{abs(lat0):.2f}\u00b0 {'N' if lat0 >= 0 else 'S'}   {abs(lon0):.2f}\u00b0 {'E' if lon0 >= 0 else 'W'}",
                         540, 1660, 52, "#c9d8ee", F_HAND, alpha=ease((k - .7) * 4))
    else:
        put_text(frame, hook[0], 540, 270, 100, "#faf0e1", F_HAND)
        put_text(frame, hook[1], 540, 382, 104, "#f5be46", F_HAND)
    if dive > 0:
        frame = cv2.convertScaleAbs(frame, alpha=1 - .85 * dive ** 3)
    return frame


# ------------------------------------------------------------------ phone-search ending
KEYS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")


def key_times(query, dur):
    n = max(1, len(query))
    span = max(.8, dur - 1.6)
    return [.55 + span * i / n for i in range(n)]


def phone_frame(t, dur, query, disclaimer, preview):
    from .characters import hand_svg
    S = Ctx.scale
    w, h = int(W * S), int(H * S)
    frame = np.zeros((h, w, 3), np.uint8)
    frame[:] = rgb(P(1))
    glow(frame, 540, 800, 1200, P(5), .8)

    def rr(x0, y0, x1, y1, r, col, border=8):
        im = np.array([x0, y0, x1, y1]) * S
        r_ = int(r * S)
        a, b, c, d = im.astype(int)
        for off, colr in ((int(border * S), rgb(INK)), (0, rgb(col))):
            for box_ in (((a - off + r_, b - off), (c + off - r_, d + off)), ((a - off, b - off + r_), (c + off, d + off - r_))):
                cv2.rectangle(frame, *box_, colr, -1)
            for cx_, cy_ in ((a + r_, b + r_), (c - r_, b + r_), (a + r_, d - r_), (c - r_, d - r_)):
                cv2.circle(frame, (cx_, cy_), r_ + off, colr, -1, cv2.LINE_AA)
    rise = (1 - ease(t * 2.5, "back")) * 500
    rr(80, 160 + rise, 1000, 1810 + rise, 80, P(1), 16)
    if preview is not None:
        pw, ph = int(840 * S), int(520 * S)
        small = cv2.resize(preview, (pw, int(preview.shape[0] * pw / preview.shape[1])), interpolation=cv2.INTER_AREA)
        y0 = max(0, int(small.shape[0] * .34))
        crop = small[y0:y0 + ph]
        x, y = int(120 * S), int((230 + rise) * S)
        ch = max(0, min(crop.shape[0], h - y))
        frame[y:y + ch, x:x + pw] = crop[:ch]
    cv2.circle(frame, (int(540 * S), int((490 + rise) * S)), int(62 * S), (240, 244, 232), max(1, int(9 * S)), cv2.LINE_AA)
    cv2.fillPoly(frame, [np.array([(520 * S, (460 + rise) * S), (520 * S, (520 + rise) * S), (570 * S, (490 + rise) * S)], np.int32)], (240, 244, 232), cv2.LINE_AA)
    rr(125, 800 + rise, 955, 940 + rise, 66, "#f4f6ec")
    kt = key_times(query, dur)
    n = sum(1 for x in kt if t >= x)
    shown = query[:n]
    cv2.circle(frame, (int(190 * S), int((864 + rise) * S)), int(24 * S), rgb(G[0]), max(1, int(8 * S)), cv2.LINE_AA)
    cv2.line(frame, (int(207 * S), int((882 + rise) * S)), (int(228 * S), int((903 + rise) * S)), rgb(G[0]), max(1, int(9 * S)), cv2.LINE_AA)
    size = 70
    ft = font(F_HAND, size)
    size = int(size * min(1, 650 / max(1, ft.getlength(query))))
    cur = shown + ("|" if int(t * 3) % 2 else "")
    tw = font(F_HAND, size).getlength(shown)
    if shown:
        put_text(frame, shown, 255 + tw / 2, 868 + rise, size, G[0], F_HAND, stroke=0)
    if int(t * 3) % 2:
        cv2.line(frame, (int((262 + tw) * S), int((835 + rise) * S)), (int((262 + tw) * S), int((905 + rise) * S)), rgb(G[0]), max(1, int(5 * S)))
    active = query[n - 1].lower() if 0 < n and t - kt[n - 1] < .14 else ""
    target = (760, 1500)
    for r, row in enumerate(KEYS):
        for i, ch in enumerate(row):
            x, y = 118 + i * 85 + r * 42, 1210 + r * 140 + rise
            on = ch == active
            rr(x, y, x + 72, y + 112, 16, "#eef2e2" if on else P(4), 5)
            put_text(frame, ch, x + 36, y + 54, 62, G[0] if on else "#e4e8da", F_HAND, stroke=0)
    # finger follows the next key
    nxt = query[min(n, len(query) - 1)].lower() if query else "a"
    for r, row in enumerate(KEYS):
        if nxt in row:
            target = (118 + row.index(nxt) * 85 + r * 42 + 36, 1210 + r * 140 + 56)
    draw(frame, _finger(), target[0] + 6, target[1] + (34 if active == "" else 6), alpha=1 - ease((t - dur + .8) * 3))
    if disclaimer:
        put_text(frame, disclaimer, 540, 1862, 36, "#dde1d2", F_HAND, stroke=4)
    return frame


@cached
def _finger():
    from .characters import limb
    skin = G[5]
    body = limb([(330, 620), (170, 310), (28, 40)], [170, 66], [skin, skin]) + limb([(180, 330), (30, 270)], [70], [skin])
    return raster(body, -60, -20, 560, 800, (28, 40))     # anchor = fingertip
