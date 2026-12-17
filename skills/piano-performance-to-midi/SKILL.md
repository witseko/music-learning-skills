---
name: piano-performance-to-midi
description: Transcribe piano audio or a video performance into two-hand MIDI with separate left and right tracks, a slow practice tempo and original timing. Turn quantized piano MIDI into printable sheet music with LilyPond.
license: MIT
---

# Piano performance to MIDI

Use the requested performance as the musical source. Preserve its structure, including an improvised passage or a quiet last note. Unless the user specifies otherwise, make a steady 60 BPM practice MIDI and a second MIDI that follows the performance.

Work in a fresh private directory. Set `SKILL` to the absolute folder containing this file. The uv commands use the skill's lockfile in temporary environments. Keep recordings, models and outputs outside the skill. For reviewed events, start at [Review and arrange](#review-and-arrange). For a PDF from an existing practice MIDI, go to [Sheet music](#sheet-music).

## Try the included exercise

Use the bundled [notes](examples/notes.tsv) and [beat map](examples/beats.txt) to make both MIDI files without a model or a recording.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/practice.py" "$SKILL/examples/notes.tsv" "$SKILL/examples/beats.txt" --key C --bpm 60 --out exercise
```

## Prepare the recording

- Prefer an accessible local audio or video file. For a link, verify the performer, duration and title. If the host supports recording computer output, capture only the intended playback at normal speed. Preserve the system volume and mute settings. Avoid ads, unrelated audio and autoplay. Pause at the end. If audio is inaccessible, request an upload or offer a clearly labeled arrangement from a supplied MIDI.
- For capture limits, use consecutive takes with 10 to 15 seconds of identical overlapping music. Save each completed take promptly in the temporary directory. The script aligns the second through seventh seconds of each later take against the previous take's last 30 seconds. Check every join by ear and against the expected duration. Repeated phrases can give a false match.
- Compare any reference MIDIs by track names, channels, instruments, tempo, opening notes, key and length. A band arrangement can help identify harmony. Avoid copying drums, doubling the melody with guitar parts or imposing another performance's timing.

Set `SOURCE` to the local recording. Convert each take to mono PCM audio.

```sh
ffmpeg -nostdin -n -i "$SOURCE" -map 0:a:0 -ac 1 -ar 16000 -c:a pcm_s16le take1.wav
```

Set `MODEL` to a trusted local copy of the Kong piano transcription model in ONNX format with embedded audio preprocessing. On a Mac with LumaKeys installed, check its app bundle for `Contents/Resources/transcribe/note_pedal_embedded.onnx`. The script expects a 160,000-sample waveform and the note and pedal outputs listed in [transcribe.py](scripts/transcribe.py). The [original weights](https://doi.org/10.5281/zenodo.4034264) are by Qiuqiang Kong et al. under CC BY 4.0. No weights are bundled. If the model is unavailable, use an accessible local transcription tool or start from a matching two-hand MIDI. Tell the user what source was used.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 --extra transcribe \
  python -B "$SKILL/scripts/transcribe.py" --model "$MODEL" --out notes.tsv take1.wav
```

Append any later WAV paths in playback order. Split pieces over 30 minutes into sections.

## Review and arrange

Inspect the tab-separated file. Each row has start and end seconds, MIDI pitch (middle C is 60), velocity, hand and model confidence. L and R are estimates. P with pitch zero is sustain pedal. Work on a copy called `reviewed.tsv`.

1. Listen to the opening, a dense passage, transitions and ending. Check low-confidence notes, octave doubles and dropped repeats against the audio. Compare the fundamental and its harmonics before removing a suspected duplicate. Check the hands in the video when visible, especially when the left hand moves above middle C.
2. Correct the pitch, timing and hand columns where needed. Keep rolled chords and intentional jumps. Remove spurious pedal changes and shorten long releases before repeated keys. Trim lead-in and trailing silence consistently across both hands and pedal.
3. Build `beats.txt` from the actual pulse, using repeated bass notes and phrase starts. Each line contains seconds and the cumulative number of quarter notes. The first beat is zero. Add anchors at tempo changes and every bar or half bar for flexible timing. Cover the last release. A third column sets the meter at a bar boundary, or use `-` to keep it. The remaining text is an optional rehearsal mark. Use Latin-1 for MIDI labels. Example for two bars with a slight slowdown:

```text
0.00 0 4/4 Intro
3.20 4 - Theme
6.64 8
```

Run [practice.py](scripts/practice.py) with the detected key and requested tempo. Omit the key if uncertain. The output directory must be new.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/practice.py" reviewed.tsv beats.txt --key Fm --bpm 60 --out take-01
```

- `practice.mid` aligns close chord attacks to sixteenths at a fixed tempo without automatic pedal. Check fast ornaments, swing and triplets against the recording. Use the performance file for rhythms the grid cannot represent accurately.
- `performance.mid` keeps expressive timing, velocities and estimated pedaling. Both use a conductor track followed by right and left piano tracks on channels 1 and 2.
- The script reads both files back and checks repeated keys, releases and pedal reset. Inspect every reported stretch over an octave or chord over five notes per hand. The times refer to each output's own timeline. Correct the review data and regenerate into a new directory. Compare pitches, note counts, tempo, silence and ending against the recording. A clean file can still have wrong notes.

## Sheet music

Set `MIDI` to the quantized practice file, such as `exercise/practice.mid` or `take-01/practice.mid`. Set `TITLE` and an optional `CREDIT`. [sheet.py](scripts/sheet.py) expects type 1 MIDI with a conductor, right hand and left hand in that order, one tempo, one key and attacks on a sixteenth grid. Check the track order before converting an external MIDI.

```sh
uv run --project "$SKILL" --locked --isolated --python 3.12 \
  python -B "$SKILL/scripts/sheet.py" "$MIDI" --title "$TITLE" --credit "${CREDIT:-}" --out score.ly
```

Review the generated notation before compiling it with [LilyPond](https://lilypond.org/download.html). Use a new basename on each pass. Preview the pages with Poppler's `pdftoppm`.

```sh
lilypond -o score score.ly
pdftoppm -scale-to 1200 -png score.pdf page
```

The A4 score reduces each hand to one rhythmic voice, simplifies rests and clips sustained notes at the next attack or bar line. Review ties, enharmonic spelling, clefs, octave signs, section marks and page turns. Correct the local notation if sustained voices or tuplets need explicit writing. Render and inspect every page. For a pitch check, compile a temporary copy with a MIDI block in place of the layout block and compare each hand's note-on pitches and quarter-beat positions to the practice file.

## Delivery

Keep files local unless the user requests publication. Link the requested files and state the tempo, approximation limits and useful loop points. If the user wants LumaKeys setup, check available library slots, import the practice file once and verify both hand controls. Keep the performance file local unless also requested in the library. Preserve existing pieces. Distinguish a file check from a successful app import.
