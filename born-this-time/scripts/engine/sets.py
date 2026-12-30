"""Layered parallax backgrounds. Each set returns [(depth, svg_body), ...] in 1080x1920 space."""
import math, random
from .core import (W, H, PAD, P, G, INK, Ctx, cached, raster, shape, line, box, circle, ellipse, grad, mix)

SETS = {}
X0, Y0, FW, FH = -PAD, -PAD, W + 2 * PAD, H + 2 * PAD


def bgset(fn):
    SETS[fn.__name__] = fn
    return fn


def rect(x, y, w, h, fill, op=1):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" opacity="{op}"/>'


def sky(time, horizon=1150, seed=1):
    top, bot = {"night": (P(1), P(3)), "day": (P(6), P(8)), "dawn": (P(3), P(7)), "dusk": (P(2), P(6))}[time]
    R = random.Random(seed)
    o = [grad("sky", [(0, top, 1), (1, bot, 1)]), rect(X0, Y0, FW, FH, "url(#sky)")]
    if time == "night":
        for _ in range(130):
            o.append(circle(R.uniform(X0, W + PAD), R.uniform(Y0, horizon - 250), R.uniform(1.2, 3.6), P(9), 0, R.uniform(.25, .8)))
    mx, my = (850, 320) if time != "dawn" else (760, 900)
    if time == "day":
        for i in range(12):
            a = i * math.pi / 6
            o.append(line([(mx + 135 * math.cos(a), my + 135 * math.sin(a)), (mx + 195 * math.cos(a), my + 195 * math.sin(a))], 14, P(9), i, .9))
    o.append(grad("halo", [(0, P(9), .42), (1, P(9), 0)], "radial"))
    o.append(circle(mx, my, 260, "url(#halo)")), o.append(circle(mx, my, 92, P(9)))
    if time == "night":
        for dx, dy, r in ((-28, -18, 20), (24, 22, 26), (30, -34, 12)):
            o.append(circle(mx + dx, my + dy, r, P(8)))
    for i in range(5):  # clouds
        x, y = R.uniform(-60, W), R.uniform(160, horizon - 420)
        o.append(ellipse(x, y, R.uniform(150, 280), R.uniform(18, 34), P(6 if time != "night" else 4), 0, .35))
        o.append(ellipse(x + 90, y - 18, R.uniform(80, 150), R.uniform(20, 34), P(6 if time != "night" else 4), 0, .35))
    return "".join(o)


def ground(y, fill_top, fill_bot, seed=2, stones=90):
    R = random.Random(seed)
    o = [grad(f"gr{seed}", [(0, fill_top, 1), (1, fill_bot, 1)]),
         shape([(X0, y + 10), (260, y - 8), (700, y + 8), (W + PAD, y - 6), (W + PAD, H + PAD), (X0, H + PAD)], f"url(#gr{seed})", 6, seed, False)]
    for _ in range(stones):
        sy = R.uniform(y + 30, H + PAD)
        o.append(ellipse(R.uniform(X0, W + PAD), sy, R.uniform(3, 12), R.uniform(2, 6), P(1), 0, .45))
    return "".join(o)


def skyline(base, fill, seed, hmin=160, hmax=460, wmin=90, wmax=190, windows=True, lit=.18):
    R = random.Random(seed)
    o, x = [], X0
    while x < W + PAD:
        w, h = R.uniform(wmin, wmax), R.uniform(hmin, hmax)
        o.append(box(x, base - h, w, h + 10, fill, 4, seed + int(x)))
        if windows:
            for wy in range(int(base - h + 30), int(base - 50), 62):
                for wx in range(int(x + 18), int(x + w - 30), 46):
                    o.append(rect(wx, wy, 20, 30, P(8) if R.random() < lit else P(1), .85))
        x += w + R.uniform(-8, 26)
    return "".join(o)


def tree(x, y, s, fill, seed=1):
    R = random.Random(seed)
    o = [shape([(x - 22 * s, y), (x - 10 * s, y - 230 * s), (x + 10 * s, y - 230 * s), (x + 22 * s, y)], P(1), 5, seed)]
    for _ in range(9):
        o.append(circle(x + R.uniform(-110, 110) * s, y - R.uniform(220, 390) * s, R.uniform(55, 100) * s, fill, 5))
    return "".join(o)


def palm(x, y, s, fill):
    o = [shape([(x - 14 * s, y), (x - 2 * s, y - 420 * s), (x + 12 * s, y - 420 * s), (x + 16 * s, y)], fill, 4, 3)]
    for dx, dy in ((-190, 30), (-140, -90), (-20, -140), (120, -100), (185, 20)):
        o.append(shape([(x, y - 420 * s), (x + dx * .5 * s, y - (420 - dy * .5 + 40) * s), (x + dx * s, y - (420 - dy) * s), (x + dx * .45 * s, y - (405 - dy * .4) * s)], fill, 4, int(dx)))
    return "".join(o)


def shack(x, y, w, h, seed):
    R = random.Random(seed)
    g = R.choice([P(4), P(5), P(3)])
    o = [box(x, y, w, h, g, 6, seed),
         shape([(x - 26, y + 10), (x + 16, y - 62), (x + w - 16, y - 62), (x + w + 26, y + 10)], P(2), 6, seed + 1, False)]
    for k in range(int(x + 16), int(x + w), 30):
        o.append(line([(k, y - 56), (k - 10, y + 6)], 4))
    o.append(box(x + w * .56, y + h * .34, w * .27, h * .66, P(1), 5, seed + 2))
    lit = R.random() < .4
    o.append(box(x + w * .13, y + h * .24, w * .24, w * .22, P(8) if lit else P(1), 5, seed + 3))
    o.append(line([(x + w * .25, y + h * .24), (x + w * .25, y + h * .24 + w * .22)], 4))
    for _ in range(3):
        o.append(line([(x + R.uniform(10, w - 20), y + R.uniform(10, h - 20)), (x + R.uniform(10, w - 20), y + R.uniform(10, h - 20))], 2, P(1), seed, .5))
    return "".join(o)


def bricks(fill, mortar, top=Y0, bottom=H + PAD, seed=5):
    R = random.Random(seed)
    o = [rect(X0, top, FW, bottom - top, fill)]
    for i, y in enumerate(range(int(top), int(bottom), 112)):
        o.append(line([(X0, y), (W + PAD, y + R.uniform(-4, 4))], 4, mortar, y))
        for x in range(X0 + (i % 2) * 100, W + PAD, 208):
            o.append(line([(x, y), (x + 3, y + 112)], 4, mortar, x + y))
            if R.random() < .12:
                o.append(rect(x + 8, y + 8, 190, 98, mortar, .45))
    return "".join(o)


def drips(color, seed=3):
    R = random.Random(seed)
    o = []
    for x in (60, 250, 830, 1010):
        o.append(shape([(x - 40, Y0), (x + 45, Y0), (x + 22, R.randint(120, 420)), (x + 8, 90), (x - 14, R.randint(150, 330))], color, 0, x))
    return "".join(o)


def window(x, y, w, h, time):
    s = {"night": P(1), "day": P(8), "dawn": P(6), "dusk": P(5)}[time]
    o = [box(x - 24, y - 24, w + 48, h + 48, P(5), 8), box(x, y, w, h, s, 7)]
    if time == "night":
        o.append(circle(x + w * .72, y + h * .24, 54, P(9)))
    for i in (1, 2):
        o.append(box(x + w * i / 3 - 9, y, 18, h, P(4), 4))
    o.append(box(x, y + h / 2 - 10, w, 20, P(4), 4)), o.append(box(x - 50, y + h + 24, w + 100, 42, P(5), 6))
    return "".join(o)


def lamp_cord(x=540):
    return (grad("lamp", [(0, P(9), .5), (1, P(9), 0)], "radial") + line([(x, Y0), (x, 190)], 6) + box(x - 24, 186, 48, 44, P(2), 5) +
            circle(x, 270, 250, "url(#lamp)") + circle(x, 270, 46, P(9), 6))


def floor(y, a, b):
    o = [grad("fl", [(0, a, 1), (1, b, 1)]), box(X0, y, FW, H + PAD - y, "url(#fl)", 7)]
    for i in range(-6, 15):
        o.append(line([(540 + (i - 4) * 110, y), (540 + (i - 4) * 270, H + PAD)], 3, P(1), i, .7))
    return "".join(o)


# ------------------------------------------------------------------ interiors
@bgset
def home(time):
    back = bricks(P(3), P(2)) + drips(P(2)) + window(150, 420, 420, 500, time) + lamp_cord(760)
    back += box(690, 760, 300, 26, P(5), 5) + box(720, 660, 76, 100, P(4), 5) + box(820, 700, 60, 60, P(6), 5) + box(906, 640, 56, 120, P(5), 5)
    return [(.35, back), (.7, floor(1420, P(4), P(2)))]


@bgset
def room(time):
    return [(.35, bricks(P(3), P(2)) + drips(P(2)) + lamp_cord()), (.7, floor(1480, P(3), P(1)))]


@bgset
def hospital(time):
    o = rect(X0, Y0, FW, FH, P(5)) + rect(X0, 1050, FW, 500, P(4))
    for x in range(-60, W + PAD, 260):
        o += line([(x, Y0), (x, 1050)], 3, P(4))
    o += line([(X0, 1050), (W + PAD, 1050)], 10, P(2)) + window(330, 380, 420, 420, time)
    o += box(440, 170, 200, 130, P(9), 7) + rect(522, 190, 36, 90, P(2)) + rect(495, 217, 90, 36, P(2))
    for x in (90, 940):
        o += line([(x, 700), (x, 1400)], 12) + shape([(x - 45, 700), (x + 45, 700), (x + 35, 830), (x - 35, 830)], P(8), 5)
        o += line([(x, 830), (x + 60, 1080)], 4)
    beds = ""
    for x in (-100, 680):
        beds += (box(x, 1240, 480, 70, P(8), 7) + box(x, 1150, 60, 290, P(3), 6) + box(x + 440, 1210, 44, 230, P(3), 6) +
                 shape([(x + 60, 1245), (x + 120, 1180), (x + 220, 1210), (x + 440, 1195), (x + 440, 1245)], P(7), 5))
    return [(.35, o), (.65, floor(1400, P(4), P(2)) + beds)]


@bgset
def clinic_ruin(time):
    o = rect(X0, Y0, FW, FH, P(3))
    for x in range(-60, W + PAD, 180):
        for y in range(700, 1400, 180):
            o += box(x, y, 172, 172, P(4), 3, x + y)
    o += window(110, 250, 330, 340, time) + line([(150, 250), (260, 420), (230, 590)], 8) + line([(260, 420), (400, 360)], 6)
    o += line([(700, Y0), (720, 260), (660, 420)], 9) + line([(820, Y0), (850, 360)], 7)
    R = random.Random(4)
    for _ in range(9):
        x, y = R.uniform(0, W), R.uniform(200, 1300)
        o += shape([(x, y), (x + R.uniform(60, 130), y - 30), (x + R.uniform(70, 160), y + 60), (x + 10, y + 80)], P(1), 3, int(x))
    o += line([(560, 120), (600, 360), (540, 520), (590, 700)], 6, P(1))
    deb = floor(1400, P(4), P(2))
    for _ in range(44):
        x, y = R.uniform(X0, W + PAD), R.uniform(1400, 1800)
        deb += shape([(x, y), (x + R.uniform(20, 70), y - R.uniform(10, 46)), (x + R.uniform(50, 100), y + 14)], R.choice([P(3), P(5), P(6)]), 4, int(y))
    return [(.35, o), (.75, deb)]


@bgset
def control_room(time):
    o = rect(X0, Y0, FW, FH, P(2))
    R = random.Random(8)
    for row in range(3):
        for col in range(5):
            x, y = -40 + col * 235, 330 + row * 250
            o += box(x, y, 205, 220, P(4), 6, row * 9 + col)
            if (row + col) % 2:
                o += circle(x + 102, y + 100, 68, P(8), 7) + line([(x + 102, y + 100), (x + 102 + R.uniform(-52, 52), y + 58)], 7)
            else:
                for i in range(12):
                    o += circle(x + 45 + (i % 4) * 40, y + 50 + (i // 4) * 48, 11, P(9) if R.random() < .3 else P(1), 4)
    desk = box(X0, 1240, FW, 130, P(5), 8) + box(X0, 1370, FW, 700, P(3), 8)
    for x in range(20, W, 120):
        desk += box(x, 1270, 70, 40, P(2), 4) + line([(x + 35, 1270), (x + 50, 1215)], 10)
    return [(.4, o), (.8, desk)]


@bgset
def classroom(time):
    o = rect(X0, Y0, FW, FH, P(4)) + box(130, 380, 820, 540, P(2), 16)
    R = random.Random(3)
    for i in range(6):
        o += line([(200, 460 + i * 66), (200 + R.uniform(250, 620), 462 + i * 66)], 6, P(7), i, .6)
    desks = floor(1340, P(4), P(2))
    for y, s in ((1330, .7), (1520, 1.0)):
        for x in (20, 400, 780):
            desks += box(x, y, 280 * s, 34 * s, P(5), 6) + box(x + 20, y + 30, 20, 130 * s, P(3), 4) + box(x + 250 * s, y + 30, 20, 130 * s, P(3), 4)
    return [(.35, o), (.7, desks)]


@bgset
def tunnel(time):
    o = rect(X0, Y0, FW, FH, P(1))
    for i in range(6):
        r = 900 - i * 130
        o += ellipse(540, 960, r * .8, r * 1.15, P(1 + i % 2 * 1 + i // 2), 8)
    for s in (-1, 1):
        o += box(540 + s * 440 - 34, 300, 68, 1400, P(4), 7) + line([(540 + s * 440, 320), (540 + s * 200, 560)], 24, P(3))
        o += line([(540 + s * 60, 1150), (540 + s * 420, H + PAD)], 18, P(5))
    o += box(80, 280, 920, 72, P(4), 7)
    for i in range(7):
        y = 1180 + i * i * 17
        o += line([(470 - i * 46, y), (610 + i * 46, y)], 10 + i * 2, P(3))
    return [(.5, o)]


@bgset
def ship_deck(time):
    o = sky(time, 1100) + rect(X0, 1050, FW, 900, P(2))
    for i in range(16):
        o += line([(X0, 1080 + i * i * 3.4), (300, 1070 + i * i * 3.4), (700, 1090 + i * i * 3.4), (W + PAD, 1078 + i * i * 3.4)], 4, P(4), i)
    funnel = ""
    for x in (660, 860):
        funnel += shape([(x, 1100), (x + 24, 620), (x + 150, 620), (x + 160, 1100)], P(3), 8, x) + box(x + 20, 590, 136, 56, P(1), 7)
    rail = floor(1450, P(5), P(3))
    for x in range(X0, W + PAD, 150):
        rail += box(x, 1240, 20, 230, P(6), 4)
    rail += box(X0, 1220, FW, 34, P(7), 6) + box(X0, 1330, FW, 18, P(6), 4)
    return [(.2, o), (.45, funnel), (.85, rail)]


@bgset
def cockpit(time):
    o = sky(time, 1100)
    frame = shape([(X0, Y0), (W + PAD, Y0), (W + PAD, 420), (860, 330), (220, 330), (X0, 420)], P(2), 8)
    for x in (110, 540, 970):
        frame += shape([(x - 30, 330), (x + 30, 330), (x + 60 * (x - 540) / 430 + 30, 1180), (x + 60 * (x - 540) / 430 - 30, 1180)], P(2), 7, x)
    panel = shape([(X0, 1200), (300, 1120), (780, 1120), (W + PAD, 1200), (W + PAD, H + PAD), (X0, H + PAD)], P(3), 9)
    for i in range(10):
        x, y = 90 + (i % 5) * 225, 1290 + (i // 5) * 190
        panel += circle(x, y, 70, P(1), 8) + line([(x, y), (x + 40, y - 30)], 7, P(9))
    return [(.15, o), (.5, frame), (.85, panel)]


# ------------------------------------------------------------------ exteriors
@bgset
def slum(time):
    back = skyline(1180, P(2), 3, 120, 300, windows=False)
    mid = ground(1270, P(4), P(2))
    for i, x in enumerate(range(-120, W + 60, 236)):
        mid += shack(x, 1100 + (i % 2) * 24, 200, 190, 20 + i * 5)
    front = shack(-170, 1420, 380, 330, 90) + shack(860, 1450, 390, 330, 96)
    wires = line([(X0, 760), (520, 850), (W + PAD, 750)], 4) + line([(X0, 830), (520, 930), (W + PAD, 830)], 3)
    for i, x in enumerate(range(120, 960, 150)):
        wires += shape([(x, 850), (x + 26, 840), (x + 58, 852), (x + 48, 872), (x + 50, 930), (x + 10, 928), (x + 8, 870)], P(5 + i % 3), 4, i)
    return [(.1, sky(time)), (.3, back), (.6, mid + wires), (.85, front)]


@bgset
def street(time):
    lit = 0 if time == "day" else .3
    back = skyline(1150, P(4 if time == "day" else 2), 11, 220, 560, lit=lit / 2)
    mid = skyline(1300, P(5 if time == "day" else 3), 27, 240, 420, 190, 300, True, lit) + ground(1300, P(4), P(2))
    for y in range(1420, 1920, 170):
        mid += shape([(520, y), (560, y), (570, y + 90), (510, y + 90)], P(6), 4, y)
    for x in (90, 990):
        mid += line([(x, 1420), (x, 760), (x + (80 if x < 500 else -80), 740)], 16) + circle(x + (90 if x < 500 else -90), 752, 34, P(9), 6)
    return [(.1, sky(time)), (.3, back), (.6, mid)]


@bgset
def village(time):
    back = shape([(X0, 1150), (120, 960), (380, 1060), (640, 900), (900, 1040), (W + PAD, 940), (W + PAD, 1300), (X0, 1300)], P(2), 6)
    mid = ground(1240, P(4), P(2)) + palm(90, 1260, 1.3, P(2)) + palm(1000, 1250, 1.1, P(2))
    for x, s in ((150, 1), (660, 1.15)):
        mid += box(x, 1120, 250 * s, 180 * s, P(5), 6, x) + shape([(x - 50, 1135), (x + 125 * s, 990), (x + 250 * s + 50, 1135)], P(3), 7, x + 1, False) + box(x + 90, 1190, 70, 110 * s, P(1), 5)
    return [(.1, sky(time)), (.3, back), (.6, mid)]


@bgset
def factory(time):
    o = ""
    for x, y, w in ((100, 560, 76), (270, 420, 90), (850, 620, 66)):
        o += box(x, y, w, 1150 - y, P(2), 6, x)
        for k in (y + 30, y + 96):
            o += box(x - 4, k, w + 8, 24, P(5), 4)
    for x in (420, 560, 700):
        o += shape([(x, 1150), (x, 900), (x + 62, 840), (x + 126, 900), (x + 126, 1150)], P(2), 6, x)
    o += box(30, 1020, 1000, 180, P(2), 6)
    for x in range(70, 990, 110):
        o += rect(x, 1070, 56, 40, P(8 if x % 3 == 0 else 1), .8)
    o += line([(40, 940), (1040, 990)], 18, P(2)) + line([(40, 990), (600, 1010), (1040, 940)], 9, P(2))
    fence = ground(1210, P(4), P(2))
    for x in range(X0, W + PAD, 74):
        fence += line([(x, 1250), (x, 1400)], 9, P(1))
    fence += line([(X0, 1280), (W + PAD, 1270)], 6, P(1)) + line([(X0, 1370), (W + PAD, 1365)], 6, P(1))
    return [(.1, sky(time)), (.35, o), (.6, fence)]


@bgset
def power_plant(time):
    o = ""
    for x, s in ((60, 1.0), (380, .8), (700, 1.15)):
        o += shape([(x, 1180), (x + 70 * s, 850), (x + 55 * s, 1180 - 560 * s), (x + 265 * s, 1180 - 560 * s), (x + 250 * s, 850), (x + 320 * s, 1180)], P(3), 7, x)
        o += ellipse(x + 160 * s, 1180 - 560 * s, 106 * s, 24 * s, P(1), 6)
    block = box(-40, 1060, 620, 210, P(2), 7) + box(120, 950, 220, 120, P(2), 7) + box(950, 560, 46, 700, P(2), 6)
    for y in range(590, 1200, 90):
        block += box(946, y, 54, 30, P(6), 4)
    return [(.1, sky(time)), (.3, o), (.5, block + ground(1260, P(4), P(2)))]


@bgset
def scrapyard(time):
    R = random.Random(17)
    back = skyline(1120, P(2), 6, 100, 260, windows=False)

    def heap(cx, base, w, h, n, seed):
        r = random.Random(seed)
        o = shape([(cx - w, base), (cx - w * .4, base - h * .7), (cx, base - h), (cx + w * .5, base - h * .6), (cx + w, base)], P(2), 7, seed)
        for i in range(n):
            u = r.random()
            x, y = cx + r.uniform(-w, w) * (1 - u * .7), base - u * h * .85
            kind = r.randrange(4)
            col = P(r.randint(3, 6))
            if kind == 0:
                o += circle(x, y, r.uniform(34, 70), P(1), 6) + circle(x, y, 20, col, 5)
            elif kind == 1:
                o += f'<g transform="rotate({r.uniform(-60, 60)},{x},{y})">' + box(x - 60, y - 24, r.uniform(90, 170), r.uniform(26, 70), col, 5, i) + "</g>"
            elif kind == 2:
                o += line([(x, y), (x + r.uniform(-110, 110), y - r.uniform(20, 110))], 16, col, i)
            else:
                o += shape([(x - 50, y), (x, y - 50), (x + 60, y - 14), (x + 30, y + 34)], col, 5, i)
        return o
    mid = ground(1250, P(4), P(2)) + heap(80, 1290, 330, 420, 46, 1) + heap(990, 1280, 360, 500, 56, 2)
    fence = ""
    for x in range(X0, W + PAD, 92):
        fence += box(x, 850 + R.uniform(-30, 30), 84, 420, P(3), 5, x)
    return [(.1, sky(time)), (.3, back), (.45, fence), (.65, mid)]


@bgset
def cemetery(time):
    R = random.Random(2)
    back = ""
    for x in range(X0, W + PAD, 116):
        y = 1150 + R.uniform(-30, 20)
        back += box(x + 44, y - 130, 22, 130, P(2), 4) + box(x + 18, y - 104, 74, 22, P(2), 4) + box(x, y, 100, 100, P(2), 4)
    mid = ground(1260, P(4), P(2))
    for x in (40, 320, 700, 940):
        y = 1330 + R.uniform(-30, 60)
        mid += shape([(x, y), (x, y - 190), (x + 70, y - 260), (x + 140, y - 190), (x + 140, y)], P(5), 7, x, False) + line([(x + 34, y - 160), (x + 106, y - 158)], 9) + line([(x + 40, y - 120), (x + 100, y - 119)], 7)
    return [(.1, sky(time)), (.35, back), (.65, mid)]


@bgset
def forest(time):
    back = "".join(tree(x, 1180, .9, P(2), x) for x in range(-40, W + 60, 190))
    mid = ground(1280, P(3), P(1)) + tree(40, 1400, 1.9, P(3), 5) + tree(1050, 1390, 2.1, P(3), 9)
    return [(.1, sky(time)), (.35, back), (.7, mid)]


@bgset
def sea(time):
    o = sky(time, 1150) + grad("sea", [(0, P(4), 1), (1, P(1), 1)]) + rect(X0, 1150, FW, H + PAD - 1150, "url(#sea)")
    waves = ""
    R = random.Random(6)
    for i in range(46):
        y = 1180 + (i / 46) ** 1.6 * 800
        x, w = R.uniform(-80, W), 40 + i * 4
        waves += line([(x, y), (x + w / 2, y - 8 - i * .3), (x + w, y)], 3 + i * .12, P(7), i, .5)
    return [(.1, o), (.6, waves)]


@bgset
def mountain(time):
    a = shape([(X0, 1250), (170, 760), (330, 960), (600, 520), (860, 900), (980, 800), (W + PAD, 1000), (W + PAD, 1400), (X0, 1400)], P(3), 7)
    a += shape([(515, 650), (600, 520), (690, 660), (640, 635), (600, 690), (555, 630)], P(9), 4)
    b = ground(1260, P(5), P(2)) + "".join(tree(x, 1330, .55, P(2), x) for x in (60, 190, 900, 1020))
    return [(.1, sky(time)), (.3, a), (.65, b)]


@bgset
def field(time):
    back = "".join(tree(x, 1140, .4, P(2), x) for x in range(0, W + 60, 130))
    mid = ground(1130, P(5), P(2), 9, 20)
    R = random.Random(12)
    for i in range(420):
        y = 1170 + (i / 420) ** 1.3 * 720
        x, s = R.uniform(X0, W + PAD), .4 + (y - 1170) / 620
        mid += line([(x, y), (x + R.uniform(-16, 16) * s, y - R.uniform(40, 80) * s)], 3 + 3 * s, P(R.randint(2, 7)), i)
    return [(.1, sky(time)), (.3, back), (.7, mid)]


@bgset
def dam(time):
    back = shape([(X0, 700), (200, 560), (420, 760), (700, 620), (W + PAD, 760), (W + PAD, 1300), (X0, 1300)], P(3), 6)
    wall = shape([(-40, 830), (1120, 830), (1040, 1300), (40, 1300)], P(6), 9)
    for x in range(110, 1000, 150):
        wall += box(x, 830, 50, 440, P(5), 5) + box(x + 60, 880, 70, 90, P(2), 5)
    wall += box(-60, 790, 1200, 50, P(7), 7)
    return [(.1, sky(time)), (.25, back), (.5, wall), (.7, ground(1300, P(4), P(1)))]


@bgset
def station(time):
    roof = box(X0, 260, FW, 90, P(2), 8)
    for x in (100, 500, 900):
        roof += box(x, 350, 40, 950, P(3), 6)
    roof += circle(540, 470, 90, P(8), 9) + line([(540, 470), (540, 415)], 8) + line([(540, 470), (582, 486)], 8) + line([(540, 350), (540, 380)], 8)
    train = box(-60, 780, 1200, 400, P(4), 9)
    for x in range(-20, W, 210):
        train += box(x, 850, 160, 160, P(1), 7)
    train += box(-60, 1060, 1200, 30, P(7), 4)
    for x in range(40, W, 260):
        train += circle(x, 1200, 52, P(1), 7)
    return [(.1, sky(time)), (.35, train), (.55, roof), (.75, floor(1270, P(5), P(2)))]


@bgset
def stadium(time):
    R = random.Random(21)
    o = ""
    for row in range(14):
        y = 520 + row * 52
        o += rect(X0, y, FW, 52, P(2 + row % 2))
        for x in range(X0, W + PAD, 46):
            o += circle(x + R.uniform(-8, 8), y + 24, 17, P(R.randint(4, 8)), 4)
    return [(.1, sky(time)), (.35, o), (.65, ground(1250, P(4), P(2)))]


@bgset
def market(time):
    back = skyline(1100, P(2), 33, 200, 420)
    mid = ground(1260, P(4), P(2))
    for i, x in enumerate((-60, 330, 720)):
        mid += box(x + 20, 1040, 20, 320, P(3), 5) + box(x + 340, 1040, 20, 320, P(3), 5) + box(x, 1200, 380, 160, P(5), 7)
        mid += shape([(x - 20, 1040), (x + 20, 940), (x + 360, 940), (x + 400, 1040)], P(4 + i), 7, x, False)
        for k in range(6):
            mid += circle(x + 60 + k * 52, 1190, 30, P(6 + (k + i) % 3), 5)
    return [(.1, sky(time)), (.3, back), (.65, mid)]


@bgset
def stairs(time):
    o = bricks(P(2), P(1))
    s = ""
    for i in range(10):
        x, y = -60 + i * 116, 1600 - i * 108
        s += box(x, y, W + PAD - x, 112, P(5 if i % 2 else 4), 7, i) + line([(x, y + 18), (W + PAD, y + 18)], 4, P(7), i, .6)
    return [(.35, o), (.9, s)]


@bgset
def ground_top(time):
    R = random.Random(3)
    o = rect(X0, Y0, FW, FH, P(4))
    for _ in range(520):
        o += ellipse(R.uniform(X0, W + PAD), R.uniform(Y0, H + PAD), R.uniform(2, 11), R.uniform(2, 8), P(R.choice([2, 3, 5])), 0, .75)
    for _ in range(14):
        x, y = R.uniform(0, W), R.uniform(0, H)
        o += line([(x, y), (x + R.uniform(-60, 60), y + 40), (x + R.uniform(-90, 90), y + 110)], 3, P(2), int(x))
    return [(.8, o)]


@bgset
def spotlight(time):
    o = grad("spot", [(0, P(5), 1), (.55, P(3), 1), (1, P(1), 1)], "radial") + rect(X0, Y0, FW, FH, P(1)) + circle(540, 860, 1100, "url(#spot)")
    return [(.3, o)]


@bgset
def black(time):
    return [(0, rect(X0, Y0, FW, FH, "#040603"))]


@cached
def set_layers(name, time):
    return tuple((d, raster(body, X0, Y0, FW, FH, (0, 0))) for d, body in SETS[name](time))
