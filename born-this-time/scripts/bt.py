#!/usr/bin/env python3
"""born-this-time: turn story.json into a finished vertical video. Run `python bt.py -h`."""
import argparse, json, os, re, shutil, subprocess, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("BTT_CACHE", Path.home() / ".cache" / "born-this-time"))


def venv_dir():
    local = ROOT / ".venv"
    return local if local.exists() or os.access(ROOT, os.W_OK) else CACHE / "venv"


def venv_python():
    return venv_dir() / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def reexec_in_venv():
    py = venv_python()
    if py.exists() and Path(sys.prefix).resolve() != venv_dir().resolve() and not os.environ.get("BTT_NO_VENV"):
        sys.exit(subprocess.call([str(py), str(Path(__file__).resolve()), *sys.argv[1:]]))


def setup(args):
    if not (3, 10) <= sys.version_info[:2] <= (3, 13):
        sys.exit(f"Python 3.10-3.13 is required, this is {sys.version.split()[0]}. Install 3.12 and run: python3.12 scripts/bt.py setup")
    if not venv_python().exists():
        print("creating virtual environment", venv_dir(), flush=True)
        subprocess.check_call([sys.executable, "-m", "venv", str(venv_dir())])
    pip = [str(venv_python()), "-m", "pip", "install", "-q", "--disable-pip-version-check"]
    print("installing packages", flush=True)
    subprocess.check_call(pip + ["-r", str(ROOT / "scripts" / "requirements.txt")])
    if not args.no_model:
        print("downloading the voice model (~340 MB, once)", flush=True)
        code = f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r}); from engine import audio; audio.download_models()"
        if subprocess.call([str(venv_python()), "-c", code]):
            print("Voice model download failed. Installing the online fallback voice (edge-tts). Render with --tts edge.")
            subprocess.check_call(pip + ["edge-tts>=6.1"])
    print("setup complete")


def ffmpeg_exe():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50] or "video"


def load_checked(path, quiet=False):
    from engine import story
    st = story.load(path)
    errors, warnings = story.validate(st)
    for w in warnings:
        print("warning:", w)
    if errors:
        print(f"\n{len(errors)} error(s) in {path}:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    if not quiet:
        print(f"OK: {len(st['beats'])} beats, {sum(len(b['shots']) for b in st['beats'])} shots")
    return st


def prepare(args, st, estimate=False):
    from engine import render, audio
    from engine.core import Ctx
    work = Path(args.story).resolve().parent / "build"
    engine = getattr(args, "tts", None) or "kokoro"
    Ctx.theme, Ctx.accent = st.get("theme", "green"), st.get("accent", "#5cf52c")
    return work, render.build_timeline(st, work, engine, ffmpeg_exe(), estimate)


def cmd_preview(args):
    import numpy as np
    from PIL import Image, ImageDraw
    from engine import render
    st = load_checked(args.story)
    work, (tl, *_) = prepare(args, st, args.estimate)
    film = render.Film(tl, .25)
    tiles = []
    for s in tl["shots"]:
        t = s["a"] + (s["b"] - s["a"]) * .72
        im = Image.fromarray(film.frame(int(t * 30)))
        d = ImageDraw.Draw(im)
        label = f"#{s['i']} " + (f"beat {s['beat']}" if "beat" in s else s["kind"]) + f" {s['a']:.1f}s"
        d.rectangle([0, 0, im.width, 16], fill=(0, 0, 0))
        d.text((4, 3), label, fill=(255, 230, 90))
        tiles.append(im)
    out = Path(args.story).resolve().parent
    for old in out.glob("preview_*.jpg"):
        old.unlink()
    for p in range(0, len(tiles), 12):
        g = Image.new("RGB", (tiles[0].width * 6, tiles[0].height * 2), (20, 20, 20))
        for i, im in enumerate(tiles[p:p + 12]):
            g.paste(im, ((i % 6) * im.width, (i // 6) * im.height))
        path = out / f"preview_{p // 12 + 1}.jpg"
        g.save(path, quality=88)
        print("wrote", path)
    print(f"video length {tl['total']:.1f}s, {len(tl['shots'])} shots. LOOK at every preview image before rendering.")


def cmd_frame(args):
    from PIL import Image
    from engine import render
    st = load_checked(args.story, True)
    work, (tl, *_) = prepare(args, st, args.estimate)
    out = Path(args.story).resolve().parent / f"frame_{args.t:.2f}.png"
    Image.fromarray(render.Film(tl, args.scale).frame(int(args.t * 30))).save(out)
    print("wrote", out)


def total_ram_gb():
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
            m = MS()
            m.len = ctypes.sizeof(m)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.a / 1e9
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except Exception:
        return 8


def auto_jobs(scale):
    """As many workers as the CPU allows without running out of memory."""
    per_worker = 3.5 if scale > 1.5 else 1.5
    return max(1, min(8, (os.cpu_count() or 2) - 1, int(total_ram_gb() * .7 / per_worker)))


def cmd_render(args):
    from engine import render, audio
    st = load_checked(args.story)
    work, (tl, vo, events, ambience, sections) = prepare(args, st)
    scale = {"draft": .5, "720p": 2 / 3, "hd": 1.0, "1080p": 1.0, "final": 1.0, "4k": 2.0}[args.quality]
    jobs = args.jobs or auto_jobs(scale)
    paths, finished = render.render_all(tl, scale, work, ffmpeg_exe(), jobs, args.max_seconds)
    if not finished:
        print("\nTIME BUDGET REACHED. Progress is saved. Run the SAME command again to continue.")
        sys.exit(3)
    mix = work / "mix.wav"
    print("mixing sound", flush=True)
    audio.mix(vo, events, ambience, sections, tl["total"], mix)
    lst = work / "segments.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in paths if p.exists()), encoding="utf-8")
    out_dir = Path(args.story).resolve().parent / "output"
    out_dir.mkdir(exist_ok=True)
    name = slug(st["title"]) + ("" if scale == 1.0 else f"-{args.quality}")
    out = out_dir / f"{name}.mp4"
    subprocess.check_call([ffmpeg_exe(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(mix), "-map", "0:v", "-map", "1:a",
                           "-c:v", "copy", "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                           "-t", f"{tl['total']:.3f}", "-movflags", "+faststart", str(out)])
    (out_dir / f"{name}.sources.txt").write_text("Sources\n" + "\n".join(st["sources"]) + "\n", encoding="utf-8")
    print(f"\nDONE: {out}  ({tl['total']:.1f}s, {out.stat().st_size / 1e6:.1f} MB)")


def cmd_new(args):
    d = Path(args.dir or "stories") / slug(args.topic)
    d.mkdir(parents=True, exist_ok=True)
    f = d / "story.json"
    if f.exists():
        sys.exit(f"{f} already exists")
    tpl = json.loads((ROOT / "assets" / "template.json").read_text(encoding="utf-8"))
    tpl["title"] = args.topic
    if args.place:
        from engine import places
        city, country = places.split(args.place)
        tpl["place"] = {"country": country, "city": city}
        hits = places.locate(city, country)
        if hits:
            tpl["place"].update(lat=hits[0]["lat"], lon=hits[0]["lon"])
            print(f"place found: {hits[0]['name']} ({hits[0]['lat']}, {hits[0]['lon']})")
        else:
            tpl["place"].update(lat="TODO", lon="TODO")
            print("place not in the offline city list: research its latitude and longitude")
    f.write_text(json.dumps(tpl, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {f}. Research the topic, replace every TODO, then: check, preview, render.")


def cmd_locate(args):
    from engine import places
    city, country = places.split(args.place)
    hits = places.locate(city, country)
    for h in hits[:8]:
        print(f"{h['name']}, {h['country']}: lat {h['lat']}, lon {h['lon']} (population {h['population']:,})")
    if not hits:
        sys.exit("not in the offline city list: research the coordinates and put them in place.lat / place.lon")


def cmd_globe(args):
    """Still image of where the globe will stop, plus four moments of the spin."""
    from PIL import Image
    from engine import places, fx
    from engine.core import Ctx
    city, country = places.split(args.place)
    if args.lat is None or args.lon is None:
        hits = places.locate(city, country)
        if not hits:
            sys.exit("place not found: add --lat and --lon")
        args.lat, args.lon = hits[0]["lat"], hits[0]["lon"]
    Ctx.scale = .25
    place = {"city": city, "country": country, "lat": args.lat, "lon": args.lon}
    hook = ["Where will you be born", "this time?"]
    frames = [Image.fromarray(fx.intro_frame(t, 5, 2.6, place, hook)) for t in (0, .7, 1.4, 2.1, 3.8)]
    sheet = Image.new("RGB", (frames[0].width * 5, frames[0].height))
    for i, im in enumerate(frames):
        sheet.paste(im, (i * im.width, 0))
    out = f"globe_{slug(city)}.png"
    sheet.save(out)
    print(f"wrote {out}: stops at {args.lat}, {args.lon}")


def cmd_doctor(args):
    ok = True
    for mod in ("numpy", "cv2", "PIL", "resvg_py", "scipy", "soundfile", "imageio_ffmpeg", "kokoro_onnx", "geonamescache"):
        try:
            __import__(mod)
            print("ok  ", mod)
        except Exception as e:
            ok = False
            print("FAIL", mod, e)
    try:
        print("ok   ffmpeg", ffmpeg_exe())
    except Exception as e:
        ok = False
        print("FAIL ffmpeg", e)
    for n in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        print("ok  " if (CACHE / n).exists() else "MISSING", n)
    print("\nready" if ok else "\nrun: python scripts/bt.py setup")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="install everything (run once)")
    p.add_argument("--no-model", action="store_true")
    sub.add_parser("doctor", help="check the installation")
    sub.add_parser("catalog", help="list every set, prop, effect, sound...")
    p = sub.add_parser("new", help="create a story template")
    p.add_argument("topic")
    p.add_argument("--dir")
    p.add_argument("--place", help='"City, Country" - fills the coordinates')
    p = sub.add_parser("locate", help='coordinates of "City, Country"')
    p.add_argument("place")
    p = sub.add_parser("globe", help="preview where the globe stops")
    p.add_argument("place")
    p.add_argument("--lat", type=float)
    p.add_argument("--lon", type=float)
    for name in ("check", "preview", "render", "frame"):
        p = sub.add_parser(name)
        p.add_argument("story")
        if name in ("preview", "render", "frame"):
            p.add_argument("--tts", choices=["kokoro", "edge"], default="kokoro")
        if name in ("preview", "frame"):
            p.add_argument("--estimate", action="store_true", help="skip the voice, use estimated timing")
        if name == "frame":
            p.add_argument("--t", type=float, required=True)
            p.add_argument("--scale", type=float, default=.5)
        if name == "render":
            p.add_argument("--quality", choices=["draft", "720p", "hd", "1080p", "4k", "final"], default="hd",
                           help="draft 540x960, 720p, hd/1080p 1080x1920, 4k 2160x3840")
            p.add_argument("--jobs", type=int, default=0)
            p.add_argument("--max-seconds", type=int, default=0, help="stop safely before an agent/tool timeout (exit code 3: run again)")
    args = ap.parse_args()
    if args.cmd == "setup":
        return setup(args)
    reexec_in_venv()
    sys.path.insert(0, str(ROOT / "scripts"))
    if args.cmd == "doctor":
        return cmd_doctor(args)
    try:
        import numpy, cv2, resvg_py  # noqa
    except ImportError as e:
        sys.exit(f"missing package: {e.name}. Run first: python {Path(__file__)} setup")
    if args.cmd == "catalog":
        from engine import story
        print(story.catalog())
    elif args.cmd == "new":
        cmd_new(args)
    elif args.cmd == "locate":
        cmd_locate(args)
    elif args.cmd == "globe":
        cmd_globe(args)
    elif args.cmd == "check":
        load_checked(args.story)
    else:
        {"preview": cmd_preview, "render": cmd_render, "frame": cmd_frame}[args.cmd](args)


if __name__ == "__main__":
    main()
