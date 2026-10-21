"""Project settings, read from a YAML or JSON file. Relative paths are resolved against that file's folder."""
import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, Optional

ASPECTS = {'16:9': (16, 9), '9:16': (9, 16), '1:1': (1, 1), '4:5': (4, 5)}
_RATE = re.compile(r'^[+-]\d{1,3}%$')
_PITCH = re.compile(r'^[+-]\d{1,4}Hz$')
_COLOUR = re.compile(r'^#?[0-9A-Fa-f]{6}$')


class ConfigError(ValueError):
    pass


@dataclass
class Character:
    voice: str
    rate: str = '+0%'
    pitch: str = '+0Hz'
    volume: str = '+0%'
    colour: str = '#FFD166'
    display_name: Optional[str] = None   # name shown in captions; defaults to the script name
    show_name: bool = True


@dataclass
class Project:
    root: str
    script: str
    assets: str
    output: str
    build_dir: str
    characters: Dict[str, Character]
    title: str = ''
    aspect: str = '16:9'
    height: int = 1080            # length of the SHORT side in pixels
    fps: int = 30
    lead_in: float = 0.6
    gap: float = 0.35
    scene_gap: float = 0.9
    tail: float = 1.5
    zoom: float = 0.12            # how far the slow zoom moves (0.12 = 12%)
    music: Optional[str] = None
    music_volume: float = 0.25
    duck: bool = True
    loudness: float = -14.0
    true_peak: float = -2.0
    burn_captions: bool = True
    speaker_names: bool = True
    caption_font: str = 'DejaVu Sans'
    caption_max_chars: int = 84
    tts_concurrency: int = 4

    @property
    def size(self):
        a, b = ASPECTS[self.aspect]
        short = int(self.height) // 2 * 2
        if a >= b:
            return (round(short * a / b) // 2 * 2, short)
        return (short, round(short * b / a) // 2 * 2)


def _read(path):
    with open(path, encoding='utf-8') as f:
        text = f.read()
    if path.lower().endswith('.json'):
        return json.loads(text)
    import yaml
    return yaml.safe_load(text) or {}


def load_project(path: str, **overrides) -> Project:
    data = _read(path)
    if not isinstance(data, dict):
        raise ConfigError('project file must be a mapping')
    root = os.path.dirname(os.path.abspath(path))

    def rel(p):
        if p is None:
            return None
        p = os.path.expanduser(str(p))
        return os.path.normpath(p if os.path.isabs(p) else os.path.join(root, p))

    if 'script' not in data:
        raise ConfigError('project file needs "script": path to your script')
    chars = {}
    for name, c in (data.get('characters') or {}).items():
        if isinstance(c, str):
            c = {'voice': c}
        if not isinstance(c, dict) or not c.get('voice'):
            raise ConfigError(f'character {name!r} needs a "voice", for example en-AU-NatashaNeural')
        if 'color' in c and 'colour' not in c:
            c['colour'] = c.pop('color')
        unknown = set(c) - set(Character.__dataclass_fields__)
        if unknown:
            raise ConfigError(f'character {name!r}: unknown setting(s) {", ".join(sorted(unknown))}')
        ch = Character(**c)
        if not _RATE.match(ch.rate) or not _RATE.match(ch.volume):
            raise ConfigError(f'character {name!r}: rate and volume look like "+0%" or "-10%"')
        if not _PITCH.match(ch.pitch):
            raise ConfigError(f'character {name!r}: pitch looks like "+0Hz" or "-20Hz"')
        if not _COLOUR.match(ch.colour):
            raise ConfigError(f'character {name!r}: colour looks like "#FFD166"')
        chars[str(name)] = ch
    known = set(Project.__dataclass_fields__) - {'root', 'characters', 'script', 'assets', 'output', 'build_dir', 'music'}
    settings = {k: v for k, v in data.items() if k in known}
    unknown = set(data) - known - {'script', 'assets', 'output', 'build_dir', 'music', 'characters'}
    if unknown:
        raise ConfigError(f'unknown project setting(s): {", ".join(sorted(unknown))}')
    out = data.get('output', 'out/reel.mp4')
    proj = Project(root=root, script=rel(data['script']), assets=rel(data.get('assets', 'assets')),
                   output=rel(out), build_dir=rel(data.get('build_dir', 'build')), characters=chars,
                   music=rel(data.get('music')), **settings)
    for k, v in overrides.items():
        if v is not None:
            setattr(proj, k, rel(v) if k in ('output', 'music') else v)
    if proj.aspect not in ASPECTS:
        raise ConfigError(f'aspect must be one of {", ".join(ASPECTS)}')
    if not 240 <= int(proj.height) <= 2160:
        raise ConfigError('height must be between 240 and 2160')
    if not 1 <= int(proj.fps) <= 60:
        raise ConfigError('fps must be between 1 and 60')
    if not 0 <= proj.zoom <= 0.5:
        raise ConfigError('zoom must be between 0 and 0.5')
    return proj
