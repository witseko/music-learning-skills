"""Transcribe local piano recordings to an editable list of key and pedal events."""

import argparse
import csv
import logging
import os
from bisect import bisect_left, bisect_right
from pathlib import Path

# ONNX Runtime initializes telemetry during import.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

import numpy as np
import onnxruntime as ort
from scipy.io import wavfile
from scipy.signal import correlate, find_peaks

RATE = 16000
MAX_SECONDS = 1800
OUTPUTS = [
    "reg_onset_output",
    "reg_offset_output",
    "frame_output",
    "velocity_output",
    "pedal_frame_output",
]


def read_audio(path: Path) -> np.ndarray:
    """Require a bounded mono PCM input so timing and amplitudes are unambiguous."""
    if not path.is_file() or path.stat().st_size > 2 * RATE * MAX_SECONDS + 65536:
        raise ValueError(f"Expected a local WAV file up to {MAX_SECONDS} seconds")
    rate, audio = wavfile.read(path)
    if rate != RATE or audio.ndim != 1 or audio.dtype != np.int16 or not audio.size:
        raise ValueError(f"Convert {path} to 16 kHz mono signed 16-bit PCM WAV")
    return audio.astype(np.float32) / 32768


def join(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """Match five seconds of music after the seek and reject uncertain joins."""
    tail = first[-30 * RATE :]
    sample = second[2 * RATE : 7 * RATE]
    if len(sample) != 5 * RATE or len(tail) < len(sample) or sample.std() < 0.0001:
        raise ValueError("Need at least seven seconds of overlapping music")
    dots = correlate(tail, sample, mode="valid", method="fft")
    power = np.r_[0.0, np.cumsum(tail**2, dtype=float)]
    energies = power[len(sample) :] - power[: -len(sample)]
    scores = dots / np.sqrt(np.maximum(energies, 1e-8) * (sample @ sample))
    index = int(scores.argmax())
    if scores[index] < 0.8:
        raise ValueError(
            "Overlap did not match. Check playback speed, gaps and audio sources."
        )
    cut = len(first) - len(tail) + index
    logging.info("Join at %.3f s, similarity %.3f", cut / RATE, scores[index])
    return np.concatenate([first[:cut], second[2 * RATE :]])


def infer(audio: np.ndarray, model: Path) -> np.ndarray:
    """Keep the central six seconds of each ten-second model window."""
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    session = ort.InferenceSession(
        str(model), options, providers=["CPUExecutionProvider"]
    )
    padded = np.pad(audio, (2 * RATE, 8 * RATE))
    chunks = []
    for start in range(0, len(audio), 6 * RATE):
        waveform = padded[None, start : start + 10 * RATE]
        output = session.run(OUTPUTS, {"waveform": waveform})
        chunks.append(np.hstack([part[0, 200:800] for part in output]))
    return np.vstack(chunks)[: len(audio) // 160]


def release(frames: np.ndarray, key: int, start: int) -> int:
    """Prefer a detected release over the decay tail under a held pedal."""
    activity = frames[start + 6 : start + 1200, 176 + key]
    low = np.flatnonzero(activity < 0.38)
    end = start + 6 + (int(low[0]) if low.size else len(activity))
    offsets = frames[start + 5 : end + 5, 88 + key]
    if offsets.size and offsets.max() > 0.42:
        end = start + 5 + int(offsets.argmax())
    return min(len(frames), max(start + 8, end))


def strikes(frames: np.ndarray) -> list[tuple]:
    """Collect attacks with supporting frame activity and keep confidence for review."""
    rows = []
    for key in range(88):
        peaks, _ = find_peaks(frames[:, key], height=0.28, distance=8)
        for start in peaks:
            confidence = float(frames[start, key])
            strength = frames[start : start + 10, 176 + key].max()
            if strength < (0.77 if confidence < 0.4 else 0.45):
                continue
            pitch = key + 21
            velocity = max(1, min(127, round(128 * float(frames[start, 264 + key]))))
            rows.append(
                (
                    start / 100,
                    release(frames, key, start) / 100,
                    pitch,
                    velocity,
                    "?",
                    round(confidence, 3),
                )
            )
    if not rows:
        raise ValueError("No piano notes detected. Check the recording.")
    return split_hands(sorted(rows))


def span_penalty(keys: list[int]) -> float:
    """Prefer a playable reach even if one hand crosses middle C."""
    if not keys:
        return 0
    return 40 * (max(0, keys[-1] - keys[0] - 12) + max(0, len(keys) - 5))


def choose_split(keys: list[int], centre: float) -> int:
    """Minimize the reach of simultaneous chords near the phrase's register."""
    scores = []
    for i in range(len(keys) + 1):
        left, right = keys[:i], keys[i:]
        cost = span_penalty(left) + span_penalty(right)
        cost += sum(max(0, k - centre) for k in left)
        cost += sum(max(0, centre - k) for k in right)
        if left and right:
            cost -= min(8, right[0] - left[-1]) * 0.2
        scores.append(cost)
    return scores.index(min(scores))


def split_hands(rows: list[tuple]) -> list[tuple]:
    """Estimate a moving split from the register within a short phrase."""
    times = [row[0] for row in rows]
    result = []
    start = 0
    while start < len(rows):
        t = times[start]
        stop = bisect_right(times, t + 0.055)
        phrase = rows[bisect_left(times, t - 1) : bisect_right(times, t + 1)]
        pitches = [row[2] for row in phrase]
        middle = (max(pitches) + min(pitches)) / 2
        centre = max(59, min(81, middle)) if min(pitches) >= 53 else 61.5
        chord = sorted(rows[start:stop], key=lambda row: row[2])
        split = choose_split([row[2] for row in chord], centre)
        for i, row in enumerate(chord):
            result.append((*row[:4], "L" if i < split else "R", row[5]))
        start = stop
    return result


def pedals(frames: np.ndarray) -> list[tuple]:
    """Convert sustained pedal activity to intervals, including a final release."""
    edges = np.diff(np.r_[0, frames[:, -1] > 0.5, 0])
    pairs = zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True)
    return [(a / 100, b / 100, 0, 100, "P", 1) for a, b in pairs if b - a >= 10]


def main() -> None:
    """Read overlapping takes in playback order and create one review file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("takes", nargs="+", type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output file")
    audio = read_audio(args.takes[0])
    for take in args.takes[1:]:
        audio = join(audio, read_audio(take))
        if len(audio) > RATE * MAX_SECONDS:
            parser.error("Split recordings longer than 30 minutes")
    frames = infer(audio, args.model)
    notes = strikes(frames)
    with args.out.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(["start", "end", "pitch", "velocity", "hand", "confidence"])
        writer.writerows(sorted(notes + pedals(frames)))
    logging.info("%d notes in %.2f seconds", len(notes), len(audio) / RATE)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
