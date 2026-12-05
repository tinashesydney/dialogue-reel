# Changelog

All notable changes to this project are recorded here. Versions follow [Semantic Versioning](https://semver.org/).

## [0.1.1] - 2026-12-05

### Fixed

- Captions no longer finish before they start when two lines are very close together.
- A long line breaks at a comma or semicolon before it splits a phrase in half.
- A repeated line is synthesised once, so two copies cannot write the same voice file at the same time.
- A `[clip]` that is not followed by a spoken line is reported, instead of being left out with no message.
- A missing project or script prints an error, instead of a traceback.
- The finished MP4 stays under the true-peak setting. AAC encoding was adding a fraction of a decibel.
- Speaker names can start with letters outside basic Latin, such as José.
- The example harbour picture keeps the lighthouse near the middle, so both 16:9 and 9:16 crops show it.

### Added

- A 480p preview of the example, `docs/lighthouse-preview.mp4`.
- The CI workflow also builds the example with offline voices.
- CI tests Python 3.10, 3.12 and 3.13. The current GitHub Ubuntu image has no Python 3.9 build. The package still runs on 3.9.

## [0.1.0] - 2026-10-22

### Added

- First public release.
- `dialogue-reel check`, `build` and `voices` commands.
- Plain text and YAML scripts with `[scene]`, `[shot]`, `[clip]` and `[pause]` markers, and `Speaker (direction): line` dialogue.
- Voices through edge-tts, with voice, rate, pitch and volume set per character, cached between builds.
- `--voices offline` silent placeholders for checking timing and pictures without internet.
- Slow eased zoom and pan (Ken Burns) on still images, and video clips for a shot or a single line.
- Captions as an SRT file and burned into the picture, with speaker names in each character's colour.
- Background music with ducking under the voices, and two-pass loudness normalisation to -14 LUFS.
- 16:9, 9:16, 1:1 and 4:5 output at any size.
- Example project with fictional characters and code-generated pictures and music.
