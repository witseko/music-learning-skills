# Changelog

## Unreleased

### Added

- [Bass Guitar to Tabs](skills/bass-guitar-to-tabs/SKILL.md) with low-register pitch analysis, muted hits and four-, five- and six-string practice tracks.
- [Guitar Solo to Tabs](skills/guitar-solo-to-tabs/SKILL.md) with six-string notation, capo support and a slow practice track.
- [Harmonica Solo to Tabs](skills/harmonica-solo-to-tabs/SKILL.md) with a printable chart, MIDI and listen-and-repeat audio.
- [Piano Performance to MIDI](skills/piano-performance-to-midi/SKILL.md) with two-hand MIDI and LilyPond export.
- Original exercises for all four instruments.

### Changed

- Each skill now uses uv and a separate lockfile. Piano practice and sheet music work without installing ONNX Runtime or SciPy.
- The piano transcription script disables ONNX Runtime telemetry before loading the model.

[History before the first release](https://github.com/witseko/music-learning-skills/commits/main/)
