"""Timeline, per-frame compositing and resumable segment rendering."""
import hashlib, json, math, os, random, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw
from . import characters as C, sets, props, fx, audio, story as S_
from .core import (W, H, FPS, Ctx, P, INK, cached, draw, from_pil, Camera, ease, rgb, raster, Sprite)

VIEW = {"full": (1.0, 1660), "mid": (.76, 1560), "far": (.46, 1420), "medium": (.9, 740), "bust": (1.2, 780), "closeup": (1.75, 850), "eyes": (3.0, 900)}
CLOSE = ("medium", "bust", "closeup", "eyes")
AUTO_CAMERA = ["push_in", "pull_out", "drift_right", "push_in", "drift_left", "tilt_up"]
TDUR = {"cut": 0, "fade": .4, "black": .6, "whip": .3, "zoom": .4, "flash_cut": .35, "iris": .55, "glitch": .28}
TSOUND = {"whip": "whoosh", "zoom": "whoosh", "flash_cut": "impact", "glitch": "static", "black": "whoosh", "iris": "whoosh"}


def engine_hash():
    h = hashlib.sha1()
    for p in sorted(Path(__file__).parent.glob("*.py")):
        if p.name in ("audio.py", "story.py"):   # these do not change the picture
            continue
        h.update(p.read_bytes())
    return h.hexdigest()[:8]


# ------------------------------------------------------------------ timeline
def build_timeline(st, work, engine, ffmpeg, estimate=False):
    """Narrate every line, then place shots, captions and sounds on one clock."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    voice, speed = st.get("voice", "am_onyx"), st.get("speed", 1.03)
    pl = st["place"]
    hook = st.get("hook") or ["Where will you be born", "this time?"]
    outro = st.get("outro_say") or f"See for yourself. Search, {st['search']}."

    def say(text):
        spoken = S_.plain(text)
        if estimate:
            return np.zeros(int(audio.SR * (.35 + .25 * audio.syllables(spoken) + .06 * len(spoken.split()))), np.float32)
        return audio.speak(spoken, voice, speed, engine, work, ffmpeg)
    vo_parts, words, shots, events, sections = [], [], [], [], []

    def place_vo(a, t):
        vo_parts.append((t, a))
        return t + len(a) / audio.SR
    t = place_vo(say(" ".join(hook)), .3)
    land = t + .1
    t = place_vo(say(f"{pl['country']}. {pl['city']}."), land + .12)
    intro_end = t + 1.0
    shots.append(dict(kind="intro", a=0.0, b=intro_end, land=land, spec={"transition": "cut"}))
    events += [(.05, "globe_spin", 1.0, 0, round(land, 1)), (land - .12, "pin_drop", 1.1, 0, None), (land + .06, "sub_drop", .7, 0, None),
               (land + .1, "ding", .35, 0, None), (land + .6, "swish", .5, .3, None), (intro_end - 1.1, "reverse", .7, 0, None),
               (intro_end - .65, "whoosh", 1.0, 0, None)]
    sections.append((0, intro_end, "mystery"))

    t, last_set, last_time, n_shot, ambience = intro_end, None, "night", 0, []
    beats = st["beats"]
    for bi, b in enumerate(beats):
        a = say(b["say"])
        start = t + .12
        end_vo = place_vo(a, start)
        end = end_vo + b.get("pause", .22)
        toks = b["say"].split()
        flags, on = [], False
        for w in toks:
            if w.startswith("*"):
                on = True
            flags.append(on)
            if w.rstrip(".,;:?!").endswith("*"):
                on = False
        clean = [S_.plain(w) for w in toks]
        times = audio.align(clean, a) if not estimate else [(i * len(a) / audio.SR / len(clean), (i + 1) * len(a) / audio.SR / len(clean)) for i in range(len(clean))]
        for w, f, (wa, wb) in zip(clean, flags, times):
            words.append(dict(w=w, a=start + wa, b=start + wb, emph=f, beat=bi))
        specs = b["shots"]
        starts = []
        for si, s in enumerate(specs):
            at = s.get("at")
            if si == 0:
                starts.append(t)
            elif isinstance(at, str):
                key = at.lower().strip(".,?!*")
                idx = next(i for i, w in enumerate(clean) if w.lower().strip(".,?!") == key)
                starts.append(start + times[idx][0] - .06)
            elif at is not None:
                starts.append(t + (end - t) * at)
            else:
                want = t + (end - t) * si / len(specs)
                starts.append(min((start + wa - .05 for wa, _ in times), key=lambda v: abs(v - want)))
        for si, s in enumerate(specs):
            sa = starts[si]
            sb = starts[si + 1] if si + 1 < len(specs) else end
            sb = max(sb, sa + .3)
            s = dict(s)
            s["set"] = s.get("set") or last_set
            s["time"] = s.get("time") or last_time
            last_set, last_time = s["set"], s["time"]
            s.setdefault("camera", AUTO_CAMERA[n_shot % len(AUTO_CAMERA)])
            s.setdefault("transition", "zoom" if n_shot == 0 else ("cut" if n_shot % 5 else "whip"))
            n_shot += 1
            shots.append(dict(kind="scene", a=sa, b=sb, spec=s, beat=bi))
            dur = sb - sa
            if s["transition"] in TSOUND:
                tsnd = TSOUND[s["transition"]]
                if tsnd == "whoosh" and n_shot % 2:
                    tsnd = "swish"
                events.append((sa - .12, tsnd, .6, .45 if n_shot % 2 else -.45, None))
            manual = []
            for e in s.get("sfx", []):
                e = {"name": e} if isinstance(e, str) else e
                manual.append(e["name"])
                events.append((sa + dur * e.get("at", 0), e["name"], e.get("gain", 1.0), e.get("pan", 0), e.get("dur")))
            for f in s.get("fx", []):
                snd = audio.FX_SOUND.get(f["type"])
                if snd and snd not in manual:
                    long = snd in ("fire", "rain", "water", "shimmer", "siren", "wind", "hiss", "rumble")
                    events.append((sa + dur * float(f.get("at", 0) if f["type"] in ("flash", "explosion") else 0), snd, .6, 0, round(dur + .3, 1) if long else None))
            for o in s.get("overlays", []):
                oa = sa + dur * o.get("at", .25 if o["type"] == "stamp" else .2)
                events.append((oa, {"stamp": "impact", "x_mark": "whoosh", "circle_mark": "whoosh", "counter": "typing"}.get(o["type"], "ding"), .45, 0,
                               1.0 if o["type"] == "counter" else None))
            for a_ in s.get("actors", []):
                if a_.get("move", "").startswith(("enter", "exit")):
                    events.append((sa + .05, "running" if a_.get("pose") == "run" else "footsteps", .6, 0, round(min(dur, 2.4), 1)))
                if a_.get("move") == "collapse":
                    events.append((sa + dur * .45, "impact", .6, 0, None))
                if a_.get("expr_to") in ("terror", "wide"):
                    events.append((sa + dur * a_.get("expr_at", .5), "impact", .45, 0, None))
                if a_.get("view") in ("closeup", "eyes") and a_.get("expr") in ("terror", "irritated", "pain"):
                    events.append((sa, "heartbeat", .9, 0, round(dur, 1)))
            for p in s.get("props", []):
                if p.get("anim") == "pop":
                    events.append((sa + p.get("delay", 0), "pop", .6, 0, None))
                if p.get("anim", "").startswith("slide"):
                    events.append((sa + p.get("delay", 0), "swish", .5, -.5 if p["anim"] == "slide_right" else .5, None))
                if p.get("anim") in ("drop", "fall_over"):
                    events.append((sa + p.get("delay", 0) + .3, "impact", .4, 0, None))
                if str(p.get("anim", "")).startswith("drive"):
                    events.append((sa, "engine", .5, 0, round(dur, 1)))
            amb = "rain" if any(f["type"] == "rain" for f in s.get("fx", [])) else audio.SET_AMBIENCE.get(s["set"])
            if amb == "crickets" and s["time"] == "day":
                amb = "birds"
            if amb:
                if ambience and ambience[-1][2] == amb and abs(ambience[-1][1] - sa) < .05:
                    ambience[-1] = (ambience[-1][0], sb, amb)
                else:
                    ambience.append((sa, sb, amb))
        frac = bi / max(1, len(beats) - 1)
        mood = b.get("mood") or ("calm" if frac < .2 else "tension" if frac < .5 else "dread" if frac < .65 else "somber")
        if mood == "dread" and (not sections or sections[-1][2] != "dread"):
            events += [(t - 1.0, "reverse", .8, 0, None), (t, "sub_drop", .9, 0, None)]
        sections.append((t, end, mood))
        t = end
    ow = S_.plain(outro).split()
    a = say(outro)
    start = t + .2
    end_vo = place_vo(a, start)
    total = end_vo + 1.9
    times = audio.align(ow, a) if not estimate else [(0, 0)] * len(ow)
    cut_at = next((i for i, w in enumerate(ow) if w.lower().startswith("search")), 0)
    ph = start + times[cut_at][0] - .1 if cut_at else start
    for w, (wa, wb) in list(zip(ow, times))[:cut_at]:
        words.append(dict(w=w, a=start + wa, b=start + wb, emph=False, beat=len(beats)))
    last_scene = shots[-1]
    if cut_at:
        shots.append(dict(kind="scene", a=t, b=ph, spec=dict(last_scene["spec"], transition="fade", camera="push_in", overlays=[], sfx=[]), beat=len(beats)))
    else:
        ph = t
    shots.append(dict(kind="phone", a=ph, b=total, spec={"transition": "zoom"}, preview=shots.index(last_scene)))
    events.append((ph - .1, "whoosh", .8, 0, None))
    for kt in fx.key_times(st["search"], total - ph):
        events.append((ph + kt, "tick", .9, 0, None))
    events.append((ph + fx.key_times(st["search"], total - ph)[-1] + .35, "ding", .6, 0, None))
    sections.append((t, total, "somber"))
    vo = np.zeros(int(total * audio.SR) + audio.SR, np.float32)
    for at, a_ in vo_parts:
        i = int(at * audio.SR)
        vo[i:i + len(a_)] += a_[:len(vo) - i]
    for i, s in enumerate(shots):   # make frame ranges contiguous
        if i + 1 < len(shots):
            s["b"] = shots[i + 1]["a"]
        s["i"] = i
    tl = dict(shots=shots, words=words, total=total, place=pl, hook=hook, search=st["search"],
              disclaimer=st.get("disclaimer", "Characters are fictional. The events are real."),
              theme=st.get("theme", "green"), accent=st.get("accent", "#5cf52c"), custom_props=st.get("custom_props", {}),
              cast=st["cast"], captions=st.get("captions", "karaoke"))
    return tl, vo, events, ambience, sections


def caption_chunks(words):
    chunks, cur = [], []
    for w in words:
        if cur and (w["beat"] != cur[-1]["beat"] or len(cur) >= 3 or len(" ".join(x["w"] for x in cur + [w])) > 18):
            chunks.append(cur)
            cur = []
        cur.append(w)
        if w["w"][-1:] in ".,;:?!":
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


# ------------------------------------------------------------------ frame rendering
class Film:
    def __init__(self, tl, scale):
        Ctx.scale, Ctx.theme, Ctx.accent = scale, tl["theme"], tl["accent"]
        self.tl = tl
        self.w, self.h = int(W * scale), int(H * scale)
        for n, c in tl["custom_props"].items():
            props.custom_prop(n, c["w"], c["h"], c["svg"])
        self.chunks = caption_chunks(tl["words"])
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        d = np.sqrt(((xx / self.w - .5) * 1.5) ** 2 + ((yy / self.h - .46) * 1.25) ** 2)
        v = (np.clip(1.08 - np.clip(d - .34, 0, 1) * .85, .42, 1) * 255).astype(np.uint8)
        self.vig = cv2.cvtColor(v, cv2.COLOR_GRAY2RGB)
        rng = np.random.default_rng(1)
        self.grain = []
        for _ in range(5):
            n = rng.normal(0, 2.2, (self.h // 2, self.w // 2)).astype(np.float32)
            n = cv2.resize(n, (self.w, self.h))
            n3 = cv2.cvtColor(n, cv2.COLOR_GRAY2BGR)
            self.grain.append((np.clip(n3, 0, 255).astype(np.uint8), np.clip(-n3, 0, 255).astype(np.uint8)))
        self._shadow = None
        self._preview = {}

    # ---- camera
    def camera(self, s, u, t, a):
        kind = s["spec"].get("camera", "push_in")
        z, dx, dy = 1.04, 0.0, 0.0
        e = ease(u, "inout") * .7 + u * .3
        if kind == "push_in":
            z = 1.0 + .13 * e
        elif kind == "pull_out":
            z = 1.17 - .15 * e
        elif kind in ("drift_left", "drift_right"):
            z, dx = 1.1, (-48 + 96 * e) * (1 if kind == "drift_right" else -1)
        elif kind in ("tilt_up", "tilt_down"):
            z, dy = 1.12, (60 - 120 * e) * (1 if kind == "tilt_up" else -1)
        elif kind == "punch":
            z = 1.04 + .24 * (1 - ease(u * 5))
        elif kind == "crash_zoom":
            z = 1.0 + .34 * ease((u - .3) * 3.2, "inout")
        elif kind == "static":
            z = 1.02 + .02 * u
        elif kind == "handheld":
            z, dx, dy = 1.08, 14 * math.sin(t * 2.1) + 7 * math.sin(t * 5.3), 12 * math.sin(t * 1.7 + 1) + 6 * math.sin(t * 4.1)
        z += .05 * max(0, 1 - (t - a) * 8)
        sh_ = s["spec"].get("shake", 0)
        if sh_:
            z = max(z, 1.05)
            dx += sh_ * math.sin(t * 41) * (.6 + .4 * math.sin(t * 13))
            dy += sh_ * math.cos(t * 33)
        return Camera(z, dx, dy, math.sin(t * 29) * sh_ * .025)

    # ---- actors
    def shadow(self, frame, x, y, width, cam):
        if self._shadow is None:
            im = Image.new("RGBA", (200, 60))
            ImageDraw.Draw(im).ellipse([20, 14, 180, 46], fill=(0, 0, 0, 165))
            arr = cv2.GaussianBlur(np.array(im), (0, 0), 6)
            self._shadow = from_pil(Image.fromarray(arr), 100, 30)
        draw(frame, self._shadow, x, y, width * Ctx.scale / 160, cam=cam)

    def actor(self, frame, a, idx, t, sa, dur, cam):
        sp = C.spec(self.tl["cast"][a["who"]])
        view = a.get("view", "full")
        base, dy = VIEW[view]
        sc = base * a.get("size", 1.0)
        x = a.get("x", "center")
        x = S_.SLOTS.get(x, x) if isinstance(x, str) else x
        y = a.get("y", dy)
        local = t - sa - a.get("delay", 0)
        u = min(1, max(0, local / max(.1, dur - a.get("delay", 0))))
        move = a.get("move", "none")
        if local < 0 and move in ("enter_left", "enter_right", "pop", "drop_in", "rise"):
            return
        seed = idx * 1.37 + sum(map(ord, a["who"])) * .11
        boil = int(t * 7 + idx) % 3
        blink = ((t + seed) % 2.9) < .13
        expr = a.get("expr", "neutral")
        punch = 1.0
        if a.get("expr_to"):
            at = a.get("expr_at", .5)
            if u >= at:
                expr = a["expr_to"]
                punch += .09 * max(0, 1 - (u - at) * dur * 6)
        rot, alpha, pose = a.get("rot", 0), 1.0, a.get("pose", "idle")
        p_in = ease(local / min(1.1, dur * .7), "out")
        if move == "enter_left":
            x = -350 + (x + 350) * p_in
        elif move == "enter_right":
            x = 1430 + (x - 1430) * p_in
        elif move == "exit_left":
            x = x - (x + 350) * ease(u * 1.15, "inout")
        elif move == "exit_right":
            x = x + (1430 - x) * ease(u * 1.15, "inout")
        elif move == "rise":
            y += 700 * (1 - ease(local * 2.2, "back"))
        elif move == "sink":
            y += 520 * ease(u, "inout")
        elif move == "drop_in":
            y -= 1500 * (1 - ease(local * 2.6, "back"))
        elif move == "approach":
            sc *= .8 + .42 * u
        elif move == "recede":
            sc *= 1 - .45 * ease(u)
            y -= 110 * ease(u)
            x += 40 * u
        elif move == "collapse":
            k = ease((u - .3) * 2.6, "inout")
            rot += -86 * k
        elif move == "tremble":
            x += 7 * math.sin(t * 47)
        elif move == "pop":
            punch *= .4 + .6 * ease(local * 5, "back")
        sc *= punch
        flip = a.get("flip", False)
        if view in CLOSE:
            res = min(round(base * a.get("size", 1.0), 2), round(3.6 / Ctx.scale, 2))
            breath = math.sin(t * 2.3 + seed)
            tr = 4 * math.sin(t * 43) if expr == "terror" else 0
            tilt = a.get("rot", 0) + 1.4 * math.sin(t * 1.25 + seed)
            hx, hy = x + tr, y + 5 * breath * sc
            k = sc / res
            draw(frame, C.torso_sprite(sp, boil, res), x, y + 2.5 * breath * sc, k, rot - a.get("rot", 0), alpha, flip, cam=cam)
            mouth = a.get("mouth")
            if not mouth and expr in ("wide", "pain") and int(t * 3 + seed) % 4 == 0:
                mouth = "open"
            draw(frame, C.head_sprite(sp, expr, mouth, blink and expr != "closed", boil, res), hx, hy, k, tilt, alpha, flip, cam=cam)
            if not blink and expr != "closed":
                R = random.Random(int((t + seed) / .62) * 7 + idx)
                ox, oy = R.uniform(-9, 9), R.uniform(-5, 6)
                if expr in ("terror", "wide"):
                    ox, oy = ox * .4 + 2.5 * math.sin(t * 31), oy * .4
                ang = math.radians(-tilt)
                for px, py in C.pupil_positions(expr):
                    qx, qy = (px + ox) * sc, (py + oy) * sc
                    if flip:
                        qx = -qx
                    draw(frame, C.pupil_sprite(expr, res), hx + qx * math.cos(ang) - qy * math.sin(ang), hy + qx * math.sin(ang) + qy * math.cos(ang), k, 0, alpha, cam=cam)
            hands = a.get("hands", "none")
            if hands != "none":
                lift = (1 - ease(local * 3.2, "back")) * 420 * sc
                draw(frame, C.bust_hands_sprite(sp, hands, boil, res), x, y + lift + 3 * breath, k, 0, alpha, flip, cam=cam)
            return
        moving = move in ("enter_left", "enter_right", "exit_left", "exit_right")
        if moving and pose == "idle" and (move.startswith("exit") or p_in < .96):
            pose = "walk"
        rate = {"run": 2.4, "walk": 1.35, "wave": 1.4, "cough": 1.2}.get(pose, 0)
        phase = int((t * rate + seed) * 8) % 8 if rate else 0
        if pose == "lie":
            pose, rot = "idle", rot - 90
            x += 380 * sc
            y -= 90 * sc
        res = min(round(min(1.25, max(.5, sc)), 2), round(3.6 / Ctx.scale, 2))
        if a.get("silhouette"):
            spr = C.silhouette(sp, pose, phase, res)
        else:
            spr = C.figure_sprite(sp, pose, phase, expr, blink and expr != "closed", boil, res)
        if abs(rot) < 5 and move not in ("rise", "sink", "drop_in"):
            self.shadow(frame, x, y + 6, 300 * sc, cam)
        breath = 1 + .008 * math.sin(t * 2.4 + seed)
        if expr == "terror":
            x += 3 * math.sin(t * 43)
        draw(frame, spr, x, y, sc / res, rot, alpha, flip, cam=cam, sy=breath)

    # ---- props
    def prop(self, frame, p, t, sa, dur, cam):
        w, h, _ = props.PROPS[p["name"]]
        local = t - sa - p.get("delay", 0)
        if local < 0:
            return
        x = p.get("x", "center")
        x = S_.SLOTS.get(x, x) if isinstance(x, str) else x
        y, sc, rot = p.get("y", 1500), p.get("size", 1.0), p.get("rot", 0)
        anim = p.get("anim", "none")
        u = min(1, local / max(.1, dur))
        if anim == "drop":
            y -= 1700 * (1 - ease(local * 2.4, "back"))
        elif anim == "rise":
            y += 900 * (1 - ease(local * 2, "back"))
        elif anim == "pop":
            sc *= max(.02, ease(local * 4, "back"))
        elif anim == "slide_left":
            x += 1200 * (1 - ease(local * 1.8))
        elif anim == "slide_right":
            x -= 1200 * (1 - ease(local * 1.8))
        elif anim == "float":
            y += 22 * math.sin(t * 2)
            rot += 4 * math.sin(t * 1.3)
        elif anim == "bob":
            y += 9 * math.sin(t * 5)
        elif anim == "shake":
            x += 9 * math.sin(t * 46)
            rot += 2.5 * math.sin(t * 37)
        elif anim == "spin":
            rot += t * 140
        elif anim == "pulse":
            sc *= 1 + .07 * math.sin(t * 6)
        elif anim == "fall_over":
            rot -= 88 * ease((u - .2) * 2.5, "inout")
        elif anim == "drive_left":
            x += 700 - 1400 * u
        elif anim == "drive_right":
            x += -700 + 1400 * u
        res = round(min(3.0, 3.6 / Ctx.scale, max(.3, sc if anim != "pop" else p.get("size", 1.0))), 2)
        spr = prop_sprite_res(p["name"], int(t * 7) % 2, res)
        n, rows = int(p.get("count", 1)), int(p.get("rows", 1))
        gap = p.get("spacing", w * p.get("size", 1.0) * 1.08)
        for r in range(rows):
            for i in range(n):
                k = 1 - .14 * (rows - 1 - r)
                draw(frame, spr, x + (i - (n - 1) / 2) * gap * k + (r % 2) * gap * .4, y - (rows - 1 - r) * h * sc * .72, sc / res * k, rot, 1, p.get("flip", False), cam=cam)

    # ---- scenes
    def scene(self, s, t):
        spec = s["spec"]
        sa, dur = s["a"], max(.1, s["b"] - s["a"])
        u = min(1.0, max(0.0, (t - sa) / dur))
        cam = self.camera(s, u, t, sa)
        frame = np.zeros((self.h, self.w, 3), np.uint8)
        frame[:] = rgb(P(1))
        for depth, layer in sets.set_layers(spec["set"], spec["time"]):
            draw(frame, layer, 0, 0, cam=cam, depth=depth)
        effects = spec.get("fx", [])
        for f in effects:
            if f.get("layer") == "back":
                fx.FX[f["type"]](frame, t, u, f, cam)
        plist = spec.get("props", [])
        for p in plist:
            if p.get("layer", "mid") == "back":
                self.prop(frame, p, t, sa, dur, cam)
        for i, a in enumerate(spec.get("actors", [])):
            self.actor(frame, a, i, t, sa, dur, cam)
        for layer in ("mid", "front"):
            for p in plist:
                if p.get("layer", "mid") == layer:
                    self.prop(frame, p, t, sa, dur, cam)
        for f in effects:
            if f.get("layer", "mid") == "mid":
                fx.FX[f["type"]](frame, t, u, f, cam)
        frame = cv2.multiply(frame, self.vig, scale=1 / 255)
        for o in spec.get("overlays", []):
            fx.OVERLAYS[o["type"]](frame, t, u, o)
        return frame

    def base(self, i, t):
        s = self.tl["shots"][i]
        if s["kind"] == "intro":
            f = fx.intro_frame(min(t, s["b"] - 1 / FPS), s["b"], s["land"], self.tl["place"], self.tl["hook"])
            return cv2.multiply(f, self.vig, scale=1 / 255)
        if s["kind"] == "phone":
            j = s["preview"]
            if j not in self._preview:
                p = self.tl["shots"][j]
                self._preview[j] = self.scene(p, p["a"] + (p["b"] - p["a"]) * .7)
            return fx.phone_frame(t - s["a"], s["b"] - s["a"], self.tl["search"], self.tl["disclaimer"], self._preview[j])
        return self.scene(s, t)

    # ---- captions
    def captions(self, frame, t, spec):
        cur = None
        for c in self.chunks:
            if c[0]["a"] - .04 <= t < c[-1]["b"] + .12:
                cur = c
        if not cur:
            return
        classic = self.tl["captions"] == "classic"
        active = -1
        for i, w in enumerate(cur):
            if t >= w["a"] - .04:
                active = i
        size = 82
        font = fx.font(fx.F_SERIF, size)
        texts = [w["w"].rstrip(".,;:") for w in cur]
        widths = [font.getlength(x) * (1.16 if w["emph"] else 1.07) for x, w in zip(texts, cur)]
        space = font.getlength(" ") * 1.25
        total = sum(widths) + space * (len(cur) - 1)
        k = min(1, 940 / total)
        pop = 1 + .1 * max(0, 1 - (t - cur[0]["a"]) * 11)
        x = 540 - total * k / 2
        y = spec.get("caption_y", 1330)
        for i, (w, s, wd) in enumerate(zip(cur, texts, widths)):
            col = "#ffffff"
            if not classic and i == active:
                col = "#ffdf5e"
            if w["emph"]:
                col = Ctx.accent
            sc = k * pop * (1.14 if w["emph"] else 1) * (1.07 if i == active and not classic else 1)
            fx.put_text(frame, s, x + wd * k / 2, y, size, col, fx.F_SERIF, sc)
            x += (wd + space) * k

    def frame(self, n):
        t = n / FPS
        shots = self.tl["shots"]
        i = 0
        while i + 1 < len(shots) and t >= shots[i + 1]["a"] - 1e-6:
            i += 1
        s = shots[i]
        out = self.base(i, t)
        kind = s["spec"].get("transition", "cut")
        d = TDUR.get(kind, 0)
        if i and d and t - s["a"] < d:
            prev = self.base(i - 1, s["a"] - 1 / FPS)
            out = fx.TRANSITIONS[kind](prev, out, ease((t - s["a"]) / d, "inout"))
        out = np.ascontiguousarray(out)
        self.captions(out, t, s["spec"])
        add, sub = self.grain[(n // 3) % len(self.grain)]
        out = cv2.subtract(cv2.add(out, add), sub)
        if t > self.tl["total"] - .5:
            out = cv2.convertScaleAbs(out, alpha=max(0, (self.tl["total"] - t) / .5))
        return out


@cached
def prop_sprite_res(name, boil, res):
    w, h, fn = props.PROPS[name]
    m = 24
    return raster(fn(), -m, -m, w + 2 * m, h + 2 * m, (w / 2, h), Ctx.scale * res)


# ------------------------------------------------------------------ segments
def frame_range(tl, i):
    s = tl["shots"]
    a = int(round(s[i]["a"] * FPS))
    b = int(round(s[i + 1]["a"] * FPS)) if i + 1 < len(s) else int(tl["total"] * FPS)
    return a, b


def segment_path(tl, i, scale, work):
    s = tl["shots"]
    j = s[i].get("preview", i)
    blob = json.dumps([s[i], s[i - 1] if i else None, s[j], tl["words"], tl["cast"], tl["place"], tl["hook"], tl["search"], tl["disclaimer"],
                       tl["theme"], tl["accent"], tl["custom_props"], tl["captions"], scale, frame_range(tl, i), engine_hash()], sort_keys=True)
    return Path(work) / f"seg_{i:03d}_{hashlib.sha1(blob.encode()).hexdigest()[:10]}.mp4"


_films = {}


def render_segment(job):
    tl, i, scale, work, ffmpeg = job
    if "f" not in _films:
        _films["f"] = Film(tl, scale)
    film = _films["f"]
    out = segment_path(tl, i, scale, work)
    tmp = out.with_suffix(".part.mp4")
    a, b = frame_range(tl, i)
    p = subprocess.Popen([ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{film.w}x{film.h}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-tune", "animation", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "1", str(tmp)],
                         stdin=subprocess.PIPE)
    for n in range(a, b):
        p.stdin.write(film.frame(n).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"ffmpeg failed on shot {i}")
    os.replace(tmp, out)
    return i


def render_all(tl, scale, work, ffmpeg, jobs, max_seconds=0):
    """Render missing shots. Returns (segment_paths, finished?)."""
    import multiprocessing as mp
    n = len(tl["shots"])
    paths = [segment_path(tl, i, scale, work) for i in range(n)]
    todo = [i for i in range(n) if not paths[i].exists() and frame_range(tl, i)[1] > frame_range(tl, i)[0]]
    print(f"{n} shots, {n - len(todo)} already rendered, {len(todo)} to go, {jobs} worker(s)", flush=True)
    start, done, frames_done = time.time(), 0, 0
    size = {i: frame_range(tl, i)[1] - frame_range(tl, i)[0] for i in todo}

    def over(i):
        """Would starting shot i overrun the time budget? Judged per frame, with a safety margin."""
        if not max_seconds or not done:
            return False
        per_frame = (time.time() - start) / max(1, frames_done)
        return time.time() - start + per_frame * size[i] * 1.5 + 8 > max_seconds
    if jobs <= 1:
        for i in todo:
            if over(i):
                return paths, False
            render_segment((tl, i, scale, work, ffmpeg))
            done += 1
            frames_done += size[i]
            print(f"  shot {i + 1}/{n} done ({time.time() - start:.0f}s)", flush=True)
    else:
        with mp.get_context("spawn").Pool(jobs) as pool:
            queue, running = list(todo), []
            while queue or running:
                while queue and len(running) < jobs and not over(queue[0]):
                    i = queue.pop(0)
                    running.append((i, pool.apply_async(render_segment, ((tl, i, scale, work, ffmpeg),))))
                if not running:
                    return paths, False
                for item in list(running):
                    if item[1].ready():
                        item[1].get()
                        running.remove(item)
                        done += 1
                        frames_done += size[item[0]]
                        print(f"  shot {item[0] + 1}/{n} done ({time.time() - start:.0f}s)", flush=True)
                time.sleep(.1)
    return paths, True
