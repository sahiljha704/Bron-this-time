# born-this-time

Makes narrated 2D animated vertical videos about real incidents, from one sentence.

## Use it
1. Unzip.
2. **Claude Code:** move the `born-this-time` folder to `~/.claude/skills/`, then ask: *create a video on the Chernobyl disaster*.
3. **Codex, Antigravity, Cursor or any other agent** that can run terminal commands: put the folder in your project and say:
   *Read born-this-time/SKILL.md and create a video on the Chernobyl disaster.*

## Needs
Python 3.10-3.13, internet for the first setup (about 340 MB voice model plus packages), a few GB of free memory. ffmpeg is installed automatically.

## By hand
    python scripts/bt.py setup
    python scripts/bt.py preview examples/goiania.json
    python scripts/bt.py render examples/goiania.json

## Status
Built and tested on Linux with Python 3.12. Not yet tested on Windows or macOS, or inside other agents.

## Credits
Voice: Kokoro (Apache-2.0). Fonts: Patrick Hand, Crimson Text (SIL OFL). Map: Natural Earth via world-atlas.
