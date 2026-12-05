# dialogue-reel

Turn a dialogue script and a folder of pictures into a narrated video with captions.

You write who says what, mark where the pictures change, and give each character a voice. dialogue-reel reads the lines aloud with text-to-speech, times the pictures to the speech with a slow zoom or pan, adds captions with speaker names, mixes in background music that dips under the voices, evens out the loudness and gives you an MP4 and an SRT file.

I wrote it to make short animated story videos for children learning English, where every episode is a few minutes of dialogue over still pictures. It suits read-along stories, language lessons, short explainers and anything else that is mostly people talking over pictures.

![A frame from the example video](docs/example-frame.jpg)

A 480p preview of the example, with voices and captions, is in [docs/lighthouse-preview.mp4](docs/lighthouse-preview.mp4) (about 3 MB). The commands below build the full 1080p video.

## Features

- **Simple scripts** in plain text or YAML: `Ada: Morning, Pip.` plus markers like `[scene: harbour]` and `[pause: 1.5]`.
- **A voice per character**, with its own speed, pitch and volume, using [edge-tts](https://github.com/rany2/edge-tts). Voices are cached, so rebuilding after a small change is quick.
- **Pictures that move:** each still gets a slow, eased zoom or pan (the Ken Burns effect). Use your own video clips for a whole shot or a single line.
- **Captions** written as an `.srt` file and burned into the picture, with each speaker's name in their own colour. Long lines are split into readable pieces, timed to the words.
- **Sound:** background music that ducks under the voices, then two-pass loudness normalisation to -14 LUFS (the level YouTube and most streaming sites use).
- **Any shape:** 16:9 for YouTube, 9:16 for Shorts, Reels and TikTok, or 1:1 and 4:5, at any size.
- **Offline mode** for checking timing and pictures without internet, using silent placeholder voices.

## Requirements

- Python 3.9 or later
- [FFmpeg](https://ffmpeg.org/) 4.4 or later, with `ffmpeg` and `ffprobe` on your `PATH` (it needs the `libass` subtitles filter, which most builds include)
- The DejaVu Sans font for the default burned-in captions (`fonts-dejavu-core` on Debian and Ubuntu). Set `caption_font` if you want a different installed font.
- An internet connection for the real voices (edge-tts uses an online service)

## Install

    git clone https://github.com/tinashesydney/dialogue-reel.git
    cd dialogue-reel
    python3 -m venv .venv
    source .venv/bin/activate
    pip install ".[examples]"

On Windows, use `py -m venv .venv` and activate with `.venv\Scripts\activate`.

The `examples` extra adds Pillow, which is only used to draw the example pictures.

## Try the example

The example is a one-minute story about a lighthouse keeper and a seagull. Its pictures and music are drawn from code, so nothing needs downloading.

    python3 examples/lighthouse/make_assets.py
    dialogue-reel check examples/lighthouse/project.yaml
    dialogue-reel build examples/lighthouse/project.yaml

You get `examples/lighthouse/out/lighthouse.mp4` and `lighthouse.srt`. For a vertical version:

    dialogue-reel build examples/lighthouse/project.yaml --aspect 9:16 --output examples/lighthouse/out/vertical.mp4

No internet? Add `--voices offline` to build with silent placeholder voices.

## Writing a script

    # Lines starting with a hash are comments.
    [scene: harbour]
    Narrator: On a windy point at the edge of the bay stood a lighthouse.

    [shot: keeper]
    Ada: Morning, Pip. You're up early.

    [shot: gull]
    Pip (squawking): I'm always up early!

    [clip: gull_flyby]
    Pip: Watch this.

    [pause: 0.8]
    Ada: A storm is coming tonight, and I need someone to keep watch
    while I polish the big lamp.

| Marker | What it does |
| --- | --- |
| `[scene: name]` | Switches to a new picture and leaves a slightly longer pause (`scene_gap`) before the next line. |
| `[shot: name]` | Switches to a new picture. The picture stays until the next `scene` or `shot`. |
| `[clip: name]` | Shows a video for the next spoken line only, then goes back to the current picture. |
| `[pause: seconds]` | Holds the current picture in silence. |
| `Name: words` | A spoken line. A line with no speaker carries on the line before it. |
| `Name (direction): words` | The words in brackets are a note for you; they are not spoken or captioned. |

`name` is a file in your assets folder, with or without its extension. Pictures can be PNG, JPEG or WebP; clips can be MP4, MOV, WebM or MKV (their sound is not used). Pictures and clips are cropped to fill the frame, so keep the important part near the middle, and use square pictures if you want both 16:9 and 9:16 versions.

The same script in YAML (see `examples/lighthouse/script.yaml`):

    script:
      - scene: harbour
      - Narrator: On a windy point at the edge of the bay stood a lighthouse.
      - shot: keeper
      - Ada: Morning, Pip. You're up early.
      - pause: 0.8

## The project file

    script: script.txt          # or script.yaml
    assets: assets              # folder with your pictures and clips
    music: music/pad.wav        # optional
    output: out/story.mp4       # the SRT is written next to it
    aspect: "16:9"              # 16:9, 9:16, 1:1 or 4:5
    height: 1080                # the short side in pixels

    characters:
      Narrator:
        voice: en-AU-NatashaNeural
        rate: "-5%"
        show_name: false        # no name in front of narration captions
      Ada:
        voice: en-AU-WilliamMultilingualNeural
        pitch: "-2Hz"
        colour: "#FFB703"       # colour of the name in burned-in captions
      Pip:
        voice: en-GB-MaisieNeural
        rate: "+8%"
        pitch: "+20Hz"

Paths are relative to the project file. JSON works too. Every character in the script needs an entry. `dialogue-reel voices en-AU` lists voices for a language.

Other settings, with their defaults:

| Setting | Default | Meaning |
| --- | --- | --- |
| `fps` | 30 | Frames per second. |
| `lead_in` | 0.6 | Seconds of picture before the first line. |
| `gap` | 0.35 | Seconds between lines. |
| `scene_gap` | 0.9 | Extra seconds after a `[scene]` change. |
| `tail` | 1.5 | Seconds of picture after the last line. |
| `zoom` | 0.12 | How far the zoom and pan move (0.12 is 12%). Set 0 for still pictures. |
| `music_volume` | 0.25 | Music level before ducking. |
| `duck` | true | Lower the music while someone is speaking. |
| `loudness` | -14 | Target loudness in LUFS. |
| `true_peak` | -2.0 | Highest allowed true peak in dBTP. |
| `burn_captions` | true | Burn captions into the picture (the SRT is always written). |
| `speaker_names` | true | Put speaker names in the captions. |
| `caption_font` | DejaVu Sans | Font for burned-in captions (any installed font). |
| `caption_max_chars` | 84 | Longer lines are split into separate captions. |
| `build_dir` | build | Folder for cached voices, picture segments and working files. |

Per character: `voice` (required), `rate`, `pitch`, `volume`, `colour`, `display_name` (the name shown in captions, if different) and `show_name`.

## Command line

    dialogue-reel check PROJECT [--aspect A] [--height H]
    dialogue-reel build PROJECT [--aspect A] [--height H] [--output FILE]
                                [--voices edge|offline] [--no-burn] [--no-names] [--no-music]
    dialogue-reel voices [PREFIX]

`check` reads everything and prints the timeline without making anything or going online. Run `dialogue-reel build --help` for details.

## About the voices (edge-tts)

Voices come from [edge-tts](https://github.com/rany2/edge-tts), a separate open-source Python package licensed under the LGPLv3 (one file in it is MIT). dialogue-reel installs it as a normal dependency and does not change or include its code.

Please know what edge-tts is before you rely on it:

- It is **not an official Microsoft product or API.** It talks to the online text-to-speech service that Microsoft Edge uses for its read-aloud feature. Microsoft could change, limit or block that at any time, and dialogue-reel would stop making voices until edge-tts catches up.
- Microsoft does not publish terms that cover using this service outside Edge. If you plan to use the voices commercially, check that use with Microsoft first, or use a paid, officially licensed text-to-speech service instead.
- Your script text is sent to Microsoft's servers to be spoken. Do not put anything private in it.

The voice step is kept in one small module (`src/dialogue_reel/tts.py`), so adding another text-to-speech service is straightforward. Contributions are welcome.

## Limitations

- No lip-sync or character animation: pictures zoom and pan, and clips play as supplied.
- One voice at a time; lines never overlap.
- Captions are in the same language as the script. There is no translation.
- Music is looped from the start if it is shorter than the video.
- Rendering is done with FFmpeg on the CPU. The one-minute example took about 30 seconds at 1080p on the test machine; slower computers will take longer. Use `--height 720` for quick previews.
- Tested on Linux with FFmpeg 6.1 and 7.1. It should work on macOS and Windows, but that has not been checked yet.

## Contributing

Issues and small pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). The tests run without internet:

    pip install -e ".[test]"
    python3 -m pytest

## Licence

MIT. Copyright (c) 2026 Tinashe Sydney. See [LICENSE](LICENSE).

The example pictures and music are generated by `examples/lighthouse/make_assets.py` and are covered by the same licence.

## Author

Tinashe Sydney ([@tinashesydney](https://github.com/tinashesydney)), Canberra, Australia.
