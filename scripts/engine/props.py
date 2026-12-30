"""Props. Each entry: (width, height, svg_body()) with anchor at bottom-centre."""
from .core import P, G, INK, Ctx, cached, raster, shape, line, box, circle, ellipse, grad

PROPS = {}


def prop(w, h):
    def reg(fn):
        PROPS[fn.__name__] = (w, h, fn)
        return fn
    return reg


def T(x, y, s, size, col=None, anchor="middle"):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="700" text-anchor="{anchor}" fill="{col or G[0]}" font-family="Crimson Text">{s}</text>'


@prop(520, 300)
def table():
    return box(40, 60, 440, 50, G[5], 7) + box(70, 110, 34, 180, G[3], 6) + box(416, 110, 34, 180, G[3], 6) + line([(60, 74), (460, 76)], 4, G[7])

@prop(640, 360)
def bed():
    return box(20, 40, 44, 300, G[3]) + box(576, 150, 40, 190, G[3]) + box(50, 180, 540, 90, G[8]) + shape([(150, 186), (240, 130), (420, 160), (590, 140), (590, 230), (150, 230)], G[5], 6) + shape([(66, 180), (80, 140), (160, 144), (176, 182)], G[9], 6)

@prop(240, 360)
def chair():
    return box(30, 10, 30, 340, G[3]) + box(30, 180, 180, 34, G[5]) + box(180, 214, 30, 136, G[3]) + box(50, 40, 14, 100, G[4])

@prop(330, 220)
def pot():
    return shape([(30, 70), (300, 70), (270, 210), (60, 210)], G[2], 8, 1, False) + ellipse(165, 70, 140, 26, G[4], 7) + ellipse(165, 70, 112, 16, G[1])

@prop(280, 80)
def plate():
    return ellipse(140, 40, 132, 32, G[8], 7) + ellipse(140, 38, 92, 19, G[6], 4)

@prop(160, 360)
def candle():
    return (grad("fg", [(0, "#fff", .55), (1, "#fff", 0)], "radial") + circle(80, 80, 78, "url(#fg)") + box(56, 130, 48, 220, G[8]) +
            shape([(80, 40), (104, 92), (80, 124), (56, 92)], G[9], 5) + line([(80, 110), (80, 130)], 5))

@prop(180, 320)
def lantern():
    return grad("lg", [(0, "#fff", .6), (1, "#fff", 0)], "radial") + circle(90, 180, 90, "url(#lg)") + line([(50, 90), (90, 20), (130, 90)], 9) + box(40, 90, 100, 30, G[2]) + shape([(52, 120), (128, 120), (146, 270), (34, 270)], G[8], 7, 2, False) + box(30, 270, 120, 36, G[2])

@prop(230, 440)
def phone():
    return box(10, 10, 210, 420, G[1], 10) + box(28, 44, 174, 340, G[5], 4) + circle(115, 408, 13, G[4]) + circle(115, 26, 7, G[4])

@prop(420, 340)
def tv():
    return box(20, 60, 380, 250, G[3], 9) + box(46, 86, 260, 196, G[1], 6) + line([(70, 110), (150, 190)], 5, G[6]) + circle(354, 120, 18, G[7], 5) + circle(354, 180, 18, G[7], 5) + line([(160, 60), (100, 5)], 7) + line([(220, 60), (300, 5)], 7) + box(60, 310, 30, 24, G[2]) + box(330, 310, 30, 24, G[2])

@prop(400, 500)
def newspaper():
    o = box(10, 10, 380, 480, G[9], 8) + T(200, 76, "DAILY NEWS", 54) + line([(30, 96), (370, 96)], 7) + box(40, 120, 320, 150, G[5], 5)
    for i in range(9):
        o += line([(40, 300 + i * 20), (180, 300 + i * 20)], 5, G[3], i) + line([(220, 300 + i * 20), (360, 300 + i * 20)], 5, G[3], i)
    return o

@prop(360, 460)
def document():
    o = box(10, 10, 340, 440, G[9], 8)
    for i in range(13):
        o += line([(45, 70 + i * 28), (315 - (i % 3) * 40, 70 + i * 28)], 6, G[3], i)
    return o + circle(270, 380, 40, "none", 7)

@prop(300, 150)
def money():
    o = ""
    for dx, dy in ((0, 26), (12, 12), (24, 0)):
        o += box(10 + dx, 16 + dy, 250, 104, G[7], 6) + circle(135 + dx, 68 + dy, 30, G[5], 5)
    return o

@prop(240, 320)
def barrel():
    return box(30, 30, 180, 270, G[4], 8) + ellipse(120, 30, 90, 22, G[6], 7) + box(18, 90, 204, 22, G[2], 5) + box(18, 220, 204, 22, G[2], 5) + line([(90, 140), (150, 200)], 16, Ctx.accent) + line([(150, 140), (90, 200)], 16, Ctx.accent)

@prop(260, 260)
def capsule():
    g = grad("cg", [(0, Ctx.accent, .9), (1, Ctx.accent, 0)], "radial")
    return (g + circle(130, 130, 128, "url(#cg)") + box(60, 80, 140, 130, G[4], 9) + ellipse(130, 80, 70, 22, G[6], 8) + ellipse(130, 210, 70, 22, G[3], 8) +
            circle(130, 145, 34, Ctx.accent, 8) + circle(130, 145, 14, "#fff"))

@prop(300, 300)
def radiation_sign():
    o = shape([(150, 8), (292, 268), (8, 268)], G[8], 10, 1, False) + circle(150, 182, 18, INK)
    for a in (0, 120, 240):
        o += f'<path transform="rotate({a},150,182)" d="M136 158 L112 116 A76 76 0 0 1 188 116 L164 158 Z" fill="{INK}"/>'
    return o

@prop(300, 300)
def warning_sign():
    return shape([(150, 14), (290, 270), (10, 270)], G[8], 11, 2, False) + box(135, 100, 30, 100, INK, 0) + circle(150, 232, 18, INK)

@prop(620, 600)
def machine():
    return (box(440, 90, 90, 480, G[5], 9) + box(380, 560, 210, 34, G[3]) + box(150, 110, 320, 60, G[6], 8) +
            shape([(40, 80), (210, 60), (250, 130), (240, 290), (180, 330), (80, 320), (30, 250)], G[7], 10) +
            circle(140, 210, 72, G[4], 9) + circle(140, 210, 32, G[1], 7) + box(96, 318, 90, 60, G[3]) + circle(485, 130, 30, G[2], 7) +
            line([(470, 250), (500, 250)], 8) + line([(470, 290), (500, 290)], 8))

@prop(180, 320)
def jar():
    return grad("jg", [(0, Ctx.accent, .85), (1, Ctx.accent, 0)], "radial") + circle(90, 190, 90, "url(#jg)") + box(40, 80, 100, 220, G[8], 7, 3, .45) + box(52, 46, 76, 36, G[4]) + ellipse(90, 260, 36, 26, Ctx.accent)

@prop(380, 130)
def hammer():
    return box(20, 48, 280, 34, G[5]) + box(280, 14, 84, 106, G[2], 8) + line([(70, 50), (70, 80)], 12, G[9]) + line([(100, 50), (100, 80)], 12, G[9])

@prop(300, 130)
def key():
    return circle(70, 65, 52, "none", 0) + f'<circle cx="70" cy="65" r="44" fill="none" stroke="{G[7]}" stroke-width="22"/>' + box(112, 54, 170, 24, G[7]) + box(230, 76, 20, 32, G[7]) + box(264, 76, 18, 24, G[7])

@prop(220, 220)
def bucket():
    return line([(30, 60), (110, 6), (190, 60)], 8) + shape([(28, 56), (192, 56), (170, 208), (50, 208)], G[5], 8, 1, False) + ellipse(110, 56, 82, 16, G[2], 6)

@prop(300, 300)
def sack():
    return shape([(80, 60), (130, 80), (170, 80), (220, 60), (210, 100), (275, 180), (260, 285), (40, 285), (25, 180), (90, 100)], G[7], 8) + line([(88, 98), (212, 98)], 12, G[3])

@prop(260, 300)
def teddy():
    o = circle(70, 56, 34, G[5], 7) + circle(190, 56, 34, G[5], 7) + ellipse(130, 215, 74, 82, G[5], 8) + circle(130, 105, 76, G[6], 8)
    o += circle(104, 90, 10, INK) + line([(146, 80), (166, 100)], 7) + line([(166, 80), (146, 100)], 7) + ellipse(130, 126, 32, 24, G[8], 5) + circle(130, 116, 8, INK)
    for x, y in ((48, 190), (212, 190), (80, 278), (180, 278)):
        o += circle(x, y, 28, G[5], 7)
    return o

@prop(220, 220)
def ball():
    return circle(110, 110, 100, G[8], 8) + line([(12, 100), (110, 130), (208, 100)], 7) + line([(80, 16), (60, 110), (90, 204)], 7)

@prop(330, 270)
def book():
    return shape([(10, 40), (160, 70), (320, 40), (320, 240), (165, 262), (10, 240)], G[9], 8, 1, False) + line([(165, 68), (165, 258)], 6) + "".join(line([(34, 90 + i * 30), (140, 108 + i * 30)], 4, G[4], i) + line([(190, 108 + i * 30), (296, 90 + i * 30)], 4, G[4], i) for i in range(5))

@prop(300, 300)
def clock():
    o = circle(150, 150, 138, G[8], 12) + line([(150, 150), (150, 66)], 12) + line([(150, 150), (208, 170)], 14) + circle(150, 150, 12, INK)
    for i in range(12):
        o += f'<line x1="150" y1="28" x2="150" y2="48" stroke="{INK}" stroke-width="7" transform="rotate({i * 30},150,150)"/>'
    return o

@prop(340, 270)
def suitcase():
    return f'<rect x="120" y="14" width="100" height="70" rx="20" fill="none" stroke="{INK}" stroke-width="18"/>' + box(20, 66, 300, 190, G[4], 9) + box(70, 66, 26, 190, G[2], 5) + box(244, 66, 26, 190, G[2], 5)

@prop(440, 230)
def rubble():
    o = ""
    for i, (x, y, s) in enumerate(((20, 180, 1.1), (120, 190, 1.4), (260, 185, 1.2), (340, 195, .8), (80, 130, .9), (200, 120, 1.1), (160, 70, .7))):
        o += shape([(x, y), (x + 26 * s, y - 50 * s), (x + 78 * s, y - 40 * s), (x + 90 * s, y + 8), (x + 30 * s, y + 24)], G[4 + i % 4], 7, i, False)
    return o

@prop(420, 500)
def tree_prop():
    o = box(185, 300, 50, 195, G[2])
    for x, y, r in ((110, 230, 100), (300, 230, 110), (210, 130, 120), (210, 270, 90)):
        o += circle(x, y, r, G[4], 8)
    return o

@prop(300, 520)
def water_pump():
    return box(70, 90, 60, 420, G[5], 8) + box(40, 70, 180, 50, G[4]) + box(190, 110, 50, 60, G[4]) + line([(80, 80), (20, 20), (10, 90)], 22, G[3]) + box(30, 490, 190, 26, G[3])

@prop(760, 440)
def truck():
    o = box(20, 70, 480, 270, G[5], 10) + shape([(500, 140), (640, 140), (735, 250), (740, 340), (500, 340)], G[6], 10, 1, False) + shape([(540, 165), (625, 165), (690, 245), (540, 245)], G[1], 7, 2, False)
    for x in (130, 260, 620):
        o += circle(x, 350, 72, G[1], 9) + circle(x, 350, 30, G[6], 6)
    return o

@prop(700, 360)
def car():
    o = shape([(20, 270), (40, 170), (150, 160), (240, 50), (470, 50), (560, 165), (670, 185), (680, 270)], G[5], 10) + shape([(262, 70), (350, 70), (350, 160), (186, 160)], G[1], 7, 2, False) + shape([(372, 70), (455, 70), (522, 160), (372, 160)], G[1], 7, 3, False)
    for x in (170, 530):
        o += circle(x, 275, 68, G[1], 9) + circle(x, 275, 28, G[7], 6)
    return o

@prop(860, 450)
def bus():
    o = box(20, 30, 820, 340, G[6], 10)
    for x in range(60, 780, 130):
        o += box(x, 80, 105, 120, G[1], 7)
    o += box(20, 240, 820, 36, G[3], 4)
    for x in (170, 690):
        o += circle(x, 370, 68, G[1], 9) + circle(x, 370, 28, G[7], 6)
    return o

@prop(760, 420)
def ambulance():
    o = box(20, 60, 500, 270, G[9], 10) + shape([(520, 120), (640, 120), (735, 235), (740, 330), (520, 330)], G[9], 10, 1, False) + shape([(550, 145), (625, 145), (692, 230), (550, 230)], G[1], 7, 2, False)
    o += box(230, 120, 50, 150, G[2], 0) + box(180, 170, 150, 50, G[2], 0) + box(200, 24, 110, 40, Ctx.accent, 7)
    for x in (140, 620):
        o += circle(x, 340, 68, G[1], 9) + circle(x, 340, 28, G[6], 6)
    return o

@prop(600, 330)
def boat():
    return shape([(10, 150), (590, 150), (490, 300), (110, 300)], G[3], 10, 1, False) + line([(30, 180), (570, 180)], 8, G[7]) + box(290, 20, 20, 130, G[5]) + shape([(312, 24), (460, 120), (312, 130)], G[8], 8, 2, False)

@prop(960, 620)
def ship():
    o = shape([(10, 330), (950, 300), (860, 560), (120, 560)], G[2], 11, 1, False) + box(230, 220, 500, 110, G[8], 9) + box(300, 140, 360, 82, G[8], 9)
    for i, x in enumerate((340, 450, 560)):
        o += shape([(x, 140), (x + 16, 30), (x + 78, 30), (x + 82, 140)], G[5], 8, i) + box(x + 14, 14, 66, 30, G[1], 5)
    for x in range(150, 860, 56):
        o += circle(x, 390, 11, G[9], 4)
    return o

@prop(900, 320)
def airplane():
    return shape([(30, 170), (130, 120), (760, 116), (860, 140), (880, 165), (840, 195), (130, 210)], G[8], 9) + shape([(120, 130), (40, 14), (130, 14), (250, 122)], G[6], 8) + shape([(360, 185), (250, 310), (340, 310), (540, 190)], G[5], 8) + "".join(circle(x, 150, 14, G[2], 4) for x in range(270, 760, 52))

@prop(440, 300)
def tent():
    return shape([(10, 290), (220, 20), (430, 290)], G[6], 10, 1, False) + shape([(160, 290), (220, 130), (280, 290)], G[1], 8, 2, False) + line([(220, 20), (220, 130)], 6)

@prop(220, 320)
def headstone():
    return shape([(20, 310), (20, 100), (110, 14), (200, 100), (200, 310)], G[6], 10, 1, False) + line([(60, 130), (160, 132)], 10) + line([(70, 180), (150, 181)], 8) + line([(76, 220), (144, 221)], 8)

@prop(620, 200)
def shroud():
    return shape([(10, 170), (60, 90), (120, 60), (180, 95), (300, 80), (500, 100), (545, 58), (590, 92), (606, 170)], G[8], 8) + line([(170, 100), (200, 170)], 5) + line([(380, 92), (365, 170)], 5) + box(0, 168, 620, 20, G[2], 0)

@prop(400, 370)
def lungs():
    o = box(186, 10, 28, 180, G[6], 7)
    for s in (-1, 1):
        o += shape([(200 + s * 18, 110), (200 + s * 92, 70), (200 + s * 160, 190), (200 + s * 172, 330), (200 + s * 92, 354), (200 + s * 24, 302)], G[7], 9, s + 4)
        for a, b in (((200 + s * 22, 180), (200 + s * 110, 148)), ((200 + s * 22, 224), (200 + s * 124, 264)), ((200 + s * 62, 240), (200 + s * 82, 314))):
            o += line([a, b], 8)
    return o

@prop(260, 300)
def gas_mask():
    return shape([(30, 60), (130, 10), (230, 60), (225, 190), (170, 250), (90, 250), (35, 190)], G[3], 10) + circle(85, 105, 38, G[8], 9) + circle(175, 105, 38, G[8], 9) + circle(130, 220, 56, G[5], 9) + circle(130, 220, 26, G[1], 5)

@prop(120, 400)
def syringe():
    return line([(60, 4), (60, 80)], 6) + box(30, 80, 60, 210, G[9], 7) + box(40, 180, 40, 100, Ctx.accent, 0) + box(10, 290, 100, 22, G[5]) + box(48, 312, 24, 60, G[5]) + box(24, 368, 72, 24, G[5])

@prop(360, 240)
def radio():
    o = line([(70, 50), (10, 4)], 7) + box(20, 50, 320, 180, G[4], 9) + circle(105, 140, 62, G[2], 7)
    for y in range(100, 190, 18):
        o += line([(62, y), (148, y)], 4, G[6])
    return o + box(196, 90, 120, 46, G[8], 5) + circle(220, 184, 18, G[7], 5) + circle(286, 184, 18, G[7], 5)

@prop(330, 250)
def cart():
    return line([(10, 40), (90, 90)], 12) + shape([(60, 70), (310, 70), (270, 170), (100, 170)], G[4], 8, 1, False) + circle(185, 200, 42, G[1], 7) + circle(185, 200, 14, G[7])

@prop(520, 560)
def door():
    return box(40, 20, 440, 530, G[2], 10) + box(75, 55, 370, 495, G[4], 8) + box(115, 95, 290, 180, G[3], 5) + box(115, 320, 290, 180, G[3], 5) + circle(405, 300, 20, G[8], 5)


@prop(300, 420)
def geiger_counter():
    o = line([(230, 180), (285, 260), (250, 340)], 12) + box(216, 320, 56, 90, G[3], 8)
    o += box(20, 30, 230, 220, G[6], 10) + box(42, 52, 186, 112, G[9], 7)
    o += line([(62, 140), (100, 96), (135, 82), (170, 96), (208, 140)], 6, G[3]) + line([(135, 150), (196, 88)], 10, "#e8402c")
    o += circle(135, 152, 12, INK) + circle(75, 208, 20, G[2], 6) + circle(135, 208, 20, G[2], 6) + circle(195, 208, 20, Ctx.accent, 6)
    return o

@prop(600, 420)
def gauge():
    o = box(20, 20, 560, 380, G[5], 12) + box(50, 50, 500, 280, G[9], 8)
    o += '<path d="M110 290 A190 190 0 0 1 490 290" fill="none" stroke="#141613" stroke-width="12"/>'
    o += '<path d="M434 156 A190 190 0 0 1 490 290" fill="none" stroke="#e8402c" stroke-width="34"/>'
    for i in range(9):
        o += f'<line x1="120" y1="290" x2="152" y2="290" stroke="#141613" stroke-width="8" transform="rotate({i * 22.5},300,290)"/>'
    return o + line([(300, 290), (466, 236)], 16, "#e8402c") + circle(300, 290, 26, INK)

@prop(300, 300)
def rice_sack():
    return PROPS["sack"][2]() + T(150, 215, "RICE", 66)


def custom_prop(name, w, h, svg):
    """Register a story-supplied SVG prop. Tokens: {p0}-{p9} theme, {g0}-{g9} grey, {ink}, {accent}."""
    def body():
        s = svg
        for i in range(10):
            s = s.replace("{p%d}" % i, P(i)).replace("{g%d}" % i, G[i])
        return s.replace("{ink}", INK).replace("{accent}", Ctx.accent)
    PROPS[name] = (w, h, body)


@cached
def prop_sprite(name, boil):
    w, h, fn = PROPS[name]
    m = 24
    return raster(fn(), -m, -m, w + 2 * m, h + 2 * m, (w / 2, h))
