"""story.json loading, validation (all problems at once, with suggestions) and catalog."""
import difflib, json, re
from pathlib import Path
from . import characters as C, sets, props, fx, audio, places

CAMERAS = ["push_in", "pull_out", "drift_left", "drift_right", "tilt_up", "tilt_down", "punch", "crash_zoom", "static", "handheld"]
VIEWS = ["full", "mid", "far", "medium", "bust", "closeup", "eyes"]
MOVES = ["none", "enter_left", "enter_right", "exit_left", "exit_right", "rise", "sink", "drop_in", "approach", "recede", "collapse", "tremble", "pop"]
ANIMS = ["none", "drop", "rise", "pop", "slide_left", "slide_right", "float", "shake", "spin", "pulse", "fall_over", "drive_left", "drive_right", "bob"]
SLOTS = {"farleft": 150, "left": 290, "center": 540, "right": 790, "farright": 930}
TIMES = ["night", "day", "dawn", "dusk"]
MOODS = ["calm", "mystery", "tension", "dread", "somber", "hope"]
LAYERS = ["back", "mid", "front"]

KEYS = {
    "story": ["title", "theme", "accent", "voice", "speed", "place", "hook", "cast", "custom_props", "beats", "search", "outro_say",
              "disclaimer", "sources", "captions"],
    "place": ["country", "city", "lat", "lon", "exact"],
    "cast": ["type", "hair", "headwear", "facial", "outfit", "skin", "glasses", "mask", "age_grey"],
    "beat": ["say", "mood", "pause", "shots"],
    "shot": ["at", "set", "time", "camera", "shake", "transition", "actors", "props", "fx", "overlays", "sfx", "caption_y"],
    "actor": ["who", "view", "x", "y", "size", "expr", "expr_to", "expr_at", "mouth", "hands", "pose", "move", "silhouette", "flip", "delay", "rot"],
    "prop": ["name", "x", "y", "size", "anim", "layer", "rot", "delay", "count", "spacing", "rows", "flip"],
    "fx": ["type", "layer", "x", "y", "x0", "x1", "size", "alpha", "density", "speed", "color", "height", "radius", "strength", "pulse",
           "spread", "count", "from", "to", "at", "amount", "seed", "rise", "grow", "gap", "fade"],
    "overlay": ["type", "text", "sub", "at", "x", "y", "tx", "ty", "r", "size", "color", "prefix", "suffix", "to"],
}


def hint(name, options):
    m = difflib.get_close_matches(str(name), [str(o) for o in options], 1, .5)
    return f' Did you mean "{m[0]}"?' if m else f" Valid: {', '.join(map(str, options))}."


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{path}: invalid JSON at line {e.lineno}, column {e.colno}: {e.msg}")


def plain(say):
    return say.replace("*", "")


def validate(st):
    err, warn = [], []

    def keys(obj, kind, where):
        if not isinstance(obj, dict):
            err.append(f"{where}: must be an object")
            return False
        for k in obj:
            if k not in KEYS[kind] and not k.startswith("_"):
                err.append(f'{where}: unknown key "{k}".{hint(k, KEYS[kind])}')
        return True

    def one(val, options, where, what):
        if val is not None and val not in options:
            err.append(f'{where}: unknown {what} "{val}".{hint(val, options)}')

    def num(val, where, lo=-5000, hi=10 ** 13):
        if val is not None and (not isinstance(val, (int, float)) or isinstance(val, bool) or not lo <= val <= hi):
            err.append(f"{where}: must be a number between {lo} and {hi}, got {val!r}")

    if not keys(st, "story", "story"):
        return err, warn
    if "TODO" in json.dumps(st):
        err.append("story still contains TODO placeholders; replace every one")
    for k in ("title", "place", "cast", "beats", "search", "sources"):
        if not st.get(k):
            err.append(f'story: "{k}" is required')
    one(st.get("theme"), list(__import__("engine.core", fromlist=["THEMES"]).THEMES), "story", "theme")
    if st.get("accent") and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(st["accent"])):
        err.append('story.accent: use a hex colour such as "#38e1ff"')
    num(st.get("speed"), "story.speed", .7, 1.4)
    pl = st.get("place") or {}
    if keys(pl, "place", "place"):
        for k in ("country", "city"):
            if not pl.get(k):
                err.append(f'place: "{k}" is required')
        before = len(err)
        num(pl.get("lat"), "place.lat", -90, 90), num(pl.get("lon"), "place.lon", -180, 180)
        if len(err) == before and pl.get("country") and pl.get("city"):
            e, w_ = places.check(pl)
            err.extend(e), warn.extend(w_)
    if st.get("hook") and (not isinstance(st["hook"], list) or len(st["hook"]) != 2):
        err.append('story.hook: must be a list of two short lines, e.g. ["Where will you be born", "this time?"]')
    cast = st.get("cast") or {}
    for name, c in cast.items():
        w = f"cast.{name}"
        if not keys(c, "cast", w):
            continue
        one(c.get("type"), list(C.TYPES), w, "type")
        if not c.get("type"):
            err.append(f'{w}: "type" is required')
        for k, opts in (("hair", C.HAIR), ("headwear", C.HEADWEAR), ("facial", C.FACIAL), ("outfit", C.OUTFIT),
                        ("skin", list(C.SKIN)), ("mask", ["none", "cloth", "gas"])):
            one(c.get(k), opts, w, k)
    custom = st.get("custom_props") or {}
    for name, c in custom.items():
        if not all(k in c for k in ("w", "h", "svg")):
            err.append(f'custom_props.{name}: needs "w", "h" and "svg"')
            continue
        try:
            from .core import raster
            props.custom_prop(name, c["w"], c["h"], c["svg"])
            raster(props.PROPS[name][2](), 0, 0, c["w"], c["h"], scale=.25)
        except Exception as e:
            err.append(f"custom_props.{name}: SVG does not render ({str(e)[:160]})")
    prop_names = list(props.PROPS) + list(custom)
    words_total, first_set = 0, True
    beats = st.get("beats") or []
    for bi, b in enumerate(beats):
        w = f"beats[{bi}]"
        if not keys(b, "beat", w):
            continue
        say = b.get("say", "")
        n = len(plain(say).split())
        words_total += n
        if not n:
            err.append(f'{w}: "say" (the narration sentence) is required')
        if n > 24:
            warn.append(f"{w}: {n} words. Split into two beats (ideal 5-16).")
        if say.count("*") % 2:
            err.append(f"{w}: unbalanced *emphasis* asterisks")
        one(b.get("mood"), MOODS, w, "mood")
        num(b.get("pause"), w + ".pause", 0, 5)
        shots = b.get("shots")
        if not shots:
            err.append(f'{w}: needs "shots" (at least one)')
            continue
        if n > 12 and len(shots) < 2:
            warn.append(f"{w}: long line with one shot; add a second shot to keep the pace.")
        for si, s in enumerate(shots):
            sw = f"{w}.shots[{si}]"
            if not keys(s, "shot", sw):
                continue
            if first_set and not s.get("set"):
                err.append(f'{sw}: the first shot needs a "set"')
            first_set = False
            one(s.get("set"), list(sets.SETS), sw, "set")
            one(s.get("time"), TIMES, sw, "time")
            one(s.get("camera"), CAMERAS, sw, "camera")
            one(s.get("transition"), list(fx.TRANSITIONS), sw, "transition")
            num(s.get("shake"), sw + ".shake", 0, 40)
            at = s.get("at")
            if isinstance(at, str):
                if at.lower().strip(".,?!*") not in [x.lower().strip(".,?!") for x in plain(say).split()]:
                    err.append(f'{sw}.at: the word "{at}" is not in this beat\'s "say"')
            else:
                num(at, sw + ".at", 0, .95)
            for ai, a in enumerate(s.get("actors", [])):
                aw = f"{sw}.actors[{ai}]"
                if not keys(a, "actor", aw):
                    continue
                if a.get("who") not in cast:
                    err.append(f'{aw}: "who" = {a.get("who")!r} is not in cast.{hint(a.get("who"), list(cast))}')
                for k, opts in (("view", VIEWS), ("expr", C.EXPR), ("expr_to", C.EXPR), ("mouth", C.MOUTH), ("hands", C.BUST_HANDS),
                                ("pose", C.POSES), ("move", MOVES)):
                    one(a.get(k), opts, aw, k)
                if isinstance(a.get("x"), str):
                    one(a["x"], list(SLOTS), aw, "x slot")
                else:
                    num(a.get("x"), aw + ".x", -600, 1700)
                num(a.get("y"), aw + ".y", -600, 2800), num(a.get("size"), aw + ".size", .1, 4)
                close = a.get("view", "full") in ("medium", "bust", "closeup", "eyes")
                if close and a.get("pose"):
                    warn.append(f'{aw}: "pose" only works on full/mid/far views; use "hands" for close views.')
                if not close and a.get("hands"):
                    warn.append(f'{aw}: "hands" only works on medium/bust/closeup views; use "pose" here.')
            for pi, p in enumerate(s.get("props", [])):
                pw = f"{sw}.props[{pi}]"
                if not keys(p, "prop", pw):
                    continue
                one(p.get("name"), prop_names, pw, "prop")
                one(p.get("anim"), ANIMS, pw, "anim")
                one(p.get("layer"), LAYERS, pw, "layer")
                if isinstance(p.get("x"), str):
                    one(p["x"], list(SLOTS), pw, "x slot")
                num(p.get("size"), pw + ".size", .05, 8)
            for fi, f in enumerate(s.get("fx", [])):
                fw = f"{sw}.fx[{fi}]"
                if keys(f, "fx", fw):
                    one(f.get("type"), list(fx.FX), fw, "fx type")
                    one(f.get("layer"), ["back", "mid"], fw, "layer")
            for oi, o in enumerate(s.get("overlays", [])):
                ow = f"{sw}.overlays[{oi}]"
                if keys(o, "overlay", ow):
                    one(o.get("type"), list(fx.OVERLAYS), ow, "overlay type")
                    if o.get("type") in ("title", "date", "stamp", "label") and not o.get("text"):
                        err.append(f'{ow}: "{o.get("type")}" needs "text"')
                    if o.get("type") == "counter":
                        num(o.get("to"), ow + ".to", 0)
            for s_ in s.get("sfx", []):
                name = s_ if isinstance(s_, str) else s_.get("name")
                one(name, list(audio.SFX), sw + ".sfx", "sound")
    if beats and not 12 <= len(beats) <= 30:
        warn.append(f"{len(beats)} beats. 16-24 works best.")
    if words_total and not 90 <= words_total <= 230:
        warn.append(f"{words_total} narration words (about {words_total / 2.6 + 9:.0f}s). Aim for 130-190 words, 60-85s.")
    return err, warn


def catalog():
    lines = ["CHARACTER types: " + ", ".join(C.TYPES), "  hair: " + ", ".join(C.HAIR), "  headwear: " + ", ".join(C.HEADWEAR),
             "  facial: " + ", ".join(C.FACIAL), "  outfit: " + ", ".join(C.OUTFIT), "  skin: " + ", ".join(C.SKIN), "  mask: none, cloth, gas",
             "ACTOR views: " + ", ".join(VIEWS), "  expr: " + ", ".join(C.EXPR), "  mouth: " + ", ".join(C.MOUTH),
             "  hands (close views): " + ", ".join(C.BUST_HANDS), "  pose (full views): " + ", ".join(C.POSES), "  move: " + ", ".join(MOVES),
             "SETS: " + ", ".join(sets.SETS), "  time: " + ", ".join(TIMES),
             "PROPS (w x h): " + ", ".join(f"{n} {w}x{h}" for n, (w, h, _) in props.PROPS.items()), "  anim: " + ", ".join(ANIMS),
             "FX: " + ", ".join(fx.FX), "OVERLAYS: " + ", ".join(fx.OVERLAYS), "CAMERA: " + ", ".join(CAMERAS),
             "TRANSITIONS: " + ", ".join(fx.TRANSITIONS), "SFX: " + ", ".join(audio.SFX), "MOODS: " + ", ".join(MOODS),
             "THEMES: green, blue, sepia, crimson, slate", "x slots: " + ", ".join(f"{k}={v}" for k, v in SLOTS.items())]
    return "\n".join(lines)
