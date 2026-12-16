"""Render six strings on independent MIDI channels and synthesize practice audio."""

import argparse
from math import ceil
from pathlib import Path
import wave
import mido
import numpy as np
from tabs import STANDARD, Note, tuning, read
from chart import chart

RATE = 32000
PPQ = 960


def movement(note: Note, clock: np.ndarray) -> np.ndarray:
    """Model a continuous transition, then hold the target pitch."""
    if not note.change:
        return np.zeros_like(clock)
    fraction = np.clip(clock / note.travel, 0, 1)
    if "b" in note.tab or "r" in note.tab:
        fraction = (1 - np.cos(fraction * np.pi)) / 2
    return fraction * note.change


def string_track(
    notes: list[Note], channel: int, origin: float, source: float
) -> mido.MidiTrack:
    """Isolate pitch changes so that a held string stays in tune during a bend."""
    track = mido.MidiTrack()
    track.name = f"String {channel + 1}"
    track.append(mido.Message("program_change", channel=channel, program=25))
    for control, value in [
        (101, 0),
        (100, 0),
        (6, 12),
        (38, 0),
        (101, 127),
        (100, 127),
    ]:
        track.append(
            mido.Message(
                "control_change", channel=channel, control=control, value=value
            )
        )
    previous = 0

    def send(time: float, event: mido.Message) -> None:
        """Map concert time to the track's delta ticks."""
        nonlocal previous
        tick = round((time - origin) * PPQ * source / 60)
        track.append(event.copy(channel=channel, time=tick - previous))
        previous = tick

    for note in notes:
        velocity = 62 if note.tab[0] in "hp" else 88
        send(note.start, mido.Message("note_on", note=note.pitch, velocity=velocity))
        times = np.linspace(0, note.travel, 1 + ceil(note.travel * 80))[1:]
        values = np.rint(movement(note, times) * 8191 / 12).astype(int)
        for time, value in zip(times, values, strict=True):
            send(note.start + time, mido.Message("pitchwheel", pitch=int(value)))
        send(note.end, mido.Message("note_off", note=note.pitch, velocity=0))
        send(note.end, mido.Message("pitchwheel", pitch=0))
    return track


def midi(phrases: list[list[Note]], source: float, bpm: float, path: Path) -> None:
    """Use a conductor and one track per string."""
    song = mido.MidiFile(type=1, ticks_per_beat=PPQ)
    track = song.add_track("Guitar")
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    origin = phrases[0][0].start
    previous = 0
    for index, phrase in enumerate(phrases, 1):
        tick = round((phrase[0].start - origin) * PPQ * source / 60)
        track.append(
            mido.MetaMessage("marker", text=f"Phrase {index:02}", time=tick - previous)
        )
        previous = tick
    for string in range(1, 7):
        notes = [note for phrase in phrases for note in phrase if note.string == string]
        song.tracks.append(string_track(notes, string - 1, origin, source))
    with path.open("xb") as stream:
        song.save(file=stream)


def sound(note: Note, length: int, scale: float) -> np.ndarray:
    """Synthesize a pluck with a quieter attack on legato notes."""
    clock = np.arange(length) / RATE
    frequency = 440 * 2 ** ((note.pitch + movement(note, clock / scale) - 69) / 12)
    phase = 2 * np.pi * np.cumsum(frequency) / RATE
    tone = np.sin(phase)
    for partial in range(2, 7):
        tone += np.sin(phase * partial) * np.exp(-partial * clock) / partial
    attack = 0.018 if note.tab[0] in "hp" else 0.004
    envelope = np.clip(
        np.minimum(clock / attack, (length / RATE - clock) / 0.032), 0, 1
    )
    return tone * envelope * np.exp(-clock * 0.85 / scale)


def phrase_length(phrase: list[Note]) -> float:
    return max(note.end for note in phrase) - phrase[0].start


def mix(phrase: list[Note], scale: float, length: float) -> bytes:
    """Mix simultaneous attacks with headroom for chords."""
    samples = np.zeros(round(length * RATE))
    start = phrase[0].start
    for note in phrase:
        first = round((note.start - start) * scale * RATE)
        last = round((note.end - start) * scale * RATE)
        samples[first:last] += sound(note, last - first, scale)
    level = 23000 / max(2, np.max(np.abs(samples)))
    return (level * samples).astype("<i2").tobytes()


def audio(
    phrases: list[list[Note]], source: float, bpm: float, out: Path, repeat: bool
) -> None:
    """Leave a full response slot after each phrase, including the last."""
    scale = source / bpm
    beat = 60 / bpm
    elapsed = 0
    metadata = [";FFMETADATA1", "title=Guitar listen and repeat"]
    filename = "repeat.wav" if repeat else "demo.wav"
    with (out / filename).open("xb") as stream, wave.open(stream, "wb") as target:
        target.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for index, phrase in enumerate(phrases, 1):
            duration = phrase_length(phrase) * scale
            if repeat:
                length = 2 * (ceil(duration / beat) + 1) * beat
            elif index < len(phrases):
                length = phrases[index][0].start - phrase[0].start
            else:
                length = duration + 0.2
            target.writeframes(mix(phrase, scale, length))
            finish = target.tell()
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
    """Validate the tuning and reviewed notes before creating the destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tabs", type=Path)
    parser.add_argument("--tuning", nargs=6, default=STANDARD)
    parser.add_argument("--capo", type=int, default=0)
    parser.add_argument("--source-bpm", type=float, required=True)
    parser.add_argument("--bpm", type=float, default=60)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not all(30 <= tempo <= 240 for tempo in (args.source_bpm, args.bpm)):
        parser.error("Choose tempos from 30 to 240 BPM")
    strings = tuning(args.tuning, args.capo)
    phrases = read(args.tabs, strings, args.capo)
    for phrase in phrases:
        if phrase_length(phrase) * max(1, args.source_bpm / args.bpm) > 60:
            parser.error("Split long phrases into sections of up to 60 seconds")
    args.out.mkdir()
    chart(phrases, args.tuning, args.capo, args.out / "tabs.pdf")
    midi(phrases, args.source_bpm, args.source_bpm, args.out / "performance.mid")
    midi(phrases, args.source_bpm, args.bpm, args.out / "practice.mid")
    audio(phrases, args.source_bpm, args.source_bpm, args.out, False)
    audio(phrases, args.source_bpm, args.bpm, args.out, True)


if __name__ == "__main__":
    main()
