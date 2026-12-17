---
name: bass-guitar-to-tabs
description: Transcribe a bass guitar line, groove, riff or solo from a recording or video into four-, five- or six-string bass tabs. Find the tuning and fingering, mark ghost notes, slides and legato, and make a printable PDF, MIDI or slow listen-and-repeat MP3.
license: MIT
---

# Bass guitar to tabs

Follow the requested recording and use the player's language. Preserve the groove, including rests and short muted notes. For a practice track from an earlier transcription, keep the reviewed fingering, timing and phrase order.

Work in a fresh private directory outside the skill. Set `SKILL` to the absolute folder containing this file. Use uv for the Python scripts and FFmpeg for audio conversion. For a bundled exercise or reviewed tabs, skip to [Render and check](#render-and-check).

## Listen for the bass

Prefer local audio. For a link, verify the performer, version and duration. If the host can capture computer audio, record only the intended playback at normal speed with a few seconds on either side. Preserve volume and mute settings, skip ads and stop after the excerpt. If the sound is unavailable, ask for a clip.

Set `SOURCE` to the local file and `START` and `LENGTH` in seconds. Use zero for `START` on an already trimmed clip.

```sh
ffmpeg -nostdin -n -ss "$START" -i "$SOURCE" -t "$LENGTH" -map 0:a:0 -ac 1 -ar 16000 -c:a pcm_s16le clip.wav
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/peaks.py" clip.wav > peaks.tsv
```

[peaks.py](scripts/peaks.py) reports frequencies from 19 to 1200 Hz in overlapping 250 ms windows every 50 ms. Add the clip offset to get source timestamps. Use the original audio to locate attacks and releases. Short notes can blend in the frequency view.

- Listen across several bars to establish the pulse. Compare the sustained part of each note with its attack. A kick drum can mask the bass or suggest a false low note.
- Check the octave by matching several harmonics. For example, a peak near 82 Hz can be the second harmonic of open E1 at 41 Hz. A low B0 near 31 Hz can be clearer at 62 and 93 Hz.
- Keep pickups, syncopation and differences between repeated bars. Mark a dead note only when a separate muted string attack is audible. Save gaps for silence. Split at musical boundaries after the strings stop ringing.

## Pick the strings

Default to four strings in standard tuning unless the user, the video or the pitches suggest another setup. Count string 1 from the highest string. The renderer takes open pitches from low to high.

| Setup | Open strings | Sounding MIDI pitches |
| --- | --- | --- |
| Standard four | E1 A1 D2 G2 | 28 33 38 43 |
| Drop D | D1 A1 D2 G2 | 26 33 38 43 |
| Five with low B | B0 E1 A1 D2 G2 | 23 28 33 38 43 |
| Six with high C | B0 E1 A1 D2 G2 C3 | 23 28 33 38 43 48 |

Subtract the open pitch from each concert pitch to find candidate frets. Check the visible hand, reach and string changes across the phrase. Prefer a shift over an uncomfortable low-fret stretch. Keep slides and legato on one string. Notes below E1 can indicate a lower tuning or an extra string. State the assumed tuning and mark any octave substitutions.

## Write the tab

Use [groove.txt](examples/groove.txt) as a template. Each row has start seconds, end seconds, string number, fret expression and optional movement duration in seconds. Sort by start time. Separate phrases with a blank line. Simultaneous notes use different strings and the same start time.

| Expression | Performance |
| --- | --- |
| `0`, `5` | Open string or fifth fret |
| `x` | Muted hit, up to 0.30 seconds |
| `h5`, `p2` | Hammer on or pull off from the preceding note on that string |
| `3/5 0.20`, `5\3 0.20` | Slide up or down over 0.20 seconds |
| `7b8 0.25`, `8r7 0.25` | Bend fret 7 up one semitone or release that bend in 0.25 seconds |

Write movements as one attack followed by a held target. A bend followed by a release uses two attacks in playback. Describe slap, pop, harmonics or fretless nuances separately if the notation simplifies them.

## Render and check

Run the four-string example below or substitute the reviewed file and measured tempo. For the [five-string exercise](examples/low-b.txt), replace the file and add `--tuning B0 E1 A1 D2 G2`. For other tunings spell accidentals with sharps. Use a new folder for each run.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/render.py" "$SKILL/examples/groove.txt" --source-bpm 120 --bpm 60 --out take-01
cd take-01
ffmpeg -nostdin -n -i repeat.wav -f ffmetadata -i chapters.txt -map_metadata 1 -map_chapters 1 -c:a libmp3lame -b:a 128k repeat.mp3
ffmpeg -nostdin -n -i demo.wav -c:a libmp3lame -b:a 128k demo.mp3
```

[render.py](scripts/render.py) writes tabs.pdf, performance.mid, practice.mid and two WAV files. Each pitched string uses its own MIDI channel with a 12-semitone bend range. Muted hits use a short noise in the audio and a quiet percussion hit in MIDI. The demo retains recorded timing. Practice scales all intervals together. Each repeat chapter has room to play back the full phrase plus at least two extra beats.

Check the lowest note, octave jumps, repeated attacks, syncopation, slide targets and final release against the source. Inspect the PDF and listen to the response gaps. Share the requested files with the setup, tempo, source interval, technique key and any uncertain passages. Label synthesized audio clearly.
