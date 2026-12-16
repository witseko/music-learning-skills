"""Engrave a two-hand practice MIDI as a rhythmic piano reduction for LilyPond."""

import argparse
from collections import defaultdict
from pathlib import Path

import mido

SHARPS = "c cis d dis e f fis g gis a ais b".split()
FLATS = "c des d ees e f ges g aes a bes b".split()
LENGTHS = {16: "1", 12: "2.", 8: "2", 6: "4.", 4: "4", 3: "8.", 2: "8", 1: "16"}


def quoted(text: str) -> str:
    """Keep title and marker text inside literal LilyPond strings."""
    clean = " ".join(text.split())[:120]
    escaped = clean.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def pitch_name(pitch: int, names: list[str]) -> str:
    octave = pitch // 12 - 4
    return names[pitch % 12] + "'" * octave + "," * (-octave)


def hand(track: mido.MidiTrack, division: int) -> dict:
    """Group each simultaneous chord, retaining its longest key duration."""
    active = {}
    groups = defaultdict(list)
    tick = 0
    for event in track:
        tick += event.time
        if event.type not in ("note_on", "note_off"):
            continue
        step = round(tick * 4 / division)
        if event.type == "note_on" and event.velocity:
            if abs(step - tick * 4 / division) > 0.05 or event.note in active:
                raise ValueError(
                    "Use a quantized practice file without overlapping keys"
                )
            active[event.note] = step
        else:
            start = active.pop(event.note)
            groups[start].append((event.note, max(step, start + 1)))
    if active:
        raise ValueError("Missing key releases")
    return groups


def lengths(start: int, stop: int) -> list[str]:
    """Split syncopations at beat boundaries and join their fragments with ties."""
    result = []
    while start < stop:
        room = stop - start
        if start % 4:
            room = min(room, 4 - start % 4)
        width = next(size for size in LENGTHS if size <= room)
        result.append(LENGTHS[width])
        start += width
    return result


def segment(notes: list, start: int, stop: int, names: list[str]) -> str:
    """Write one voice with an explicit rest after an early release."""
    if not notes:
        return " ".join("r" + d for d in lengths(start, stop))
    pitches = [pitch_name(p, names) for p, _ in sorted(notes)]
    chord = pitches[0] if len(pitches) == 1 else "<" + " ".join(pitches) + ">"
    end = min(stop, max(release for _, release in notes))
    if stop - start <= 4 and stop - end <= 2:
        end = stop
    sounds = " ~ ".join(chord + d for d in lengths(start, end))
    rests = ["r" + d for d in lengths(end, stop)]
    return " ".join([sounds, *rests])


def bar(
    groups: dict, start: int, width: int, names: list[str], high: list[bool]
) -> tuple[str, list[int]]:
    """Reduce a measure to one rhythmic voice per hand."""
    attacks = [i for i in range(start, start + width) if i in groups]
    if not attacks:
        return f"R1*{width}/16", []
    pitches = [p for i in attacks for p, _ in groups[i]]
    points = sorted(set([start, *attacks, start + width]))
    music = []
    for a, b in zip(points, points[1:]):
        notes = [(p, end - start) for p, end in groups.get(a, [])]
        flag = high[a]
        if flag != (a > 0 and high[a - 1]):
            music.append(f"\\ottava #{int(flag)}")
        music.append(segment(notes, a - start, b - start, names))
    return " ".join(music), pitches


def conductor(song: mido.MidiFile) -> tuple:
    """Read the fixed tempo, key, time signatures and section markers."""
    tick = 0
    key = "C"
    tempo = 120
    meters = {0: (4, 4)}
    marks = {}
    for event in song.tracks[0]:
        tick += event.time
        step = round(tick * 4 / song.ticks_per_beat)
        if tick and event.type in ("key_signature", "set_tempo"):
            raise ValueError("Use a single key and tempo for the practice score")
        if event.type == "time_signature":
            meters[step] = (event.numerator, event.denominator)
        elif event.type == "key_signature":
            key = event.key
        elif event.type == "set_tempo":
            tempo = round(mido.tempo2bpm(event.tempo))
        elif event.type == "marker":
            marks[step] = quoted(event.text)
    return key, tempo, meters, marks


def octaves(groups: dict, limit: int) -> list[bool]:
    """Keep octave brackets over a run, stopping before a return to the middle."""
    flags = [False] * limit
    high = False
    for step in range(limit):
        keys = [p for p, _ in groups.get(step, [])]
        if keys:
            high = min(keys) >= 72 and (max(keys) >= 87 or high)
        flags[step] = high
    return flags


def staff(groups: dict, info: tuple, limit: int, upper: bool) -> str:
    """Choose clefs and octave signs per bar to reduce ledger lines."""
    key, tempo, meters, marks = info
    tonic = key.rstrip("m")
    names = FLATS if "b" in key or key in ("F", "Dm", "Gm", "Cm", "Fm") else SHARPS
    root = tonic[0].lower() + tonic[1:].replace("b", "es").replace("#", "is")
    mode = "minor" if key.endswith("m") else "major"
    lines = [f"\\key {root} \\{mode}"]
    if upper:
        lines.append(f"\\tempo 4 = {tempo}")
    high = octaves(groups, limit)
    position = 0
    clef = ""
    width = 16
    while position < limit:
        if position in meters:
            beats, unit = meters[position]
            width = beats * 16 // unit
            if width < 1 or width * unit != beats * 16:
                raise ValueError("Meter needs a finer division")
            lines.append(f"\\time {beats}/{unit}")
        if upper and position in marks:
            lines.append(f"\\mark \\markup \\box \\small {marks[position]}")
        music, pitches = bar(groups, position, width, names, high)
        new_clef = "treble" if upper or min(pitches, default=40) >= 59 else "bass"
        if new_clef != clef:
            lines.append("\\clef " + new_clef)
            clef = new_clef
        lines.append(music + " |")
        position += width
    return "\n".join(lines) + '\n\\bar "|."'


def main() -> None:
    """Write a fresh LilyPond file without executing input as notation code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("midi", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--credit", default="")
    args = parser.parse_args()
    if not args.midi.is_file() or args.midi.stat().st_size > 4_000_000:
        parser.error("Expected a small local practice MIDI")
    song = mido.MidiFile(args.midi)
    if song.type != 1 or len(song.tracks) != 3 or song.ticks_per_beat <= 0:
        parser.error("Expected conductor, right hand and left hand tracks")
    hands = [hand(track, song.ticks_per_beat) for track in song.tracks[1:]]
    if not any(hands):
        parser.error("No piano notes found")
    limit = max(
        stop for groups in hands for notes in groups.values() for _, stop in notes
    )
    if limit > 40000:
        parser.error("Split long pieces into sections")
    info = conductor(song)
    staves = [
        staff(groups, info, limit, index == 0) for index, groups in enumerate(hands)
    ]
    with args.out.open("x", encoding="utf-8") as target:
        target.write(r"""\version "2.24.0"
#(set-global-staff-size 17)
\paper {
  #(set-paper-size "a4")
  top-margin = 13\mm
  left-margin = 15\mm
  right-margin = 15\mm
  bottom-margin = 14\mm
  ragged-last-bottom = ##f
  system-system-spacing.minimum-distance = #15
  markup-system-spacing.padding = #5
}
\header {
  tagline = ##f
  subtitle = "Piano practice score"
""")
        target.write(
            "  title = "
            + quoted(args.title)
            + "\n  composer = "
            + quoted(args.credit)
            + "\n}\n"
        )
        target.write("\\score { \\new PianoStaff <<\n")
        for music in staves:
            target.write("\\new Staff {\n" + music + "\n}\n")
        target.write(">> \\layout { indent = 0 } }\n")


if __name__ == "__main__":
    main()
