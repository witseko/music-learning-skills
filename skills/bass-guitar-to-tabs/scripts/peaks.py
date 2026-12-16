"""List bass partials in a short mono recording for manual pitch review."""

import argparse
from pathlib import Path
import wave
import numpy as np
from tabs import name

RATE = 16000
WINDOW = RATE // 4
HOP = RATE // 20


def read_audio(path: Path) -> np.ndarray:
    """Read up to ten minutes of uncompressed mono PCM."""
    if not path.is_file() or path.stat().st_size > 20_000_000:
        raise ValueError("Use a short local WAV under 20 MB")
    with wave.open(str(path), "rb") as audio:
        if (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) != (
            RATE,
            2,
            1,
        ):
            raise ValueError("Use 16 kHz, 16-bit mono PCM WAV")
        if not 1600 <= audio.getnframes() <= 600 * RATE:
            raise ValueError("Use 0.1 to 600 seconds of music")
        data = audio.readframes(audio.getnframes())
        if len(data) != audio.getnframes() * 2:
            raise ValueError("Incomplete WAV")
    return np.frombuffer(data, dtype="<i2") / 32768


def peaks(frame: np.ndarray) -> list[str]:
    """Label up to six local maxima with frequency, nearest note and relative level."""
    magnitude = np.abs(np.fft.rfft(frame * np.hanning(len(frame)), n=RATE))
    maxima = (magnitude > np.roll(magnitude, 1)) & (magnitude > np.roll(magnitude, -1))
    candidates = np.flatnonzero(maxima & (magnitude > 0.08))
    visible = candidates[(candidates >= 19) & (candidates <= 1200)]
    result = []
    for hz in visible[np.argsort(-magnitude[visible])[:6]]:
        pitch = round(69 + 12 * np.log2(hz / 440))
        level = 20 * np.log10(magnitude[hz] / magnitude.max())
        result.append(f"{name(pitch)} {hz}Hz {level:.0f}dB")
    return result


def main() -> None:
    """Print a timeline at 50 ms intervals for inspection or redirection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    args = parser.parse_args()
    samples = read_audio(args.wav)
    padded = np.pad(samples, WINDOW // 2)
    for start in range(0, len(samples), HOP):
        fields = peaks(padded[start : start + WINDOW])
        print(f"{start / RATE:.2f}", *fields, sep="\t")


if __name__ == "__main__":
    main()
