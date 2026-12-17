---
name: guitar-solo-to-tabs
description: Transcribe a guitar solo, riff or short lead part from audio or video into six-string guitar tabs. Estimate tuning, capo and fret positions, mark bends, slides and legato, and make a printable PDF, MIDI or slow listen-and-repeat MP3.
license: MIT
---

# Guitar solo to tabs

Use the requested performance and the user's language. For a follow-up practice track, reuse the reviewed fingering and phrase boundaries. Give a playable part for the requested guitar and label uncertain fingering or changes from the recording.

Work in a fresh private directory outside the skill. Set `SKILL` to the absolute folder containing this file. Use uv for the Python scripts and FFmpeg for audio conversion. For a bundled exercise or reviewed tabs, skip to [Render and check](#render-and-check).

## Hear the lead part

Prefer the supplied local media. For a link, verify the performer, version and duration. If the host can capture computer audio, record just the requested playback at normal speed with a few seconds on both sides. Keep the system volume and mute state, skip ads and stop playback at the end. Ask for the clip if the audio cannot be heard.

Set `SOURCE` to the local file and `START` and `LENGTH` in seconds. Use zero for `START` on an already trimmed clip.

```sh
ffmpeg -nostdin -n -ss "$START" -i "$SOURCE" -t "$LENGTH" -map 0:a:0 -ac 1 -ar 16000 -c:a pcm_s16le clip.wav
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/peaks.py" clip.wav > peaks.tsv
```

[peaks.py](scripts/peaks.py) reports spectral peaks every 50 ms from the start of the clip. Add the source offset for video timestamps. Listen slowly to attacks, slides and releases. Track fundamentals with their moving harmonics, especially under distortion. Distinguish the lead from rhythm guitar, bass and delay repeats. Measure tempo across several beats.

## Choose a fingering

- Check visible frets, open strings, harmonics and any capo before assuming a tuning. In standard tuning, strings 6 through 1 are E2 A2 D3 G3 B3 E4, MIDI 40 45 50 55 59 64. Use concert pitches, one octave below conventional guitar staff notation.
- For each note, subtract open pitch and capo from sounding MIDI pitch to find candidate frets. Look ahead across the phrase. Prefer small shifts, reachable stretches and a consistent string for slides or legato. Allow a string to ring only while it remains available.
- On a bend, specify both the fretted starting pitch and the target. For a release, identify the fret underneath the bend. Do not turn vibrato into repeated attacks.
- If the melody falls below the requested tuning, check for drop tuning and octave errors. State the assumed setup when several fingerings fit. Follow a user-specified instrument first and mark adaptations.

## Write the tab

Use [answer.txt](examples/answer.txt) as a worked example. Write one row per note in ascending start order. Columns are start seconds, end seconds, string number, fret expression and optional movement duration in seconds. Use a blank line between phrases. Stacked notes have equal start times on different strings. A phrase ends after its last release.

| Expression | How to play it |
| --- | --- |
| `0`, `7` | Open string or fret 7, counted from the capo |
| `h7`, `p5` | Hammer on to 7 or pull off to 5 from the previous note on that string |
| `8b10 0.4` | Bend fret 8 up to the pitch of fret 10 in 0.4 seconds, then hold |
| `10r8 0.3` | Start at fret 8 already bent to 10 and release in 0.3 seconds |
| `5/7 0.2`, `7\5 0.2` | Slide up or down over 0.2 seconds |

Keep notes on the same string separate. A bend followed by a release uses two rows. The audio and MIDI approximate the transition with two attacks. For harmonics, tapping, whammy bar effects or muted strokes, annotate the technique in the reply and explain any simplified pitch or rhythm.

## Render and check

Run the exercise below, or substitute the reviewed file and measured tempo. The defaults are standard tuning and no capo. For drop D use `--tuning D2 A2 D3 G3 B3 E4`. Spell accidentals with sharps. For a capo on fret two use `--capo 2`. Use a new output directory.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/render.py" "$SKILL/examples/answer.txt" --source-bpm 90 --bpm 60 --out take-01
cd take-01
ffmpeg -nostdin -n -i repeat.wav -f ffmetadata -i chapters.txt -map_metadata 1 -map_chapters 1 -c:a libmp3lame -b:a 128k repeat.mp3
ffmpeg -nostdin -n -i demo.wav -c:a libmp3lame -b:a 128k demo.mp3
```

[render.py](scripts/render.py) produces tabs.pdf, performance.mid, practice.mid and two WAV files. Each MIDI string has its own channel and a 12-semitone bend range. Use audio if the MIDI player ignores that setting. The demo preserves recorded intervals. Practice scales them together, including rubato. The repeat track rounds a phrase up to whole beats, adds one beat and leaves the same length of silence for the response. MP3 chapters match PDF phrases.

Inspect the printed pages and listen to the opening, fast transitions, double stops and ending. Verify the pitch of slides and bends, the repeat gaps and the final release. Deliver the requested files with the tuning, capo, tempo, source interval and any uncertainties. Identify synthesized audio clearly.
