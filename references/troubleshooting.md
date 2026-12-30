# Troubleshooting
| Symptom | Fix |
|---|---|
| "Python 3.10-3.13 is required" | Install Python 3.12, run setup with it |
| setup: venv fails on Ubuntu/Debian | `sudo apt install python3-venv`, then setup again |
| model download fails or times out | Run setup again (it resumes). Or download the two files named in the error into `~/.cache/born-this-time/`. Or render with `--tts edge` after `.venv` pip install edge-tts (online) |
| tool call killed during render | Use a smaller `--max-seconds` and rerun; finished shots are kept in `build/` |
| one shot alone exceeds the limit | Split that beat into two shots, or render in a terminal without the limit |
| out of memory | `--jobs 1`; at 4K also set the environment variable `BTT_CACHE_MB=400` |
| globe stops in the wrong place | check `place`, then `bt.py globe "City, Country"` |
| too slow | `--quality draft` (540x960) or `hd` (720x1280); `--jobs N` |
| voice mispronounces a word | Respell it in `say` (the caption shows the respelling too) |
| a change does not appear | Delete the `build/` folder |
| blocked network (sandboxed web chat) | Setup needs pypi.org and github.com |
