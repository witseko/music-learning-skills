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
    pitch: int
    depth: int
    release: float

    @property
    def label(self) -> str:
        first = name(self.pitch - self.depth)
        return first + ">" + name(self.pitch) if self.release else first


def parse(line: str, root: int) -> Note:
    """Reject unsupported bends and out-of-range times before synthesis."""
    start, end, tab, *rest = line.split()
    if not re.fullmatch(r"[+-](10|[1-9])'{0,3}", tab) or len(rest) > 1:
        raise ValueError(f"Expected start end signed-tab [release], got {line!r}")
    hole = int(tab[1:].rstrip("'")) - 1
    depth = tab.count("'")
    if depth > MAX_BEND[tab[0]][hole]:
        raise ValueError(f"Unsupported bend {tab}")
    pitch = root + OFFSETS[tab[0]][hole]
    note = Note(
        float(start), float(end), tab, pitch, depth, float(rest[0]) if rest else 0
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
