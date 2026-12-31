"""Read one melody in concert time using ten-hole standard Richter tabs."""

from dataclasses import dataclass
from pathlib import Path
import re

PITCHES = "C C# D D# E F F# G G# A A# B".split()
ROOTS = dict(zip("G Ab A Bb B C Db D Eb E F F#".split(), range(55, 67), strict=True))
OFFSETS = {
    "+": (0, 4, 7, 12, 16, 19, 24, 28, 31, 36),
    "-": (2, 7, 11, 14, 17, 21, 23, 26, 29, 33),
}
MAX_BEND = {"+": (0, 0, 0, 0, 0, 0, 0, 1, 1, 2), "-": (1, 2, 3, 1, 0, 1, 0, 0, 0, 0)}


def name(pitch: int) -> str:
    return PITCHES[pitch % 12] + str(pitch // 12 - 1)


@dataclass(frozen=True)
class Note:
    """One attack, with optional time to release a bend in seconds."""

    start: float
    end: float
    tab: str
    pitches: tuple[int, ...]
    attack_pitches: tuple[int, ...]
    depth: int
    release: float

    @property
    def label(self) -> str:
        first = "+".join(name(pitch - self.depth) for pitch in self.pitches)
        return first + ">" + name(self.pitches[0]) if self.release else first

    @property
    def slap_duration(self) -> float:
        """Approximate the opening chord without extending the attack."""
        return min(0.045, (self.end - self.start) / 3)


def reeds(tab: str, root: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Return sustained pitches and any extra reeds heard before tongue blocking."""
    overblow = re.fullmatch(r"\+([1-6])o", tab)
    if overblow:
        hole = int(overblow[1]) - 1
        return (root + OFFSETS["-"][hole] + 1,), ()

    pair = re.fullmatch(r"([+-])([1-9])(10|[1-9])", tab)
    if pair:
        direction, first, second = pair.groups()
        low = int(first) - 1
        high = int(second) - 1
        if high != low + 1:
            raise ValueError(f"Expected adjacent holes in ascending order in {tab}")
        offsets = OFFSETS[direction]
        return (root + offsets[low], root + offsets[high]), ()

    return single_or_octave(tab, root)


def single_or_octave(tab: str, root: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Read single holes and split octaves with optional attack effects."""
    match = re.fullmatch(r"([+-])(10|[1-9])(?::(10|[1-9]))?('{0,3})(!?)", tab)
    if not match:
        raise ValueError(f"Invalid tab {tab}")
    direction, first, second, bends, slap = match.groups()
    low = int(first) - 1
    high = int(second or first) - 1
    offsets = OFFSETS[direction]
    if second and offsets[high] - offsets[low] != 12:
        raise ValueError(f"Expected an ascending Richter octave in {tab}")
    if bends and (second or slap or len(bends) > MAX_BEND[direction][low]):
        raise ValueError(f"Unsupported bend {tab}")
    holes = (low, high) if second else (low,)
    sustained = tuple(root + offsets[hole] for hole in holes)
    if not slap:
        return sustained, ()
    # For single notes, model a four-hole mouth opening ending at the target when possible.
    left = low if second else max(0, high - 3)
    right = high if second else left + 3
    extras = tuple(root + offsets[i] for i in range(left, right + 1) if i not in holes)
    return sustained, extras


def parse(line: str, root: int) -> Note:
    """Reject unsupported bends and out-of-range times before synthesis."""
    start, end, tab, *rest = line.split()
    if len(rest) > 1:
        raise ValueError(f"Expected start end signed-tab [release], got {line!r}")
    pitches, attack_pitches = reeds(tab, root)
    depth = tab.count("'")
    note = Note(
        float(start),
        float(end),
        tab,
        pitches,
        attack_pitches,
        depth,
        float(rest[0]) if rest else 0,
    )
    duration = note.end - note.start
    if not (0 <= note.start < note.end <= 86400 and 0.015 <= duration <= 30):
        raise ValueError(f"Check note times in {line!r}")
    if not 0 <= note.release <= duration + 1e-8 or (note.release and not depth):
        raise ValueError(f"Check bend release in {line!r}")
    return note


def read(path: Path, key: str) -> list[list[Note]]:
    """Group chronological notes into phrases separated by blank lines."""
    if not path.is_file() or path.stat().st_size > 100_000:
        raise ValueError("Expected a small local tab file")
    phrases = []
    last_end = 0.0
    new = True
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            new = True
            continue
        note = parse(line, ROOTS[key])
        if note.start < last_end:
            raise ValueError(f"Overlapping notes at {note.start}")
        if new:
            phrases.append([])
            new = False
        phrases[-1].append(note)
        last_end = note.end
    if not phrases or len(phrases) > 200 or last_end - phrases[0][0].start > 600:
        raise ValueError("Provide 1 to 200 phrases spanning up to ten minutes")
    return phrases
