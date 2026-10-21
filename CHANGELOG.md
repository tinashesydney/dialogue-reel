# Changelog

All notable changes to this project are recorded here. Versions follow [Semantic Versioning](https://semver.org/).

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
