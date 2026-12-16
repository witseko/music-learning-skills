"""Produce two MIDI arrangements and two listening tracks from reviewed tabs."""

import argparse
from math import ceil
from pathlib import Path
import wave

import mido
import numpy as np

from chart import chart
from tabs import ROOTS, Note, read

RATE = 32000
PPQ = 960


def bend(note: Note, seconds: np.ndarray) -> np.ndarray:
    """Return semitones below the natural pitch of a reed."""
    if not note.release:
        return np.full_like(seconds, float(note.depth))
    progress = np.clip(seconds / note.release, 0, 1)
    return note.depth * (1 + np.cos(np.pi * progress)) / 2


def midi(phrases: list[list[Note]], source: float, bpm: float, path: Path) -> None:
    """Retain relative phrasing and use a three-semitone MIDI bend range."""
    song = mido.MidiFile(type=0, ticks_per_beat=PPQ)
    track = song.add_track("Diatonic harmonica")
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    track.append(mido.Message("program_change", program=22))
    for control, value in [(101, 0), (100, 0), (6, 3), (38, 0), (101, 127), (100, 127)]:
        track.append(mido.Message("control_change", control=control, value=value))
    origin = phrases[0][0].start
    previous = 0

    def send(time: float, event: mido.Message | mido.MetaMessage) -> None:
        """Convert absolute recording time to delta ticks."""
        nonlocal previous
        tick = round((time - origin) * PPQ * source / 60)
        track.append(event.copy(time=tick - previous))
        previous = tick

    for index, phrase in enumerate(phrases, 1):
        send(phrase[0].start, mido.MetaMessage("marker", text=f"Phrase {index:02}"))
        for note in phrase:
            times = np.linspace(0, note.release, 1 + ceil(note.release * 50))
            values = np.rint(-bend(note, times) * 8192 / 3).astype(int)
            send(note.start, mido.Message("pitchwheel", pitch=int(values[0])))
            send(note.start, mido.Message("note_on", note=note.pitch, velocity=78))
            for time, value in zip(times[1:], values[1:], strict=True):
                send(note.start + time, mido.Message("pitchwheel", pitch=int(value)))
            send(note.end, mido.Message("note_off", note=note.pitch, velocity=0))
            send(note.end, mido.Message("pitchwheel", pitch=0))
    with path.open("xb") as stream:
        song.save(file=stream)


def sound(note: Note, length: int, scale: float) -> np.ndarray:
    """Synthesize the reed with continuous bends and a soft attack and release."""
    clock = np.arange(length) / RATE
    pitch = note.pitch - bend(note, clock / scale)
    frequency = 440 * 2 ** ((pitch - 69) / 12)
    phase = np.cumsum(frequency) * 2 * np.pi / RATE
    tone = (
        np.sin(phase)
        + 0.35 * np.sin(2 * phase)
        + 0.46 * np.sin(3 * phase)
        + 0.09 * np.sin(4 * phase)
    )
    envelope = np.clip(np.minimum(clock / 0.018, (length / RATE - clock) / 0.032), 0, 1)
    return tone * envelope * 12500 * 2 ** (-max(0, note.pitch - 70) / 18)


def audio(
    phrases: list[list[Note]], source: float, bpm: float, out: Path, repeat: bool
) -> None:
    """Stream signed PCM and leave a full phrase plus breathing room to play back."""
    scale = source / bpm
    beat = 60 / bpm
    elapsed = 0
    metadata = [";FFMETADATA1", "title=Listen and repeat"]
    filename = "repeat.wav" if repeat else "demo.wav"
    with (out / filename).open("xb") as stream, wave.open(stream, "wb") as target:
        target.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for index, phrase in enumerate(phrases, 1):
            start = phrase[0].start
            duration = (phrase[-1].end - start) * scale
            if repeat:
                length = 2 * (ceil(duration / beat) + 1) * beat
            elif index < len(phrases):
                length = phrases[index][0].start - start
            else:
                length = duration + 0.2
            chunk = np.zeros(round(length * RATE), dtype="<i2")
            for note in phrase:
                first = round((note.start - start) * scale * RATE)
                last = round((note.end - start) * scale * RATE)
                chunk[first:last] = sound(note, last - first, scale)
            target.writeframes(chunk.tobytes())
            finish = elapsed + len(chunk)
            metadata.extend(
                [
                    "[CHAPTER]",
                    f"TIMEBASE=1/{RATE}",
                    f"START={elapsed}",
                    f"END={finish}",
                    f"title=Phrase {index:02}",
                ]
            )
            elapsed = finish
    if repeat:
        with (out / "chapters.txt").open("x") as file:
            file.write("\n".join(metadata) + "\n")


def main() -> None:
    """Validate local inputs and create a fresh output folder."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabs", type=Path)
    parser.add_argument("--key", choices=ROOTS, required=True)
    parser.add_argument("--source-bpm", type=float, required=True)
    parser.add_argument("--bpm", type=float, default=60)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not all(30 <= tempo <= 240 for tempo in (args.source_bpm, args.bpm)):
        parser.error("Choose tempos from 30 to 240 BPM")
    phrases = read(args.tabs, args.key)
    for phrase in phrases:
        if (phrase[-1].end - phrase[0].start) * max(1, args.source_bpm / args.bpm) > 60:
            parser.error("Split long phrases at breaths, up to 60 seconds each")
    args.out.mkdir()
    chart(phrases, args.key, args.out / "tabs.pdf")
    midi(phrases, args.source_bpm, args.source_bpm, args.out / "performance.mid")
    midi(phrases, args.source_bpm, args.bpm, args.out / "practice.mid")
    audio(phrases, args.source_bpm, args.source_bpm, args.out, False)
    audio(phrases, args.source_bpm, args.bpm, args.out, True)


if __name__ == "__main__":
    main()
