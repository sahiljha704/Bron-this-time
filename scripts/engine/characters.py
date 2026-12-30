"""Puppet characters: layered busts (head, torso, pupils, hands) and posable full figures."""
import functools, math, random
from .core import (cached as small_cache, Ctx, GREY as G, INK, raster, shape, line, box, circle, ellipse, mirror, Sprite, mix)

TYPES = {
    # type: (hair, headwear, facial, outfit)
    "boy": ("bowl", "none", "none", "striped"), "girl": ("pigtails", "none", "none", "dress"),
    "man": ("side", "none", "mustache", "shirt"), "woman": ("bun", "none", "none", "dress"),
    "old_man": ("bald", "none", "beard", "vest"), "old_woman": ("bun", "scarf", "none", "sari"),
    "teen_boy": ("messy", "none", "none", "shirt"), "teen_girl": ("long", "none", "none", "tshirt"),
}
HAIR = ["bowl", "side", "short", "messy", "long", "bun", "pigtails", "curly", "bald"]
HEADWEAR = ["none", "scarf", "cap", "hardhat", "nurse", "helmet"]
FACIAL = ["none", "mustache", "beard", "stubble"]
OUTFIT = ["striped", "tshirt", "shirt", "vest", "dress", "sari", "suit", "labcoat", "uniform", "coverall", "hoodie", "kurta"]
EXPR = ["neutral", "wide", "terror", "irritated", "closed", "sad", "suspicious", "happy", "pain", "empty"]
MOUTH = ["closed", "o", "open", "grit", "frown", "smile", "scream"]
EXPR_MOUTH = {"neutral": "closed", "wide": "o", "terror": "grit", "irritated": "grit", "closed": "closed",
              "sad": "frown", "suspicious": "closed", "happy": "smile", "pain": "open", "empty": "closed"}
BUST_HANDS = ["none", "face", "mouth", "eyes", "up", "hold"]
POSES = ["idle", "walk", "run", "reach", "hands_up", "cover_face", "point", "hold", "carry", "wave", "kneel", "lie", "cough"]

SKIN = {"light": 7, "medium": 6, "tan": 5, "dark": 4}
CLOTH = {"striped": 7, "tshirt": 6, "shirt": 3, "vest": 7, "dress": 7, "sari": 4, "suit": 2, "labcoat": 8,
         "uniform": 3, "coverall": 4, "hoodie": 3, "kurta": 8}


def spec(d):
    """Normalise a cast entry into a hashable tuple."""
    t = d.get("type", "boy")
    hair, hw, fac, out = TYPES[t]
    return (t, d.get("hair", hair), d.get("headwear", hw), d.get("facial", fac), d.get("outfit", out),
            d.get("skin", "tan"), bool(d.get("glasses", False)), d.get("mask", "none"), d.get("age_grey", t.startswith("old")))


def is_child(t):
    return t in ("boy", "girl")


# ------------------------------------------------------------------ head
def head_svg(sp, expr="neutral", mouth=None, blink=False, boil=0):
    t, hair, hw, facial, outfit, skin_n, glasses, mask, grey = sp
    mouth = mouth or EXPR_MOUTH[expr]
    k = boil * 131
    base = SKIN.get(skin_n, 5)
    skin, lite, dark, deep = G[base], mix(G[base], G[9], .3), mix(G[base], G[0], .28), mix(G[base], G[0], .48)
    hairc, hairl = (G[7], G[8]) if grey else (G[0], G[2])
    child, male = is_child(t), t in ("man", "old_man", "teen_boy")
    face = [(-150, -130), (-80, -196), (80, -196), (150, -130), (158, 0), (134, 108 if not male else 128),
            (74 if not male else 92, 186), (0, 214), (-74 if not male else -92, 186), (-134, 108 if not male else 128), (-158, 0)]
    if child:
        face = [(x * 1.02, y if y < 100 else 100 + (y - 100) * .8) for x, y in face]
    o = []
    # hair / headwear behind the face
    if hw == "scarf":
        o.append(shape([(-188, -150), (-90, -252), (90, -252), (188, -150), (222, 40), (250, 270), (282, 420), (130, 380),
                        (0, 250), (-130, 380), (-282, 420), (-250, 270), (-222, 40)], G[2], 7, 11 + k))
    if hair in ("long", "bun"):
        o.append(shape([(-170, -140), (-80, -232), (80, -232), (170, -140), (192, 60), (206 if hair == "long" else 140, 300 if hair == "long" else 90),
                        (0, 180), (-206 if hair == "long" else -140, 300 if hair == "long" else 90), (-192, 60)], hairc, 6, 12 + k))
    if hair == "bun":
        o.append(shape([(-80, -232), (-40, -292), (40, -292), (80, -232), (0, -200)], hairc, 6, 13 + k))
    if hair == "pigtails":
        for s in (-1, 1):
            o.append(shape([(s * 130, -90), (s * 230, -30), (s * 245, 100), (s * 205, 170), (s * 168, 60)], hairc, 6, 14 + k))
            o.append(ellipse(s * 162, -50, 20, 26, G[8], 5))
    # ears
    for s in (-1, 1):
        o.append(shape([(s * 146, -40), (s * 196, -52), (s * 208, -2), (s * 186, 62), (s * 146, 66)], skin, 6, 15 + k + s))
        o.append(line([(s * 164, -26), (s * 186, -20), (s * 178, 24), (s * 164, 30)], 4))
    # face + cel shading
    from .core import rough
    d = rough(face, True, True, 0, 5)
    o.append(f'<clipPath id="face"><path d="{d}"/></clipPath>')
    o.append(shape(face, skin, 0, 5 + k))
    o.append('<g clip-path="url(#face)">')
    o.append(shape([(86, -180), (190, -130), (200, 260), (10, 260), (96, 150), (130, 40), (112, -60)], dark, 0, 21 + k))
    o.append(shape([(-96, -140), (6, -156), (38, -106), (-40, -78), (-108, -92)], lite, 0, 22 + k))
    o.append(shape([(-142, 52), (-92, 72), (-70, 108), (-114, 116)], lite, 0, 23 + k))
    for s in (-1, 1):  # eye sockets
        o.append(shape([(s * 16, -54), (s * 68, -92), (s * 132, -66), (s * 142, 6), (s * 96, 56), (s * 34, 36)], deep, 0, 24 + k + s))
        o.append(shape([(s * 30, -40), (s * 74, -74), (s * 120, -52), (s * 126, 0), (s * 90, 38), (s * 40, 24)], dark, 0, 26 + k + s))
    o.append(shape([(-120, 190), (0, 176), (120, 190), (90, 240), (-90, 240)], dark, 0, 28 + k))
    o.append('</g>')
    o.append(shape(face, "none", 7, 5 + k))
    if grey:
        for y, w in ((-128, 80), (-108, 60)):
            o.append(line([(-w, y), (0, y - 8), (w, y)], 3, seed=y + k))
    # eyes
    wide = expr in ("wide", "terror")
    for s in (-1, 1):
        ex, ey = s * 72, -14
        rx, ry = (52, 55) if wide else (47, 40)
        if expr == "closed" or blink:
            o.append(shape([(ex - 46, ey), (ex, ey - 26), (ex + 46, ey), (ex, ey + 18)], dark, 4, 30 + k + s))
            o.append(line([(ex - 46, ey + 2), (ex, ey + 18), (ex + 46, ey + 2)], 8))
            for i in (-28, 0, 28):
                o.append(line([(ex + i, ey + 15), (ex + i * 1.2, ey + 30)], 3))
        else:
            eye = [(ex - rx, ey), (ex - rx * .65, ey - ry * .8), (ex + rx * .15, ey - ry), (ex + rx, ey - 6),
                   (ex + rx * .6, ey + ry * .72), (ex - rx * .3, ey + ry * .82)]
            o.append(shape(eye, G[9], 6, 31 + k + s, j=.8))
            o.append(ellipse(ex, ey - ry * .62, rx * .7, ry * .2, G[7], 0, .7))
            if expr in ("wide", "terror", "irritated", "empty", "pain"):
                R = random.Random(40 + s)
                veins = G[2] if expr in ("irritated", "pain") else G[4]
                for i in range(10):
                    a = i * .63 + R.uniform(-.2, .2)
                    p = (ex + math.cos(a) * rx * .84, ey + math.sin(a) * ry * .76)
                    q = ((p[0] + ex) / 2 + R.uniform(-13, 13), (p[1] + ey) / 2 + R.uniform(-13, 13))
                    m = ((p[0] + q[0]) / 2 + R.uniform(-9, 9), (p[1] + q[1]) / 2 + R.uniform(-9, 9))
                    o.append(line([p, m, q], 3.2 if expr in ("irritated", "pain") else 2, veins, i + k))
            lid = {"suspicious": .62, "irritated": .42, "pain": .55, "sad": .38, "empty": .2, "happy": .3, "neutral": .12}.get(expr, 0)
            if lid:
                drop = ey - ry + 2 * ry * lid
                tilt = -14 * s if expr in ("sad", "pain") else 0
                o.append(shape([(ex - rx - 4, ey - 4), (ex - rx * .6, ey - ry - 6), (ex + rx * .3, ey - ry - 8), (ex + rx + 4, ey - 8),
                                (ex + rx * .5, drop + tilt), (ex - rx * .5, drop - tilt)], dark, 5, 33 + k + s, j=.8))
            o.append(line([(ex - rx - 4, ey), (ex - rx * .55, ey - ry - 2), (ex + rx * .35, ey - ry - 4), (ex + rx + 6, ey - 12)], 9, seed=34 + k))
        o.append(line([(ex - 42, ey + 54), (ex, ey + 66), (ex + 42, ey + 50)], 3.5, seed=35 + k))
        if grey or expr in ("empty", "sad"):
            o.append(line([(ex - 34, ey + 70), (ex, ey + 80), (ex + 30, ey + 68)], 2.5, seed=36 + k))
        # brows
        by = -112 if wide else -90
        bw = 14 if male else 9
        inner = {"sad": -24, "pain": 14, "terror": -18, "suspicious": 20, "irritated": 20}.get(expr, 0)
        o.append(line([(s * 30, by + inner), (s * 78, by - 14 + inner * .4), (s * 128, by + 8)], bw, hairc if not grey else G[8], 37 + k + s))
    if expr in ("irritated", "pain", "sad"):
        for s in (-1, 1):
            o.append(shape([(s * 72 - 9, 34), (s * 72 + 9, 34), (s * 72 + 16, 104), (s * 72 + 2, 132), (s * 72 - 12, 102)], G[8], 3.5, 38 + k))
    # nose
    o.append(line([(12, -24), (20, 36), (40, 70), (18, 82)], 5, seed=39 + k))
    o.append(line([(-36, 70), (-24, 86), (-6, 78)], 5, seed=40 + k))
    o.append(ellipse(-16, 80, 7, 5, INK)), o.append(ellipse(14, 80, 7, 5, INK))
    lip = mix(skin, G[0], .4)
    my = 134
    if mouth == "closed":
        o.append(shape([(-50, my), (-18, my - 15), (0, my - 8), (18, my - 15), (50, my), (24, my + 20), (-24, my + 20)], lip, 4.5, 41 + k))
        o.append(line([(-48, my + 1), (0, my + 4), (48, my + 1)], 4, seed=42))
    elif mouth == "smile":
        o.append(shape([(-60, my - 14), (-20, my - 6), (20, my - 6), (60, my - 14), (32, my + 24), (-32, my + 24)], lip, 4.5, 41 + k))
        o.append(shape([(-42, my - 6), (42, my - 6), (26, my + 12), (-26, my + 12)], G[9], 3, 43 + k, False))
    elif mouth == "frown":
        o.append(line([(-48, my + 18), (-20, my - 4), (20, my - 4), (48, my + 18)], 7, seed=44 + k))
        o.append(line([(-22, my + 24), (0, my + 20), (22, my + 24)], 4, seed=45 + k))
    elif mouth in ("o", "open", "scream"):
        rx, ry = {"o": (34, 34), "open": (50, 30), "scream": (58, 58)}[mouth]
        o.append(shape([(-rx, my), (0, my - ry * .6), (rx, my), (rx * .8, my + ry), (0, my + ry * 1.3), (-rx * .8, my + ry)], lip, 5, 46 + k))
        o.append(shape([(-rx * .68, my + 3), (rx * .68, my + 3), (rx * .55, my + ry * .82), (0, my + ry), (-rx * .55, my + ry * .82)], INK, 0, 47 + k))
        o.append(box(-rx * .5, my - 2, rx, 13, G[9], 2.5, 48 + k))
        o.append(ellipse(0, my + ry * .78, rx * .38, ry * .2, G[3]))
    else:  # grit
        o.append(shape([(-66, my), (-24, my - 14), (0, my - 8), (24, my - 14), (66, my), (36, my + 32), (-36, my + 32)], lip, 5, 49 + k))
        o.append(shape([(-50, my + 1), (50, my + 1), (30, my + 23), (-30, my + 23)], G[9], 3, 50 + k, False))
        for x in range(-30, 36, 15):
            o.append(line([(x, my + 3), (x, my + 21)], 2.5))
        o.append(line([(-44, my + 12), (44, my + 12)], 2))
    fc = G[8] if grey else G[0]
    if facial == "mustache":
        o.append(shape([(-88, 128), (-40, 96), (0, 108), (40, 96), (88, 128), (36, 116), (0, 124), (-36, 116)], fc, 4, 51 + k))
    elif facial == "beard":
        o.append(shape([(-140, 70), (-70, 118), (-44, 104), (0, 114), (44, 104), (70, 118), (140, 70), (120, 190), (60, 262), (0, 284),
                        (-60, 262), (-120, 190)], fc, 6, 52 + k))
        o.append(shape([(-34, 140), (34, 140), (24, 160), (-24, 160)], lip, 3, 53 + k))
        for i in range(-3, 4):
            o.append(line([(i * 26, 190), (i * 30, 244 - abs(i) * 10)], 3, seed=i + k))
    elif facial == "stubble":
        R = random.Random(9)
        for _ in range(120):
            x, y = R.uniform(-100, 100), R.uniform(95, 200)
            if not (abs(x) < 60 and 115 < y < 170):
                o.append(circle(x, y, 2.4, deep))
    # hair front
    if hair == "bowl":
        o.append(shape([(-164, -30), (-176, -140), (-116, -230), (0, -254), (120, -228), (174, -138), (164, -30), (138, -100), (104, -138),
                        (64, -116), (34, -146), (-8, -122), (-40, -150), (-82, -126), (-112, -140), (-142, -90)], hairc, 6, 54 + k, False, 2.5))
    elif hair in ("side", "short"):
        o.append(shape([(-160, -40), (-170, -150), (-92, -232), (30, -248), (132, -212), (174, -126), (160, -40), (136, -126), (30, -162),
                        (-30, -138) if hair == "side" else (0, -158), (-128, -132)], hairc, 6, 55 + k))
        if hair == "side":
            o.append(line([(-58, -230), (-44, -176), (-30, -140)], 4, hairl, 56))
    elif hair == "messy":
        o.append(shape([(-164, -40), (-190, -150), (-150, -160), (-150, -226), (-86, -214), (-50, -274), (0, -228), (60, -268), (84, -218),
                        (158, -226), (148, -166), (196, -142), (162, -40), (132, -120), (74, -156), (40, -112), (-6, -160), (-56, -110),
                        (-92, -150), (-134, -100)], hairc, 6, 57 + k, False, 3))
    elif hair in ("long", "bun", "pigtails"):
        half = [(-158, -30), (-164, -146), (-84, -222), (0, -216), (0, -174), (-78, -152), (-128, -86)]
        o.append(shape(half, hairc, 6, 58 + k)), o.append(shape(mirror(half), hairc, 6, 59 + k))
        o.append(line([(0, -214), (0, -174)], 6, G[6], 60))
    elif hair == "curly":
        R = random.Random(12)
        for i in range(34):
            a = math.pi * (0.95 + 1.1 * i / 33)
            o.append(circle(math.cos(a) * (160 + R.uniform(-14, 14)), -40 + math.sin(a) * (182 + R.uniform(-14, 14)), R.uniform(34, 46), hairc, 5))
        o.append(shape([(-140, -110), (-60, -200), (60, -200), (140, -110), (60, -150), (-60, -150)], hairc, 0, 61 + k))
    if hair not in ("bald", "curly"):
        o.append(line([(-110, -190), (-30, -222), (70, -208)], 9, hairl, 62 + k, .8))
    # headwear
    if hw == "scarf":
        o.append(line([(-168, -60), (-146, -170), (-64, -226), (0, -232), (64, -226), (146, -170), (168, -60)], 26, G[2], 63 + k))
        o.append(line([(-158, -60), (-136, -160), (-60, -212), (0, -218), (60, -212), (136, -160), (158, -60)], 4, G[5], 64 + k))
    elif hw == "cap":
        o.append(shape([(-168, -118), (-130, -234), (0, -274), (130, -234), (168, -118), (0, -148)], G[3], 7, 65 + k))
        o.append(shape([(-60, -150), (90, -164), (230, -108), (150, -94), (20, -126)], G[2], 7, 66 + k))
    elif hw in ("hardhat", "helmet"):
        o.append(shape([(-188, -112), (-146, -244), (0, -296), (146, -244), (188, -112), (0, -142)], G[8] if hw == "hardhat" else G[3], 7, 67 + k))
        o.append(shape([(-206, -106), (0, -148), (206, -106), (198, -86), (0, -122), (-198, -86)], G[7] if hw == "hardhat" else G[2], 6, 68 + k))
        o.append(line([(0, -290), (0, -148)], 8, G[5], 69))
    elif hw == "nurse":
        o.append(shape([(-108, -190), (-130, -272), (0, -296), (130, -272), (108, -190), (0, -216)], G[9], 6, 70 + k))
        o.append(box(-10, -266, 20, 56, G[3], 0)), o.append(box(-28, -248, 56, 20, G[3], 0))
    if glasses:
        for s in (-1, 1):
            o.append(f'<circle cx="{s * 72}" cy="-14" r="66" fill="{G[9]}" fill-opacity=".08" stroke="{INK}" stroke-width="9"/>')
            o.append(line([(s * 40, -56), (s * 64, -66)], 6, G[9], 71))
        o.append(line([(-10, -30), (0, -40), (10, -30)], 9))
    if mask in ("cloth", "gas"):
        o.append(shape([(-130, 56), (-50, 40), (0, 30), (50, 40), (130, 56), (104, 168), (0, 226), (-104, 168)], G[8] if mask == "cloth" else G[2], 7, 72 + k))
        if mask == "cloth":
            for y in (100, 136):
                o.append(line([(-110, y), (0, y + 12), (110, y)], 3, G[5], y))
        else:
            o.append(circle(0, 140, 50, G[4], 8)), o.append(circle(0, 140, 24, G[1], 4))
    return "".join(o)


def pupil_positions(expr):
    if expr == "closed":
        return []
    return [(-68, -10), (68, -10)]


@small_cache
def head_sprite(sp, expr, mouth, blink, boil, res=1.0):
    return raster(head_svg(sp, expr, mouth, blink, boil), -320, -320, 640, 760, (0, 0), Ctx.scale * res)


@small_cache
def pupil_sprite(expr, res=1.0):
    r = {"wide": 13, "terror": 9, "irritated": 14, "empty": 11}.get(expr, 18)
    body = circle(0, 0, r, G[3], 4) + circle(0, 0, r * .52, INK) + circle(r * .32, -r * .34, r * .24, "#ffffff")
    return raster(body, -26, -26, 52, 52, (0, 0), Ctx.scale * res)


# ------------------------------------------------------------------ torso, arms, hands
def outfit_details(outfit, c, k, top, bottom, half):
    """Details painted inside a torso clip: `top` shoulder y, `bottom` hem y, `half` half width."""
    o, h = [], bottom - top
    if outfit == "striped":
        y = top + h * .16
        while y < bottom:
            o.append(box(-half * 1.3, y, half * 2.6, h * .065, G[3], 0))
            y += h * .15
    elif outfit in ("dress", "sari"):
        R = random.Random(4)
        for _ in range(26):
            x, y, r = R.uniform(-half, half), R.uniform(top + h * .15, bottom), half * .022
            for a in range(5):
                o.append(circle(x + r * 1.5 * math.cos(a * 1.26), y + r * 1.5 * math.sin(a * 1.26), r, G[8] if outfit == "sari" else G[5]))
        if outfit == "sari":
            o.append(shape([(-half * .9, top), (-half * .4, top), (half * .5, bottom), (-half * .1, bottom)], G[2], 5, 1 + k))
            o.append(line([(-half * .4, top), (half * .5, bottom)], 9, G[7], 2))
    elif outfit in ("shirt", "uniform", "coverall"):
        o.append(line([(0, top + h * .08), (0, bottom)], 5, INK, 3))
        for i in range(1, 5):
            o.append(circle(half * .06, top + h * i * .18, half * .035, G[8] if outfit == "uniform" else INK))
        for s in (-1, 1):
            o.append(box(s * half * .52 - half * .2, top + h * .2, half * .4, h * .15, "none", 4))
        if outfit == "uniform":
            o.append(circle(-half * .5, top + h * .17, half * .07, G[8], 3))
    elif outfit in ("suit", "labcoat"):
        inner = G[8] if outfit == "suit" else G[4]
        o.append(shape([(-half * .32, top - 20), (half * .32, top - 20), (0, top + h * .5)], inner, 5, 4 + k, False))
        if outfit == "suit":
            o.append(shape([(-half * .08, top), (half * .08, top), (half * .12, top + h * .34), (0, top + h * .45), (-half * .12, top + h * .34)], G[1], 4, 5 + k, False))
        for s in (-1, 1):
            o.append(shape([(s * half * .32, top - 20), (s * half * .55, top + h * .1), (s * half * .34, top + h * .24), (0, top + h * .5)], c, 5, 6 + k, False))
        o.append(line([(0, top + h * .5), (0, bottom)], 5, INK, 7))
    elif outfit == "vest":
        for s in (-1, 1):
            o.append(shape([(s * half * .2, top - 10), (s * half * .5, top), (s * half * .44, bottom), (s * half * .2, bottom)], G[9], 5, 8 + k, False))
    elif outfit == "hoodie":
        o.append(line([(-half * .4, top), (0, top + h * .22), (half * .4, top)], 14, G[2], 9))
        for s in (-1, 1):
            o.append(line([(s * half * .1, top + h * .2), (s * half * .13, top + h * .42)], 6, G[8], 10))
        o.append(shape([(-half * .5, top + h * .62), (half * .5, top + h * .62), (half * .6, top + h * .82), (-half * .6, top + h * .82)], G[2], 4, 11 + k, False))
    elif outfit == "kurta":
        o.append(line([(0, top + h * .06), (0, top + h * .4)], 6, INK, 12))
        for i in range(1, 4):
            o.append(circle(0, top + h * .1 * i, half * .03, INK))
    return "".join(o)


@small_cache
def torso_sprite(sp, boil, res=1.0):
    t, hair, hw, facial, outfit, skin_n, *_ = sp
    k = boil * 131
    base = SKIN.get(skin_n, 5)
    skin, dark = G[base], mix(G[base], G[0], .32)
    c = G[CLOTH[outfit]]
    half = 270 if is_child(t) else 345
    b = [(-100, 262), (-half + 70, 308), (-half, 430), (-half - 40, 760), (-half - 30, 1300), (half + 30, 1300), (half + 40, 760),
         (half, 430), (half - 70, 308), (100, 262), (0, 300)]
    o = [shape([(-74, 110), (-80, 285), (0, 330), (80, 285), (74, 110)], skin, 6, 1 + k),
         shape([(-74, 150), (0, 224), (74, 150), (74, 206), (0, 268), (-74, 206)], dark, 0, 2 + k)]
    from .core import rough
    o.append(f'<clipPath id="torso"><path d="{rough(b, True, True, 0, 3)}"/></clipPath>')
    o.append(shape(b, c, 0, 3 + k))
    o.append('<g clip-path="url(#torso)">')
    o.append(outfit_details(outfit, c, k, 290, 1150, half))
    o.append(shape([(half * .5, 250), (half + 80, 250), (half + 80, 1320), (half * .4, 1320), (half * .66, 620)], "#000", 0, 4 + k, op=.24))
    o.append(shape([(-half + 20, 420), (-half + 70, 330), (-half * .5, 300), (-half + 90, 420), (-half + 40, 700)], "#fff", 0, 5 + k, op=.16))
    o.append('</g>')
    o.append(shape(b, "none", 7, 3 + k))
    for s in (-1, 1):
        o.append(line([(s * (half - 62), 560), (s * (half - 34), 800), (s * (half - 48), 1280)], 6, seed=6 + k + s))
    return raster("".join(o), -460, 80, 920, 1240, (0, 0), Ctx.scale * res)


def hand_svg(x, y, ang, r, fill, k=0, spread=True):
    """Mitten hand with fingers; `ang` 0 = fingers point down, 180 = up."""
    o = []
    fingers = ((-.66, 1.25, -12), (-.22, 1.55, -4), (.22, 1.52, 4), (.66, 1.18, 12)) if spread else ((-.5, .9, 0), (-.17, 1, 0), (.17, 1, 0), (.5, .9, 0))
    for i, (dx, ln_, a) in enumerate(fingers):
        o.append(f'<g transform="rotate({a if spread else 0},{dx * r},0)">' +
                 shape([(dx * r - .22 * r, .2 * r), (dx * r - .2 * r, ln_ * r), (dx * r, (ln_ + .22) * r), (dx * r + .2 * r, ln_ * r),
                        (dx * r + .22 * r, .2 * r)], fill, max(3, r * .09), 80 + i + k) + "</g>")
    o.append(shape([(-r * .8, -r * .1), (-r * 1.35, r * .35), (-r * 1.3, r * .75), (-r * 1.0, r * .72), (-r * .55, r * .55)], fill, max(3, r * .09), 85 + k))
    o.append(shape([(-r * .88, -r * .55), (r * .88, -r * .55), (r * .92, r * .45), (r * .45, r * .72), (-r * .45, r * .72), (-r * .92, r * .3)], fill, 0, 86 + k))
    o.append(line([(-r * .9, -r * .5), (-r * .94, r * .2)], max(3, r * .09))), o.append(line([(r * .9, -r * .5), (r * .94, r * .5)], max(3, r * .09)))
    o.append(line([(-r * .45, r * .05), (-r * .15, r * .45), (-r * .12, r * .7)], max(2, r * .06)))
    return f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f})">' + "".join(o) + "</g>"


def limb(pts, widths, cols):
    """Rubber-hose limb: outline pass for every segment, then fill pass."""
    o = []
    for (a, b), w in zip(zip(pts, pts[1:]), widths):
        o.append(f'<path d="M{a[0]:.1f} {a[1]:.1f} L{b[0]:.1f} {b[1]:.1f}" stroke="{INK}" stroke-width="{w + 12}" stroke-linecap="round" fill="none"/>')
    for (a, b), w, c in zip(zip(pts, pts[1:]), widths, cols):
        o.append(f'<path d="M{a[0]:.1f} {a[1]:.1f} L{b[0]:.1f} {b[1]:.1f}" stroke="{c}" stroke-width="{w}" stroke-linecap="round" fill="none"/>')
    return "".join(o)


@small_cache
def bust_hands_sprite(sp, kind, boil, res=1.0):
    t, hair, hw, facial, outfit, skin_n, *_ = sp
    k = boil * 131
    skin = G[SKIN.get(skin_n, 5)]
    c = G[CLOTH[outfit]]
    r = 66 if is_child(t) else 78
    o = []
    targets = {"face": ((-215, 120), 162), "mouth": ((-62, 225), 150), "eyes": ((-96, 40), 172), "up": ((-330, 40), 185), "hold": ((-160, 640), 110)}
    if kind in targets:
        (tx, ty), ang = targets[kind]
        for s in (1, -1):
            wrist = (tx, ty + r * .9) if kind != "hold" else (tx - 20, ty)
            g = limb([(-430, 1300), (-330, 720 if kind != "hold" else 800), wrist], [130, 92], [c, skin]) + hand_svg(wrist[0], wrist[1], ang if kind != "hold" else -110, r, skin, k)
            o.append(g if s == 1 else f'<g transform="scale(-1,1)">{g}</g>')
    return raster("".join(o), -620, -200, 1240, 1520, (0, 0), Ctx.scale * res)


# ------------------------------------------------------------------ full figure
def dims(t):
    if is_child(t):
        return dict(head=-590, sh=-455, hip=-255, hw=74, hs=.46, aw=38, lw=44, a1=105, a2=100, l1=125, l2=120)
    if t.startswith("teen"):
        return dict(head=-790, sh=-650, hip=-380, hw=84, hs=.44, aw=42, lw=50, a1=140, a2=135, l1=185, l2=180)
    return dict(head=-850, sh=-708, hip=-420, hw=100, hs=.45, aw=48, lw=56, a1=152, a2=145, l1=205, l2=200)


def pose_angles(pose, phase):
    """Per side (-1 left, +1 right): upper arm, forearm, thigh, shin angles from vertical, outward positive."""
    s, c = math.sin(phase * 2 * math.pi), math.cos(phase * 2 * math.pi)
    A = {-1: [10, 5], 1: [10, 5]}
    L = {-1: [3, 1], 1: [3, 1]}
    bob, lean = 0, 0
    if pose == "walk":
        A = {-1: [12 + 14 * s, 8 + 18 * s], 1: [12 - 14 * s, 8 - 18 * s]}
        L = {-1: [4 + 13 * s, 4 + 13 * s - max(0, c) * 22], 1: [4 - 13 * s, 4 - 13 * s - max(0, -c) * 22]}
        bob = -abs(c) * 14
    elif pose == "run":
        A = {-1: [38 + 34 * s, 70 + 62 * s], 1: [38 - 34 * s, 70 - 62 * s]}
        L = {-1: [8 + 30 * s, -6 + 14 * s - max(0, c) * 50], 1: [8 - 30 * s, -6 - 14 * s - max(0, -c) * 50]}
        bob, lean = -abs(c) * 34, 7
    elif pose == "reach":
        A = {-1: [10, 5], 1: [88, 98]}
    elif pose == "hands_up":
        A = {-1: [128, 172], 1: [128, 172]}
    elif pose == "cover_face":
        A = {-1: [38, 196], 1: [38, 196]}
    elif pose == "point":
        A = {-1: [10, 5], 1: [96, 92]}
    elif pose == "hold":
        A = {-1: [22, -74], 1: [22, -74]}
    elif pose == "carry":
        A = {-1: [46, -38], 1: [46, -38]}
    elif pose == "wave":
        A = {-1: [10, 5], 1: [120, 165 + 22 * s]}
    elif pose == "cough":
        A = {-1: [30, -96], 1: [34, 194]}
        lean = 9 + 4 * s
    elif pose == "kneel":
        L = {-1: [48, -92], 1: [48, -92]}
    return A, L, bob, lean


@small_cache
def figure_sprite(sp, pose, frame, expr, blink, boil, res=1.0):
    """Full body, anchor at the feet. `frame` 0..7 is the cycle position."""
    t, hair, hw, facial, outfit, skin_n, *_ = sp
    d = dims(t)
    k = boil * 131
    skin = G[SKIN.get(skin_n, 5)]
    c = G[CLOTH[outfit]]
    A, L, bob, lean = pose_angles(pose, frame / 8)
    rad = math.radians
    drop = 0
    if pose == "kneel":
        drop = d["l2"] * .8
    hip, sh_y, hw_, w = d["hip"] + bob + drop, d["sh"] + bob + drop, d["hw"], d["aw"]
    pants = G[2] if outfit not in ("kurta", "vest") else G[7]
    skirt = outfit in ("dress", "sari")
    o = []
    for s in (-1, 1):  # legs
        hx = s * hw_ * .45
        a, b = L[s]
        knee = (hx + s * math.sin(rad(a)) * d["l1"], hip + math.cos(rad(a)) * d["l1"])
        foot = (knee[0] + s * math.sin(rad(b)) * d["l2"], knee[1] + math.cos(rad(b)) * d["l2"])
        leg = skin if skirt or (is_child(t) and s) else pants
        o.append(limb([(hx, hip), knee, foot], [d["lw"], d["lw"] * .82], [pants if not skirt else skin, leg]))
        o.append(shape([(foot[0] - 26, foot[1] - 14), (foot[0] + 20, foot[1] - 18), (foot[0] + s * 44, foot[1] + 6), (foot[0] - 28, foot[1] + 12)], G[0], 5, 72 + k))
    torso = []
    if skirt:
        torso.append(shape([(-hw_ * .8, sh_y + 60), (hw_ * .8, sh_y + 60), (hw_ * 1.55, hip + d["l1"] * 1.25), (0, hip + d["l1"] * 1.36),
                            (-hw_ * 1.55, hip + d["l1"] * 1.25)], c, 7, 70 + k))
    body = [(-hw_ * .92, sh_y - 8), (0, sh_y - 20), (hw_ * .92, sh_y - 8), (hw_ * .86, (sh_y + hip) / 2), (hw_ * .9, hip + 16),
            (0, hip + 26), (-hw_ * .9, hip + 16), (-hw_ * .86, (sh_y + hip) / 2)]
    from .core import rough
    torso.append(f'<clipPath id="body"><path d="{rough(body, True, True, 0, 74)}"/></clipPath>')
    torso.append(shape(body, c, 0, 74 + k))
    torso.append('<g clip-path="url(#body)">' + outfit_details(outfit, c, k, sh_y - 14, hip + 30, hw_) +
                 shape([(hw_ * .35, sh_y - 40), (hw_ * 1.3, sh_y - 40), (hw_ * 1.3, hip + 60), (hw_ * .3, hip + 60)], "#000", 0, 75 + k, op=.22) + "</g>")
    torso.append(shape(body, "none", 7, 74 + k))
    if outfit in ("labcoat", "suit"):
        torso.append(shape([(-hw_ * .9, hip - 10), (-6, hip + 10), (-10, hip + (110 if outfit == "labcoat" else 40)), (-hw_ * 1.02, hip + (100 if outfit == "labcoat" else 30))], c, 6, 76 + k, False))
        torso.append(shape([(hw_ * .9, hip - 10), (6, hip + 10), (10, hip + (110 if outfit == "labcoat" else 40)), (hw_ * 1.02, hip + (100 if outfit == "labcoat" else 30))], c, 6, 77 + k, False))
    neck = box(-24 * d["hs"] * 2, sh_y - 62, 48 * d["hs"] * 2, 58, skin, 6, 78 + k)
    front = pose in ("cover_face", "cough", "hold", "carry")
    arms = []
    for s in (-1, 1):
        sx = s * hw_ * .86
        a, b = A[s]
        el = (sx + s * math.sin(rad(a)) * d["a1"], sh_y + 16 + math.cos(rad(a)) * d["a1"])
        wr = (el[0] + s * math.sin(rad(b)) * d["a2"], el[1] + math.cos(rad(b)) * d["a2"])
        long = outfit in ("suit", "labcoat", "hoodie", "coverall", "uniform", "kurta")
        arms.append(limb([(sx, sh_y + 16), el, wr], [w, w * .8], [c, c if long else skin]))
        arms.append(hand_svg(wr[0], wr[1], -s * b, w * .56, skin, k + s, pose in ("hands_up", "reach", "wave")))
    head = f'<g transform="translate(0,{d["head"] + bob + drop}) scale({d["hs"]})">{head_svg(sp, expr, None, blink, boil)}'
    for px, py in pupil_positions(expr if not blink else "closed"):
        r = {"wide": 13, "terror": 9}.get(expr, 17)
        head += circle(px, py, r, G[3], 4) + circle(px, py, r * .5, INK) + circle(px + r * .3, py - r * .3, r * .22, "#fff")
    head += "</g>"
    parts = [neck] + torso
    content = "".join(o) + f'<g transform="rotate({lean},0,{hip})">' + "".join(parts if front else arms + parts) + head + ("".join(arms) if front else "") + "</g>"
    return raster(content, -430, -1150, 860, 1200, (0, 0), Ctx.scale * res)


@small_cache
def silhouette(sp, pose, frame, res=1.0):
    f = figure_sprite(sp, pose, frame, "neutral", False, 0, res)
    a = f.a.copy()
    a[..., :3] = (a[..., 3:4].astype("uint16") * 12 // 255).astype("uint8")
    return Sprite(a, f.ax, f.ay)
