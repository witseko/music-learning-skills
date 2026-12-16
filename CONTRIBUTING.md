# Contributing

Each folder in [skills](skills) is independently installable. Keep instructions in SKILL.md, tools in scripts and small original exercises in examples. Include no recordings, model weights, private paths or generated practice files.

## Check a change

There is no build step. Use Python 3.12 in a separate virtual environment for each skill. Follow the [example workflow](.github/workflows/examples.yml) to run the same checks locally. Use a fresh output directory each time.

For bass changes, [render both examples](skills/bass-guitar-to-tabs/SKILL.md#render-and-check). Check low B and E, muted hits and the pause after the last phrase. The bass analyzer uses a longer window and a lower cutoff than the guitar analyzer.

For guitar changes, [check the tabs](skills/guitar-solo-to-tabs/SKILL.md#render-and-check) and listen to the slides and double stops. Keep the identical peaks.py scripts in the guitar and harmonica skills in sync.

For harmonica changes, [encode the MP3](skills/harmonica-solo-to-tabs/SKILL.md#write-and-render). Listen for smooth bends and space after each phrase. For piano changes, [check the score](skills/piano-performance-to-midi/SKILL.md#sheet-music) and confirm both hands play correctly.

Keep commits short and imperative. Update the [changelog](CHANGELOG.md) for user-visible changes. If you change a skill name, update its folder, metadata, prompts and links together.

## Publish a revision

After the examples pass, merge the reviewed change into main. Users install directly from the repository. For a numbered release, move the notes under a dated version, update the comparison links, and tag that commit. There are no binary packages.
