"""Parse guitar tabs in concert time using physical string and fret limits."""

from dataclasses import dataclass
from pathlib import Path
import re

PITCHES = "C C# D D# E F F# G G# A A# B".split()
STANDARD = "E2 A2 D3 G3 B3 E4".split()


def name(pitch: int) -> str:
    return PITCHES[pitch % 12] + str(pitch // 12 - 1)


def tuning(values: list[str], capo: int) -> dict[int, int]:
    """Convert six open pitches from low to high into numbered string pitches."""
    if len(values) != 6 or not 0 <= capo <= 12:
        raise ValueError("Specify six pitches and a capo from 0 to 12")
    strings = {}
    for number, value in enumerate(reversed(values), 1):
        if not re.fullmatch(r"[A-G]#?[1-5]", value):
            raise ValueError(f"Use pitch and octave such as F#2, got {value!r}")
        pitch = 12 * (int(value[-1]) + 1) + PITCHES.index(value[:-1])
        if not 28 <= pitch <= 76:
            raise ValueError("Open string outside E1 to E5")
        strings[number] = pitch + capo
    return strings


@dataclass(frozen=True)
class Note:
    """One attack, including the target pitch of a continuous change."""

    start: float
    end: float
    string: int
    tab: str
    pitch: int
    change: int
    travel: float

    @property
    def final(self) -> int:
        return self.pitch + self.change


def frets(tab: str, capo: int) -> tuple[int, int]:
    """Interpret a release as starting bent above the destination fret."""
    match = re.fullmatch(r"([hp]?)([0-9]{1,2})(?:([br/\\])([0-9]{1,2}))?", tab)
    if not match:
        raise ValueError(f"Invalid tab {tab!r}")
    legato, first, move, last = match.groups()
    start = int(first)
    end = int(last or first)
    if max(start, end) + capo > 24 or (legato and move):
        raise ValueError(f"Check fret or combined technique in {tab}")
    delta = end - start
    if move and not 1 <= abs(delta) <= 12:
        raise ValueError(f"Use movement of 1 to 12 semitones in {tab}")
    if move in ("b", "r") and (min(start, end) == 0 or abs(delta) > 4):
        raise ValueError(f"Check bend range in {tab}")
    if move and (move in ("b", "/")) != (delta > 0):
        raise ValueError(f"Check direction in {tab}")
    return start, end


def parse(line: str, strings: dict[int, int], capo: int) -> Note:
    """Validate one source interval and derive its expected concert pitch."""
    begin, stop, number, tab, *rest = line.split()
    string = int(number)
    if string not in strings or len(rest) > 1:
        raise ValueError(f"Check string and columns in {line!r}")
    start, end = float(begin), float(stop)
    if not (0 <= start < end <= 86400 and 0.015 <= end - start <= 30):
        raise ValueError(f"Check times in {line!r}")
    first, last = frets(tab, capo)
    travel = float(rest[0]) if rest else 0
    if not 0 <= travel <= end - start + 1e-8 or bool(travel) != (first != last):
        raise ValueError(
            f"Provide movement time only for a bend, release or slide in {line!r}"
        )
    return Note(start, end, string, tab, strings[string] + first, last - first, travel)


def check_string(note: Note, previous: Note | None) -> None:
    """Prevent same-string overlap and impossible hammer-ons or pull-offs."""
    if previous and note.start < previous.end:
        raise ValueError(f"Overlapping notes on string {note.string}")
    if note.tab[0] not in "hp":
        return
    if previous is None or note.start - previous.end > 0.05:
        raise ValueError("Legato needs a preceding note on the same string")
    difference = note.pitch - previous.final
    if difference == 0 or (note.tab[0] == "h") != (difference > 0):
        raise ValueError(f"Check legato direction in {note.tab}")


def read(path: Path, strings: dict[int, int], capo: int) -> list[list[Note]]:
    """Allow overlapping strings inside a phrase and separate phrases at blank lines."""
    if not path.is_file() or path.stat().st_size > 100_000:
        raise ValueError("Expected a local tab file up to 100 KB")
    phrases = []
    active = {}
    latest = 0.0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            active.clear()
            continue
        note = parse(line, strings, capo)
        if not active:
            if note.start < latest:
                raise ValueError("End all sounding notes before a phrase break")
            phrases.append([])
        elif note.start < phrases[-1][-1].start:
            raise ValueError("Sort attacks by start time")
        check_string(note, active.get(note.string))
        active[note.string] = note
        phrases[-1].append(note)
        latest = max(latest, note.end)
    if not phrases or len(phrases) > 200 or latest - phrases[0][0].start > 600:
        raise ValueError("Provide 1 to 200 phrases spanning up to ten minutes")
    return phrases
