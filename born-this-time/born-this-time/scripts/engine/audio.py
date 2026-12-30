"""Narration (TTS + word timing), synthesised sound effects, ambience, score and mix."""
import hashlib, json, math, os, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly

SR = 48000
CACHE = Path(os.environ.get("BTT_CACHE", Path.home() / ".cache" / "born-this-time"))
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = {"kokoro-v1.0.onnx": 325_000_000, "voices-v1.0.bin": 28_000_000}


# ------------------------------------------------------------------ voice
def download_models():
    """Fetch the Kokoro files (~340 MB once), resuming partial downloads."""
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, approx in MODEL_FILES.items():
        dst = CACHE / name
        if dst.exists():
            continue
        part = CACHE / (name + ".part")
        for attempt in range(5):
            have = part.stat().st_size if part.exists() else 0
            req = urllib.request.Request(MODEL_URL + name, headers={"Range": f"bytes={have}-"} if have else {})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    total = have + int(r.headers.get("Content-Length", 0)) if r.status == 206 else int(r.headers.get("Content-Length", 0))
                    with open(part, "ab" if r.status == 206 else "wb") as f:
                        while chunk := r.read(1 << 20):
                            f.write(chunk)
                if total and part.stat().st_size < total:
                    raise IOError("incomplete download")
                part.rename(dst)
                break
            except Exception as e:
                print(f"  download {name}: {e} (retry {attempt + 1}/5)", flush=True)
        if not dst.exists():
            raise RuntimeError(f"Could not download {name}. Download it from {MODEL_URL}{name} into {CACHE}")


_kokoro = None


def _say_kokoro(text, voice, speed):
    global _kokoro
    if _kokoro is None:
        download_models()
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(CACHE / "kokoro-v1.0.onnx"), str(CACHE / "voices-v1.0.bin"))
    a, sr = _kokoro.create(text, voice=voice, speed=speed, lang="en-gb" if voice.startswith("b") else "en-us")
    return np.asarray(a, np.float32), sr


EDGE_VOICE = {"am_onyx": "en-US-ChristopherNeural", "am_michael": "en-US-GuyNeural", "bm_george": "en-GB-RyanNeural",
              "af_heart": "en-US-AriaNeural", "bf_emma": "en-GB-SoniaNeural"}


def _say_edge(text, voice, speed, ffmpeg):
    with tempfile.TemporaryDirectory() as d:
        mp3, wav = Path(d) / "a.mp3", Path(d) / "a.wav"
        subprocess.run([sys.executable, "-m", "edge_tts", "--voice", EDGE_VOICE.get(voice, "en-US-ChristopherNeural"),
                        f"--rate={int((speed - 1) * 100):+d}%", "--text", text, "--write-media", str(mp3)], check=True)
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(mp3), "-ac", "1", str(wav)], check=True)
        a, sr = sf.read(wav, dtype="float32")
    return a, sr


def speak(text, voice, speed, engine, cache_dir, ffmpeg):
    """Return trimmed 48 kHz mono narration for `text` (cached)."""
    key = hashlib.sha1(f"{engine}|{voice}|{speed}|{text}".encode()).hexdigest()[:16]
    path = Path(cache_dir) / f"vo_{key}.wav"
    if path.exists():
        return sf.read(path, dtype="float32")[0]
    a = None
    if engine == "kokoro":
        a, sr = _say_kokoro(text, voice, speed)
    else:
        a, sr = _say_edge(text, voice, speed, ffmpeg)
    nz = np.where(np.abs(a) > .012)[0]
    if not len(nz):
        raise RuntimeError(f"TTS produced silence for: {text!r}")
    a = a[max(0, nz[0] - int(sr * .02)):nz[-1] + int(sr * .08)]
    if sr != SR:
        g = math.gcd(sr, SR)
        a = resample_poly(a, SR // g, sr // g).astype(np.float32)
    a = a / max(1e-6, np.abs(a).max()) * .89
    sf.write(path, a, SR)
    return a


def syllables(w):
    w = re.sub(r"[^a-z0-9]", "", w.lower())
    if not w:
        return 1
    if w.isdigit():
        return max(2, len(w) * 2)
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and n > 1:
        n -= 1
    return max(1, n)


def align(words, audio):
    """Estimate (start, end) per word: match punctuation to real pauses, then weight by syllables."""
    dur = len(audio) / SR
    hop = int(SR * .01)
    env = np.array([np.sqrt(np.mean(audio[i:i + hop] ** 2)) for i in range(0, max(1, len(audio) - hop), hop)])
    quiet = env < max(.012, env.max() * .05)
    gaps, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if j - i >= 8 and i > 5 and j < len(quiet) - 5:
                gaps.append((i * .01, j * .01))
            i = j
        else:
            i += 1
    breaks = [i for i, w in enumerate(words[:-1]) if re.search(r"[.,;:?!]$", w)]
    total = sum(syllables(w) + .4 for w in words)
    acc, predicted = 0, []
    for i, w in enumerate(words):
        acc += syllables(w) + .4
        if i in breaks:
            predicted.append((i, acc / total * dur))
    anchors, free = [], list(gaps)
    for i, t in predicted:
        cands = [g for g in free if abs((g[0] + g[1]) / 2 - t) < 1.1 and (not anchors or g[0] > anchors[-1][1][1])]
        if cands:
            g = min(cands, key=lambda g: abs((g[0] + g[1]) / 2 - t) - (g[1] - g[0]))
            anchors.append((i, g))
            free.remove(g)
    times, lo, t0 = [], 0, 0.0
    for i, (gs, ge) in anchors + [(len(words) - 1, (dur, dur))]:
        seg = words[lo:i + 1]
        tot = sum(syllables(w) + .4 for w in seg) or 1
        t = t0
        for w in seg:
            d = max(.01, gs - t0) * (syllables(w) + .4) / tot
            times.append((t, t + d))
            t += d
        lo, t0 = i + 1, ge
    return times


# ------------------------------------------------------------------ synthesis
def T(d):
    return np.arange(int(d * SR)) / SR


def noise(d, seed=1):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def filt(x, f, kind="low", order=2):
    f = np.clip(np.atleast_1d(f), 20, SR / 2 - 200)
    return sosfilt(butter(order, f if len(f) > 1 else f[0], kind, fs=SR, output="sos"), x)


def env(d, a=.01, r=.2):
    t = T(d)
    return np.minimum(1, t / max(a, 1e-4)) * np.minimum(1, (d - t) / max(r, 1e-4)).clip(0, 1)


def tone(f, d, decay=0, harm=((1, 1),)):
    t = T(d)
    return sum(np.sin(2 * np.pi * f * h * t) * g for h, g in harm) * np.exp(-t * decay)


def sweep(f0, f1, d):
    t = T(d)
    return np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, len(t))) / SR)


def reverb(x, secs=1.6, wet=.25, seed=9):
    ir = noise(secs, seed) * np.exp(-T(secs) * 5 / secs)
    ir = filt(ir, 4500)
    ir /= np.sqrt(np.sum(ir ** 2))
    tail = fftconvolve(x, ir)
    out = np.zeros(len(tail))
    out[:len(x)] = x
    return out + tail * wet


def scatter(d, rate, make, seed=4):
    R = np.random.default_rng(seed)
    out = np.zeros(int(d * SR))
    t = R.uniform(0, 1 / rate)
    while t < d:
        x = make(R)
        i = int(t * SR)
        out[i:i + len(x)] += x[:len(out) - i]
        t += R.exponential(1 / rate) * .6 + .4 / rate
    return out


def click(f, decay=160, d=.05):
    return tone(f, d, decay)


SFX = {}


def sfx(fn):
    SFX[fn.__name__] = fn
    return fn


@sfx
def whoosh(d=.55):
    t = T(d)
    u = t / d
    air = (filt(noise(d, 2), [180, 600], "band") * (1 - u) + filt(noise(d, 3), [600, 2200], "band") * np.sin(np.pi * u)
           + filt(noise(d, 4), [2200, 7000], "band") * u * .6)
    return (air + sweep(70, 150, d) * .25) * np.sin(np.pi * u ** .8) ** 2

@sfx
def impact(d=1.4):
    body = np.tanh(1.8 * sweep(120, 34, d) * np.exp(-T(d) * 4.2))
    crunch = filt(noise(d, 3), 900) * np.exp(-T(d) * 17) * .9
    snap = filt(noise(d, 8), 2800, "high") * np.exp(-T(d) * 70) * .35
    return reverb(body + crunch + snap, 1.6, .3) * .8

@sfx
def boom(d=2.6):
    return reverb(np.tanh(2.2 * sweep(72, 26, d) * np.exp(-T(d) * 1.8)) * .8 + filt(noise(d, 5), 180) * np.exp(-T(d) * 2) * 1.6, 2.2, .35)

@sfx
def riser(d=2.0):
    t = T(d)
    return (sweep(110, 520, d) * .25 + filt(noise(d, 6), 1500, "high") * .2) * (t / d) ** 2.4 * env(d, .01, .03)

@sfx
def heartbeat(d=2.4):
    out = np.zeros(int(d * SR))
    for t0 in np.arange(0, d - .5, .9):
        for off, g in ((0, 1.0), (.24, .7)):
            x = sweep(75, 40, .28) * np.exp(-T(.28) * 14) * g
            i = int((t0 + off) * SR)
            out[i:i + len(x)] += x
    return out

@sfx
def tick(d=.05):
    return click(1900, 150) * .5

@sfx
def ding(d=1.6):
    return reverb(tone(880, d, 3.4, ((1, 1), (2.76, .45), (5.4, .2))), 1.2, .25) * .5

@sfx
def bell(d=3.0):
    return reverb(tone(340, d, 1.4, ((1, 1), (2.0, .6), (2.4, .4), (3.0, .25), (4.2, .2))), 2, .3) * .4

@sfx
def glass(d=1.1):
    base = filt(noise(d, 7), 2500, "high") * np.exp(-T(d) * 14)
    shards = scatter(d, 26, lambda R: tone(R.uniform(2200, 7500), .12, 45) * R.uniform(.2, .6), 8) * np.exp(-T(d) * 3.5)
    return reverb(base + shards, .9, .2) * .8

@sfx
def metal(d=1.4):
    return reverb(tone(420, d, 5, ((1, 1), (1.47, .8), (2.09, .6), (2.56, .5), (3.91, .3))) + filt(noise(d, 9), 3000, "high") * np.exp(-T(d) * 40), 1.3, .3) * .4

@sfx
def hammer(d=2.0):
    out = np.zeros(int(d * SR))
    for t0 in (0, .55, 1.1):
        x = metal(.45) * .9 + impact(.45)[:len(metal(.45))] * .5 if False else tone(520, .4, 14, ((1, 1), (1.5, .7), (2.7, .4))) * .5 + sweep(140, 60, .4) * np.exp(-T(.4) * 16)
        i = int(t0 * SR)
        out[i:i + len(x)] += x
    return out

@sfx
def footsteps(d=2.4):
    out = np.zeros(int(d * SR))
    for k, t0 in enumerate(np.arange(0, d - .2, .48)):
        x = filt(noise(.14, 20 + k), 900) * np.exp(-T(.14) * 35) + sweep(100, 55, .14) * np.exp(-T(.14) * 30)
        i = int(t0 * SR)
        out[i:i + len(x)] += x * (.9 if k % 2 else .7)
    return out

@sfx
def running(d=2.4):
    out = np.zeros(int(d * SR))
    for k, t0 in enumerate(np.arange(0, d - .2, .19)):
        x = filt(noise(.1, 40 + k), 1100) * np.exp(-T(.1) * 45) + sweep(110, 60, .1) * np.exp(-T(.1) * 38)
        i = int(t0 * SR)
        out[i:i + len(x)] += x
    return out

@sfx
def breath(d=2.6):
    out = np.zeros(int(d * SR))
    for k, t0 in enumerate(np.arange(0, d - .55, .7)):
        x = filt(noise(.55, 60 + k), [450, 2200], "band") * np.sin(np.pi * T(.55) / .55) ** 2 * (1 if k % 2 == 0 else .7)
        i = int(t0 * SR)
        out[i:i + len(x)] += x
    return out * .8

@sfx
def door(d=1.2):
    creak = sweep(190, 320, .7) * (np.sin(2 * np.pi * 31 * T(.7)) > .2) * env(.7, .05, .2) * .25
    out = np.zeros(int(d * SR))
    out[:len(creak)] += filt(creak, 2500)
    x = sweep(120, 55, .35) * np.exp(-T(.35) * 14) + filt(noise(.35, 4), 600) * np.exp(-T(.35) * 25)
    out[int(.75 * SR):int(.75 * SR) + len(x)] += x
    return reverb(out, .8, .2)

@sfx
def paper(d=.6):
    return filt(noise(d, 11), 2500, "high") * (np.abs(filt(noise(d, 12), 24)) * 6).clip(0, 1) * env(d, .03, .2) * .7

@sfx
def coins(d=1.6):
    return reverb(scatter(d, 17, lambda R: tone(R.uniform(2800, 6200), .18, 30, ((1, 1), (1.51, .5))) * R.uniform(.2, .5), 13), .6, .15) * .7

@sfx
def typing(d=2.0):
    return scatter(d, 8, lambda R: click(R.uniform(1500, 2600), 220) * .5 + filt(noise(.05, 3), 3000, "high") * np.exp(-T(.05) * 120) * .4, 14)

@sfx
def siren(d=4.0):
    t = T(d)
    f = 640 + 230 * np.sin(2 * np.pi * .42 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return reverb(np.tanh(x * 1.8) * env(d, .5, .9) * .22, 1.8, .4)

@sfx
def alarm(d=3.0):
    t = T(d)
    return np.sign(np.sin(2 * np.pi * 760 * t)) * (np.sin(2 * np.pi * 2.2 * t) > 0) * env(d, .02, .3) * .12

@sfx
def geiger(d=4.0):
    R = np.random.default_rng(15)
    out = np.zeros(int(d * SR))
    t = 0.0
    while t < d - .02:
        rate = 7 + 55 * (t / d) ** 2
        t += R.exponential(1 / rate)
        x = filt(noise(.006, int(t * 1000) % 997), 1800, "high") * np.exp(-T(.006) * 500)
        i = int(t * SR)
        out[i:i + len(x)] += x[:max(0, len(out) - i)] * .9
    return out

@sfx
def shimmer(d=2.6):
    return reverb(sum(tone(f, d, 1.1) * (.6 + .4 * np.sin(2 * np.pi * r * T(d))) for f, r in ((1318, 3.1), (1760, 4.3), (2637, 5.7), (3520, 2.3))) * env(d, .6, 1.0) * .09, 2, .5)

@sfx
def explosion(d=3.0):
    return reverb(np.tanh(3 * (filt(noise(d, 16), 900) * np.exp(-T(d) * 3) + sweep(90, 28, d) * np.exp(-T(d) * 2))) * .9, 2.0, .3)

@sfx
def rumble(d=3.0):
    return filt(noise(d, 17), 95, "low", 4) * 5 * env(d, .7, .8)

@sfx
def thunder(d=3.5):
    return reverb(filt(noise(d, 18), 260) * np.exp(-T(d) * 1.2) * (1 + 2 * np.abs(filt(noise(d, 19), 7))) * 1.4, 2.4, .4)

@sfx
def fire(d=4.0):
    return filt(noise(d, 20), [180, 1100], "band") * .35 + scatter(d, 24, lambda R: filt(noise(.02, int(R.integers(999))), 2000, "high") * np.exp(-T(.02) * 180) * R.uniform(.3, 1.2), 21)

@sfx
def water(d=4.0):
    t = T(d)
    return (filt(noise(d, 22), [200, 900], "band") * (.6 + .4 * np.sin(2 * np.pi * .7 * t)) + filt(noise(d, 23), [1500, 4000], "band") * .12) * env(d, .5, .8)

@sfx
def splash(d=1.2):
    return reverb(filt(noise(d, 24), [400, 5000], "band") * np.exp(-T(d) * 5), 1.0, .3)

@sfx
def drip(d=2.0):
    return reverb(scatter(d, 2.6, lambda R: sweep(R.uniform(500, 800), R.uniform(1500, 2100), .08) * np.exp(-T(.08) * 40) * .6, 25), 1.0, .4)

@sfx
def hiss(d=3.0):
    return filt(noise(d, 26), 3200, "high") * env(d, .15, .9) * .4

@sfx
def wind(d=5.0):
    t = T(d)
    return filt(noise(d, 27), [150, 700], "band") * (.55 + .45 * np.sin(2 * np.pi * .23 * t + 1)) * env(d, 1, 1)

@sfx
def rain(d=5.0):
    return (filt(noise(d, 28), [900, 7000], "band") * .3 + scatter(d, 90, lambda R: click(R.uniform(900, 3000), 400, .012) * R.uniform(.1, .5), 29)) * env(d, .4, .6)

@sfx
def crickets(d=5.0):
    def chirp(R):
        t = T(.22)
        return np.sin(2 * np.pi * R.uniform(4100, 4500) * t) * (np.sin(2 * np.pi * 32 * t) > 0) * np.sin(np.pi * t / .22) * R.uniform(.15, .4)
    return scatter(d, 2.2, chirp, 30) * .5

@sfx
def birds(d=5.0):
    def chirp(R):
        f = R.uniform(2400, 3600)
        return sweep(f, f * R.uniform(1.1, 1.5), .11) * np.sin(np.pi * T(.11) / .11) * R.uniform(.1, .3)
    return scatter(d, 2.4, chirp, 31) * .5

@sfx
def crowd(d=5.0):
    n = sum(filt(noise(d, 70 + i), [f, f * 1.7], "band") * np.abs(filt(noise(d, 80 + i), 4)) * 9 for i, f in enumerate((180, 320, 520, 850)))
    return reverb(n * env(d, .5, .6) * .25, 1.0, .25)[:int(d * SR)]

@sfx
def hum(d=5.0):
    return (tone(55, d, 0, ((1, 1), (2, .5), (3, .25))) * .12 + filt(noise(d, 32), 250) * .25) * env(d, .5, .5)

@sfx
def engine(d=3.0):
    t = T(d)
    return filt(np.sign(np.sin(2 * np.pi * 46 * t)) * .3 + noise(d, 33) * .2, 320) * (1 + .3 * np.sin(2 * np.pi * 11 * t)) * env(d, .4, .5)

@sfx
def train_horn(d=2.4):
    return reverb(np.tanh(sum(tone(f, d) for f in (311, 370, 466))) * env(d, .12, .4) * .2, 1.8, .4)

@sfx
def ship_horn(d=3.0):
    return reverb(np.tanh(sum(tone(f, d, 0, ((1, 1), (2, .6), (3, .4))) for f in (87, 110)) * .9) * env(d, .25, .6) * .3, 2.5, .45)

@sfx
def tinnitus(d=2.6):
    return (tone(5200, d) + tone(5230, d) * .6) * env(d, .05, 1.8) * .07

@sfx
def static(d=1.0):
    return filt(noise(d, 34), [600, 6000], "band") * env(d, .01, .1) * .35


@sfx
def globe_spin(d=3.0):
    """Air rush plus a ratchet that slows down and stops with the globe."""
    d = max(.8, d)
    t = T(d)
    speed = np.clip(1 - t / d, 0, 1)
    air = filt(noise(d, 90), [250, 1400], "band") * speed ** 1.2 * .5
    hum_ = np.sin(2 * np.pi * np.cumsum(60 + 190 * speed) / SR) * speed * .16
    out = air + hum_
    x = .02
    while x < d - .03:
        c = click(1250, 260, .03) * .55 + filt(noise(.03, 91), 2500, "high") * np.exp(-T(.03) * 300) * .3
        i = int(x * SR)
        out[i:i + len(c)] += c[:len(out) - i]
        x += .028 + .24 * (x / d) ** 3
    return out * env(d, .12, .02)

@sfx
def pin_drop(d=.9):
    out = np.zeros(int(d * SR))
    fall = sweep(2200, 700, .12) * np.linspace(0, .25, int(.12 * SR))
    hit = sweep(190, 70, .3) * np.exp(-T(.3) * 17) + tone(820, .3, 30, ((1, .5), (2.3, .3))) + filt(noise(.3, 92), [900, 5000], "band") * np.exp(-T(.3) * 90)
    out[:len(fall)] += fall
    out[len(fall):len(fall) + len(hit)] += hit
    return reverb(out, .8, .22)

@sfx
def sub_drop(d=1.8):
    return np.tanh(1.6 * sweep(95, 28, d) * np.exp(-T(d) * 2.1)) * env(d, .006, .3)

@sfx
def reverse(d=1.1):
    swell = reverb(filt(noise(.12, 93), [500, 6000], "band") + tone(440, .12, 20), d, 1.0)[:int(d * SR)][::-1].copy()
    return swell * env(len(swell) / SR, .2, .02)[:len(swell)]

@sfx
def swish(d=.28):
    t = T(d)
    return (filt(noise(d, 94), [1200, 3000], "band") * (1 - t / d) + filt(noise(d, 95), [3000, 8000], "band") * (t / d)) * np.sin(np.pi * t / d) ** 2

@sfx
def pop(d=.16):
    return sweep(320, 950, d) * np.exp(-T(d) * 30) + filt(noise(d, 96), 3000, "high") * np.exp(-T(d) * 200) * .4

@sfx
def camera_shutter(d=.3):
    out = np.zeros(int(d * SR))
    for x, g in ((0, 1.0), (.09, .7)):
        c = filt(noise(.04, 97), [1500, 7000], "band") * np.exp(-T(.04) * 140) * g
        out[int(x * SR):int(x * SR) + len(c)] += c
    return out

SET_AMBIENCE = {"slum": "crickets", "street": "crowd", "village": "crickets", "factory": "hum", "control_room": "hum", "hospital": "hum",
                "clinic_ruin": "wind", "scrapyard": "wind", "cemetery": "wind", "forest": "birds", "sea": "water", "ship_deck": "water",
                "mountain": "wind", "tunnel": "drip", "power_plant": "hum", "field": "wind", "dam": "water", "station": "crowd",
                "stadium": "crowd", "market": "crowd", "cockpit": "engine", "home": None, "room": None}
FX_SOUND = {"gas": "hiss", "fire": "fire", "rain": "rain", "flood": "water", "explosion": "explosion", "sparkle": "shimmer",
            "alarm": "siren", "cracks": "rumble", "lightning": "thunder", "embers": "fire", "speedlines": "whoosh", "flash": "impact", "snow": "wind"}

# ------------------------------------------------------------------ score
CHORDS = {"calm": [(146.8, 220, 349.2), (116.5, 233.1, 349.2)], "mystery": [(146.8, 220, 311.1), (155.6, 233.1, 349.2)],
          "tension": [(73.4, 110, 155.6), (69.3, 103.8, 155.6)], "dread": [(55, 82.4, 116.5), (58.3, 87.3, 123.5)],
          "somber": [(146.8, 220, 349.2), (116.5, 174.6, 293.7), (98, 196, 293.7), (110, 220, 277.2)],
          "hope": [(146.8, 220, 370), (196, 246.9, 392), (110, 220, 329.6), (146.8, 293.7, 370)]}


def pad(chord, d, bright=900):
    t = T(d)
    out = 0
    for f in chord:
        for det in (-.0035, 0, .0035):
            ph = (t * f * (1 + det)) % 1
            out = out + (2 * ph - 1)
    return filt(out / 9, bright, "low", 3) * env(d, min(1.2, d / 3), min(1.2, d / 3))


def note(f, d=2.4):
    return reverb(tone(f, d, 2.2, ((1, 1), (2, .35), (3, .12))) * env(d, .008, .2), 2.0, .45)


def score(sections, total):
    """sections: [(start, end, mood)] -> stereo array."""
    n = int(total * SR) + SR * 4
    L, Rr = np.zeros(n), np.zeros(n)

    def add(buf, t, x, g):
        i = int(max(0, t) * SR)
        if i < n:
            buf[i:i + len(x)] += x[:n - i] * g
    merged = []
    for a, b, m in sections:
        if merged and merged[-1][2] == m:
            merged[-1][1] = b
        else:
            merged.append([a, b, m])
    for a, b, mood in merged:
        chords = CHORDS.get(mood, CHORDS["somber"])
        t, i = a, 0
        while t < b - .2:
            d = min(4.0, b - t)
            x = pad(chords[i % len(chords)], d + .8, 650 if mood in ("dread", "tension") else 1100)
            add(L, t - .4, x, .55), add(Rr, t - .388, x, .55)
            if mood in ("somber", "calm", "hope", "mystery"):
                for k, f in enumerate((chords[i % len(chords)][2], chords[i % len(chords)][1])):
                    y = note(f * (2 if mood == "hope" else 1))
                    add(L, t + .3 + k * 1.9, y, .22 - k * .06), add(Rr, t + .3 + k * 1.9, y, .16 + k * .06)
            if mood in ("tension", "dread"):
                for k in np.arange(0, d - .05, .5 if mood == "tension" else 1.0):
                    y = sweep(62, 44, .32) * np.exp(-T(.32) * 11)
                    add(L, t + k, y, .7), add(Rr, t + k, y, .7)
                    if mood == "tension":
                        z = tone(chords[i % len(chords)][2] * 4, .09, 40)
                        add(L, t + k + .25, z, .09), add(Rr, t + k + .25, z, .12)
            t += 4.0
            i += 1
    return np.stack([L, Rr], 1)[:int(total * SR)]


USER_SFX = Path(__file__).resolve().parents[2] / "assets" / "sfx"


def user_sfx(name, dur=None):
    """A recording in assets/sfx/<name>.wav (or .mp3 .ogg .flac) replaces the synthesised sound."""
    for ext in (".wav", ".mp3", ".ogg", ".flac"):
        p = USER_SFX / (name + ext)
        if p.exists():
            x, sr = sf.read(p, dtype="float32", always_2d=True)
            x = x.mean(1)
            if sr != SR:
                g = math.gcd(sr, SR)
                x = resample_poly(x, SR // g, sr // g)
            if dur:
                n = int(dur * SR)
                x = np.tile(x, n // max(1, len(x)) + 1)[:n]
                tail = min(n, int(.2 * SR))
                x[n - tail:] *= np.linspace(1, 0, tail)
            return x
    return None


def render_sfx(name, dur=None):
    """Any sound at any length: generate comfortably long, then trim with a soft tail."""
    own = user_sfx(name, dur)
    if own is not None:
        return own
    if not dur:
        return SFX[name]()
    if name == "globe_spin":
        return SFX[name](dur)
    dur = max(.15, float(dur))
    x = SFX[name](max(2.5, dur))
    n = min(len(x), int((dur + .4) * SR))
    x = x[:n].copy()
    tail = min(n, int(.25 * SR))
    x[n - tail:] *= np.linspace(1, 0, tail)
    return x


def mix(vo, events, ambience, sections, total, out_path):
    """vo: mono; events: [(t, name, gain, pan, dur|None)]; ambience: [(start, end, name)]."""
    n = int(total * SR)
    fx_bus = np.zeros((n, 2))
    cache = {}

    def place(t, x, gain, pan=0.0):
        i = int(max(0, t) * SR)
        if i >= n:
            return
        x = x[:n - i]
        sweep_ = pan * np.linspace(1, -1, len(x)) if pan and len(x) < SR else np.full(len(x), pan)   # short sounds fly across
        fx_bus[i:i + len(x), 0] += x * gain * np.minimum(1, 1 - sweep_)
        fx_bus[i:i + len(x), 1] += x * gain * np.minimum(1, 1 + sweep_)
    for t, name, gain, pan, dur in events:
        key = (name, round(dur, 1) if dur else None)
        if key not in cache:
            x = render_sfx(name, round(dur, 1) if dur else None)
            cache[key] = x / max(1e-6, np.abs(x).max())
        place(t, cache[key], .42 * gain, pan)
    for a, b, name in ambience:
        x = render_sfx(name, b - a + .4)[:int((b - a + .4) * SR)]
        ramp = np.minimum(1, np.minimum(np.arange(len(x)), np.arange(len(x))[::-1]) / (.4 * SR))
        x = x / max(1e-6, np.abs(x).max()) * ramp
        place(a - .2, x, .13)
    for ch, seed in ((0, 101), (1, 202)):      # different room reflections left and right = width
        ir = noise(.9, seed) * np.exp(-T(.9) * 6)
        ir = filt(filt(ir, 250, "high"), 5000)
        ir /= np.sqrt(np.sum(ir ** 2))
        fx_bus[:, ch] += fftconvolve(fx_bus[:, ch], ir)[:n] * .14
    music = score(sections, total)
    music /= max(1e-6, np.abs(music).max())
    voice = np.zeros(n)
    voice[:min(n, len(vo))] = vo[:n]
    level = filt(np.abs(voice), 6, "low", 1)
    duck = 1 - .45 * np.clip(level * 9, 0, 1)
    out = voice[:, None] * .92 + fx_bus * (.45 + .55 * duck)[:, None] + music * (.24 * duck)[:, None]
    fade = np.minimum(1, (total - np.arange(n) / SR) / .8).clip(0, 1)
    out = sosfilt(butter(2, 28, "high", fs=SR, output="sos"), out * fade[:, None], axis=0)
    level = filt(np.abs(out).max(1), 12, "low", 1)                       # gentle bus compression
    out *= np.minimum(1, (.3 / np.maximum(level, .3)) ** .35)[:, None]
    out = np.tanh(out * 1.12) * .95
    sf.write(out_path, out.astype(np.float32), SR)
