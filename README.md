# Born This Time

An AI agent skill for creating narrated, illustrated 2D animated vertical videos about real incidents from a single sentence.

## Download the skill

[Download Born This Time Skill ZIP](born-this-time-skill.zip)

Extract the ZIP and install the `born-this-time` skill folder in your supported AI agent.

## Use it
1. Unzip.
2. **Claude Code:** move the `born-this-time` folder to `~/.claude/skills/`, then ask: *create a video on the Chernobyl disaster*.
3. **Codex, Antigravity, Cursor or any other agent** that can run terminal commands: put the folder in your project and say:
   *Read born-this-time/SKILL.md and create a video on the Chernobyl disaster.*

## Needs
Python 3.10-3.13, internet for the first setup (about 340 MB voice model plus packages), a few GB of free memory. ffmpeg is installed automatically.

## Example videos

### Bhopal Gas Tragedy

An example of the earlier prototype.

[Watch Bhopal Gas Tragedy Video](videos/bhopal_born_this_time.mp4)

### Goiânia Accident

An example created using the current skill.

[Watch Goiânia Accident Video](videos/goiania-accident.mp4)

## Source code

The extracted skill source, scripts, references, assets and example story are available in the [born-this-time](born-this-time/) directory.

## Credits
Voice: Kokoro (Apache-2.0). Fonts: Patrick Hand, Crimson Text (SIL OFL). Map: Natural Earth via world-atlas.


## Repository structure

- `born-this-time-skill.zip` - Downloadable skill package.
- `born-this-time/` - Extracted skill source.
- `videos/` - Example output videos.
