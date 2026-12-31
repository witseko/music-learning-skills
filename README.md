# Music Learning Skills

Turn a recording into music you can practice with Codex or Claude Code.

| I want to learn | What I get |
| --- | --- |
| [A&nbsp;bass&nbsp;line](skills/bass-guitar-to-tabs/SKILL.md) | Four-, five- or six-string tabs with slides and muted notes, MIDI, and a slow MP3 with pauses |
| [A&nbsp;guitar&nbsp;solo](skills/guitar-solo-to-tabs/SKILL.md) | Six-string tabs with bends and slides, MIDI, and a slow MP3 with time to play along |
| [A&nbsp;harmonica&nbsp;solo](skills/harmonica-solo-to-tabs/SKILL.md) | A suggested harmonica key, tabs with bends, overblows, adjacent double stops, octaves and tongue slaps, and an MP3 that pauses so I can play each phrase back |
| [A&nbsp;piano&nbsp;piece](skills/piano-performance-to-midi/SKILL.md) | Separate left and right hand MIDI tracks, a slow version, and optional sheet music |

## Install

Install [Node.js](https://nodejs.org/) for the installer and [uv](https://docs.astral.sh/uv/getting-started/installation/) for the Python scripts. Run this in a terminal and pick your skill and your app when prompted.

```sh
npx skills add witseko/music-learning-skills
```

Open a new chat. Attach a recording or paste a video link with the start and end times. If the agent cannot hear the video, attach the clip instead.

## Try it

**Bass guitar**

> Use $bass-guitar-to-tabs for the first verse. I play a four-string bass in standard tuning. Show the muted notes and give me a 60 BPM MP3 with pauses to repeat each phrase.

**Guitar**

> Use $guitar-solo-to-tabs for the first 30 seconds. Show me where to play it in standard tuning. Make a slow MP3 and leave time for me to repeat each phrase.

**Harmonica**

> Use $harmonica-solo-to-tabs for 2:30 to 3:30. Which harmonica do I need? Give me printable tabs and a 60 BPM MP3 with a pause after each phrase.

**Piano**

> Use $piano-performance-to-midi on this recording. Make one MIDI at the original tempo and another at 60 BPM so I can practice each hand separately.

**No recording handy?** Ask the agent to run the included example for any skill.

## What you need

Each skill includes its own Python dependency list and lockfile. On the first run, uv can download Python 3.12 and the packages for that skill. The example commands run in temporary environments.

- Use FFmpeg for audio conversion and MP3 export.
- Piano audio recognition needs a compatible local ONNX model. Only the transcription command installs ONNX Runtime and SciPy.
- Use LilyPond for piano sheet music and Poppler's `pdftoppm` to preview pages. All examples work without a model.

The scripts process files locally. Check your agent's privacy settings before attaching recordings. Listen for missed notes, especially in a full band mix.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)

[![Examples](https://github.com/witseko/music-learning-skills/actions/workflows/examples.yml/badge.svg)](https://github.com/witseko/music-learning-skills/actions/workflows/examples.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
