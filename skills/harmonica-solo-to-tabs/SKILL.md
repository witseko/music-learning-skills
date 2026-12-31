---
name: harmonica-solo-to-tabs
description: Identify the likely diatonic harmonica key and position from a recording or video, transcribe a solo into timestamped hole tabs with bends, overblows, adjacent double stops, tongue slaps and split octaves, and make printable PDF tabs, MIDI or a slow listen-and-repeat MP3 with space to play each phrase back.
license: MIT
---

# Harmonica solo to tabs

Work in the user's language. Answer a key question directly. For a transcription, follow the specific recording, preserve its pitch and split the melody at breaths. For a follow-up practice track, reuse the reviewed tabs and phrase order.

Work in a fresh private directory outside the skill. Set `SKILL` to the absolute folder containing this file. Use uv for the Python scripts and FFmpeg for audio conversion. For a bundled exercise or reviewed tabs, skip to [Write and render](#write-and-render).

## Listen and measure

Use a local file when available. For a video, verify the performer, version and duration. If the host supports computer audio capture, record only the intended playback at normal speed. Preserve volume and mute settings, skip ads and stop playback after the excerpt. If the audio is inaccessible, request a clip.

Listen a few seconds either side of the requested section. Set `SOURCE` to the local file and `START` and `LENGTH` in seconds. Use zero for `START` on an already trimmed clip.

```sh
ffmpeg -nostdin -n -ss "$START" -i "$SOURCE" -t "$LENGTH" -map 0:a:0 -ac 1 -ar 16000 -c:a pcm_s16le clip.wav
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/peaks.py" clip.wav > peaks.tsv
```

[peaks.py](scripts/peaks.py) reports partials every 50 ms, relative to the clip. Add the source offset to get video times. Track a fundamental and its moving harmonics together. The loudest peak can be an octave or a fifth above the melody. Compare against the bass, guitar and vocal. Listen slowly to repeated notes and distinguish fresh attacks from echoes.

## Choose a harmonica

Determine the song tonic from the harmony and phrase endings. Measure tempo from several beats. Compare at least two plausible keys for the instrument. Positions 1, 2, 3, 4 and 5 put the tonic 0, 7, 2, 9 and 4 semitones above the harmonica key, modulo 12. Check the actual octave, available bends and breath changes. A minor song can fit several positions.

For a standard ten-hole Richter harmonica use these semitone offsets from blow 1. The bottom note runs from G3 through F#4. Use [tabs.py](scripts/tabs.py) for the exact accepted key spellings.

| Hole | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Blow (+) | 0 | 4 | 7 | 12 | 16 | 19 | 24 | 28 | 31 | 36 |
| Draw (-) | 2 | 7 | 11 | 14 | 17 | 21 | 23 | 26 | 29 | 33 |
| Draw bend limit | 1 | 2 | 3 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| Blow bend limit | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 2 |

Prefer a layout that reproduces the direction of slides and repeated figures. Separate a playable recommendation from a confirmed instrument ID. On holes 1 through 6, an overblow sounds one semitone above the draw note. Check the surrounding phrase before choosing an overblow when a natural reed gives the same pitch. For alternate tuning, overdraws, chromatic harmonica or unsupported chords, explain the mismatch and give concert notes or a clearly labeled adaptation.

## Check the attack and the held sound

Review each attack in two passes, especially repeated notes. Loop it at half speed with pitch preserved. The 100 ms analysis window in peaks.py can hide a short tongue slap.

1. Listen past the attack. For each plausible octave, check both holes against the table. On a C harp, draw 1 and 4 give D4 and D5. Listen for the lower reed continuing under the upper one, with matching breath changes and a shared cutoff. Compare nearby single notes. A strong second harmonic alone cannot prove two reeds. Check for bass accompaniment too.
2. Listen to the start. A tongue slap opens with a brief chord. The tongue then blocks the extra holes while the target keeps sounding. Check for neighboring reed pitches that disappear early. A sharp accent alone is weak evidence. A clean octave can start without a slap.

Keep both holes when the player confirms an octave. If the recording is ambiguous, give the best reading and the alternative at that timestamp. Do not silently drop the lower hole.

For an adjacent double stop, check that two neighboring reeds can sound in the same breath direction. Listen for both pitches moving and ending together. If the second reed enters later, split the line where it joins.

| Tab | Attack | Held sound |
| --- | --- | --- |
| `-4` | Clean | Draw 4 |
| `-4!` | Tongue slap | Draw 4 |
| `-1:4` | Clean | Draw 1 and 4 together, block 2 and 3 |
| `-1:4!` | Tongue slap | Draw 1 and 4 together, block 2 and 3 |
| `+6o` | Overblow | Hole 6, F5 on a G harp |
| `-67` | Double stop | Draw 6 and 7 together |
| `+910` | Double stop | Blow 9 and 10 together |

## Write and render

Write a local copy of [echo.txt](examples/echo.txt) with one attack per line. Use source seconds for start and end, a signed hole and optional bend release duration in seconds. Each apostrophe lowers the pitch one semitone. A positive duration releases the bend to the natural reed pitch within the same breath. Omit it to hold the bend. Separate phrases by a blank line. Keep rests as gaps.

```text
0.00 1.00 -3'' 0.65
1.00 1.50 -4
1.50 2.50 +5
```

Use one line for the entire attack, including the slap. See [the comparison exercise](examples/slaps.txt). The colon joins two same-breath holes exactly 12 semitones apart, including wider splits such as `-3:7`. Append `!` for a slap. Use bends only on plain single notes. If a slapped note also bends, mark the slap in the written explanation and retain the bend in playback. MIDI and audio approximate the slap with a quieter opening chord lasting up to 45 ms at source tempo.

Use lowercase `o` for `+1o` through `+6o`. For adjacent holes, write one breath sign and both numbers in ascending order without a separator. Keep `+10` for hole 10 alone. Overblows and double stops take no bend, release or slap. See the [G harmonica exercise](examples/overblows.txt) for both techniques.

For the bundled exercise run the following. For other music replace the file, harmonica key and estimated source tempo. Set the practice tempo to 60 BPM unless requested otherwise. Use a new output directory.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/render.py" "$SKILL/examples/echo.txt" --key A --source-bpm 90 --bpm 60 --out take-01
cd take-01
ffmpeg -nostdin -n -i repeat.wav -f ffmetadata -i chapters.txt -map_metadata 1 -map_chapters 1 -c:a libmp3lame -b:a 128k repeat.mp3
ffmpeg -nostdin -n -i demo.wav -c:a libmp3lame -b:a 128k demo.mp3
```

[render.py](scripts/render.py) writes tabs.pdf, performance.mid, practice.mid and two WAV files. The demo retains original timing. The slow track stretches all intervals by the same ratio, including any rubato. It rounds each phrase up to whole beats, adds one beat, then leaves an equally long slot to repeat it. Every phrase has an MP3 chapter, including the last. The MIDI bend range is three semitones. Use the audio if a player ignores pitch range messages.

Review the first, hardest and last phrases against the source. Inspect PDF pages, check pitch and release timing, and verify silence after every example. Share only requested outputs. State the source interval, tempo, tab symbols, uncertain passages and any simplifications. Label synthesized audio clearly.
