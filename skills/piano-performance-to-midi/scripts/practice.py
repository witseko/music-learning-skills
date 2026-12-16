"""Build and check separate-hand practice and performance files from reviewed events."""

import argparse
import csv
import logging
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from statistics import median

import mido
import numpy as np

PPQ = 480
STEP = PPQ // 4


@dataclass(frozen=True)
class Event:
    """One note or pedal interval in seconds."""

    start: float
    end: float
    pitch: int
    velocity: int
    hand: str


def read_events(path: Path) -> list[Event]:
    """Accept only local, bounded, well-formed review data."""
    if not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("Expected a local review TSV under 8 MB")
    events = []
    with path.open(encoding="utf-8") as stream:
        for index, row in enumerate(csv.DictReader(stream, delimiter="\t"), 2):
            start, end = float(row["start"]), float(row["end"])
            key, velocity, hand = int(row["pitch"]), int(row["velocity"]), row["hand"]
            if not (0 <= start < end <= 1801 and 1 <= velocity <= 127):
                raise ValueError(f"Bad time or velocity at line {index}")
            if not (
                hand == "P" and key == 0 or hand in ("L", "R") and 21 <= key <= 108
            ):
                raise ValueError(f"Bad hand or pitch at line {index}")
            events.append(Event(start, end, key, velocity, hand))
    if not any(e.pitch for e in events):
        raise ValueError("No piano notes")
    return sorted(events, key=lambda e: e.start)


@dataclass(frozen=True)
class BeatMap:
    """Map seconds to MIDI ticks and store optional meter and section changes."""

    seconds: np.ndarray
    ticks: np.ndarray
    changes: list

    def tick(self, time: float) -> int:
        """Map one event to its closest MIDI tick."""
        return round(np.interp(time, self.seconds, self.ticks))


def meter_change(meter: str) -> mido.MetaMessage:
    """Accept meters that can be represented on a sixteenth-note grid."""
    beats, unit = map(int, meter.split("/"))
    if not 1 <= beats <= 32 or unit not in (1, 2, 4, 8, 16):
        raise ValueError(f"Unsupported time signature: {meter}")
    return mido.MetaMessage("time_signature", numerator=beats, denominator=unit)


def check_bars(changes: list) -> None:
    """Prevent meter changes and rehearsal marks from disappearing between bars."""
    start = 0
    width = 4 * PPQ
    for tick, _, message in changes:
        if (tick - start) % width:
            raise ValueError(
                f"Place the meter or marker at a bar boundary near beat {tick / PPQ}"
            )
        if message.type == "time_signature":
            start = tick
            width = message.numerator * 4 * PPQ // message.denominator


def grid(path: Path, events: list[Event]) -> BeatMap:
    """Read seconds, quarter beats, optional meter and optional rehearsal label."""
    if not path.is_file() or path.stat().st_size > 500_000:
        raise ValueError("Expected a local beat map under 500 KB")
    anchors = []
    changes = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        time, beat, *fields = line.split(maxsplit=3)
        tick = round(float(beat) * PPQ)
        anchors.append((float(time), tick))
        if fields and fields[0] != "-":
            changes.append((tick, 0, meter_change(fields[0])))
        if len(fields) == 2:
            fields[1].encode("latin-1")
            changes.append((tick, 1, mido.MetaMessage("marker", text=fields[1])))
    if len(anchors) < 2:
        raise ValueError("Provide at least two tempo anchors")
    seconds, ticks = map(np.array, zip(*anchors))
    if seconds[0] < 0 or ticks[0] != 0 or not np.all(np.diff(ticks) > 0):
        raise ValueError("Start at beat zero and increase the beat number")
    tempos = np.diff(seconds) * PPQ / np.diff(ticks)
    if not np.all((tempos >= 0.15) & (tempos <= 6)):
        raise ValueError("Check beat order and tempo (10 to 400 BPM)")
    if seconds[0] > events[0].start or seconds[-1] < max(e.end for e in events):
        raise ValueError("Extend the beat map to cover all events")
    check_bars(changes)
    return BeatMap(seconds, ticks, changes)


def track(events: list) -> mido.MidiTrack:
    """Encode absolute times with releases before new strikes at the same tick."""
    result = mido.MidiTrack()
    previous = 0
    for tick, _, message in sorted(events, key=lambda item: item[:2]):
        result.append(message.copy(time=int(tick - previous)))
        previous = tick
    return result


def conductor(
    args: argparse.Namespace, mapping: BeatMap, practice: bool
) -> mido.MidiTrack:
    """Keep practice tempo fixed and map recorded timing with local tempo changes."""
    seconds, ticks = mapping.seconds, mapping.ticks
    meta = mido.MetaMessage
    events = mapping.changes.copy()
    if not any(tick == 0 and msg.type == "time_signature" for tick, _, msg in events):
        events.append((0, 0, meter_change("4/4")))
    if args.key:
        events.append((0, 0, meta("key_signature", key=args.key)))
    if practice:
        events.append((0, 0, meta("set_tempo", tempo=mido.bpm2tempo(args.bpm))))
    else:
        for i, tempo in enumerate(np.diff(seconds) * PPQ / np.diff(ticks)):
            events.append((ticks[i], 0, meta("set_tempo", tempo=round(tempo * 1e6))))
    return track(events)


def timed_notes(events: list[Event], mapping: BeatMap, practice: bool) -> list:
    """Align close attacks in practice and preserve expressive timing in performance."""
    groups = []
    for note in events:
        if note.hand == "P":
            continue
        if not groups or note.start - groups[-1][0].start > 0.055:
            groups.append([])
        groups[-1].append(note)
    result = []
    for group in groups:
        centre = median(note.start for note in group)
        snapped = round(mapping.tick(centre) / STEP) * STEP
        for note in group:
            tick = snapped if practice else mapping.tick(note.start)
            end = mapping.tick(note.end)
            if practice:
                end = round(end / STEP) * STEP - 8
            result.append((tick, max(end, tick + (STEP - 8 if practice else 1)), note))
    return result


def parts(events: list[Event], mapping: BeatMap, practice: bool) -> list:
    """Release repeated pitches across both channels and limit lingering stretches."""
    hands = [[], []]
    upcoming = {}
    future = [{}, {}]
    for tick, end, note in reversed(timed_notes(events, mapping, practice)):
        channel = int(note.hand == "L")
        end = min(end, upcoming.get(note.pitch, end + 1) - 1)
        for key, next_tick in future[channel].items():
            if abs(key - note.pitch) > 12 and tick < next_tick:
                end = min(end, next_tick)
        if end <= tick:
            continue
        hands[channel].append(
            (
                tick,
                1,
                mido.Message(
                    "note_on", channel=channel, note=note.pitch, velocity=note.velocity
                ),
            )
        )
        hands[channel].append(
            (
                end,
                0,
                mido.Message("note_off", channel=channel, note=note.pitch, velocity=0),
            )
        )
        upcoming[note.pitch] = tick
        future[channel][note.pitch] = tick
    return hands


def add_pedal(events: list[Event], hands: list, mapping: BeatMap) -> None:
    """Send pedal changes to both hands only in the expressive version."""
    previous = -1
    for event in events:
        if event.hand != "P":
            continue
        start, end = mapping.tick(event.start), mapping.tick(event.end)
        if start < previous or start >= end:
            raise ValueError("Check overlapping or zero-length pedal intervals")
        previous = end
        for channel, hand in enumerate(hands):
            for tick, value in [(start, 100), (end, 0)]:
                hand.append(
                    (
                        tick,
                        int(bool(value)),
                        mido.Message(
                            "control_change", channel=channel, control=64, value=value
                        ),
                    )
                )


def check(data: bytes) -> None:
    """Read the encoded file back, check key lifetimes and report hand spans."""
    song = mido.MidiFile(file=BytesIO(data))
    held = {}
    pedal = [0, 0]
    counts = [0, 0]
    wide = set()
    time = 0
    for event in song:
        time += event.time
        if event.type == "control_change":
            pedal[event.channel] = event.value
        elif event.type == "note_off":
            if held.pop(event.note) != event.channel:
                raise ValueError("Release on wrong channel")
        elif event.type == "note_on":
            if event.note in held:
                raise ValueError("Overlapping strikes")
            held[event.note] = event.channel
            counts[event.channel] += 1
            keys = [key for key, hand in held.items() if hand == event.channel]
            if len(keys) > 5 or max(keys) - min(keys) > 12:
                wide.add(round(time, 2))
    if held or any(pedal):
        raise ValueError("Stuck keys or pedal")
    logging.info("%.2f seconds, right %d, left %d", time, *counts)
    if wide:
        logging.warning(
            "Review %d wide or dense chords. First times in seconds: %s",
            len(wide),
            sorted(wide)[:12],
        )


def encode(
    args: argparse.Namespace, events: list[Event], mapping: BeatMap, practice: bool
) -> bytes:
    """Write a conductor track followed by right and left piano tracks."""
    logging.info("Checking %s MIDI", "practice" if practice else "performance")
    song = mido.MidiFile(type=1, ticks_per_beat=PPQ)
    song.tracks.append(conductor(args, mapping, practice))
    hands = parts(events, mapping, practice)
    if not practice:
        add_pedal(events, hands, mapping)
    for channel, hand in enumerate(hands):
        name = ["Right Hand", "Left Hand"][channel]
        hand.append((0, -2, mido.MetaMessage("track_name", name=name)))
        hand.append((0, -1, mido.Message("program_change", channel=channel, program=0)))
        song.tracks.append(track(hand))
    buffer = BytesIO()
    song.save(file=buffer)
    data = buffer.getvalue()
    check(data)
    return data


def main() -> None:
    """Create both files in a new directory after validation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notes", type=Path)
    parser.add_argument("anchors", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--key")
    parser.add_argument("--bpm", type=int, default=60)
    args = parser.parse_args()
    if not 10 <= args.bpm <= 400 or args.out.exists():
        parser.error("Use 10 to 400 BPM and a new output directory")
    events = read_events(args.notes)
    mapping = grid(args.anchors, events)
    practice = encode(args, events, mapping, True)
    performance = encode(args, events, mapping, False)
    args.out.mkdir()
    for name, data in [("practice.mid", practice), ("performance.mid", performance)]:
        with (args.out / name).open("xb") as target:
            target.write(data)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
