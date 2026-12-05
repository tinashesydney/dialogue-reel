"""Read a dialogue script (plain text or YAML) into a list of events.

Plain text format:

    # comments start with a hash
    [scene: harbour]          new scene: switches the picture and adds a slightly longer pause
    [shot: keeper_close]      switch the picture (image or video file in the assets folder)
    [clip: gull_flyby]        use this video for the next spoken line only
    [pause: 1.5]              hold the current picture in silence for 1.5 seconds
    Keeper: Morning, Pip.     a spoken line
    Keeper (quietly): Shh.    the bit in brackets is a direction; it is not spoken or captioned
    A line without a speaker continues the previous spoken line.

YAML format: a list where every item has one key, for example
    - scene: harbour
    - Keeper: Morning, Pip.
    - pause: 1.5
or a mapping with that list under "script".
"""
import re
from dataclasses import dataclass
from typing import List, Optional

MARKERS = ('scene', 'shot', 'clip', 'pause')
_MARKER = re.compile(r'^\[\s*(\w+)\s*:\s*(.*?)\s*\]$')
# The first character is any letter, so a name like José is a speaker and not a continuation.
_LINE = re.compile(r"^([^\W\d_][\w .'\-]{0,40}?)\s*(?:\(([^)]*)\))?\s*:\s*(.*)$")


class ScriptError(ValueError):
    """A problem in the script, with the line number when known."""


@dataclass
class Event:
    kind: str                     # 'line', 'scene', 'shot', 'clip' or 'pause'
    value: str = ''               # speaker for lines, asset name for scene/shot/clip, seconds for pause
    text: str = ''                # spoken text (lines only)
    direction: str = ''           # optional direction in brackets (lines only)
    lineno: Optional[int] = None


def _marker(kind, value, lineno):
    kind = kind.lower()
    if kind not in MARKERS:
        raise ScriptError(f'line {lineno}: unknown marker [{kind}: ...]; use one of {", ".join(MARKERS)}')
    value = str(value).strip()
    if not value:
        raise ScriptError(f'line {lineno}: [{kind}] needs a value')
    if kind == 'pause':
        try:
            secs = float(value)
        except ValueError:
            raise ScriptError(f'line {lineno}: pause must be a number of seconds, not {value!r}') from None
        if not 0 < secs <= 60:
            raise ScriptError(f'line {lineno}: pause must be between 0 and 60 seconds')
        value = str(secs)
    return Event(kind, value, lineno=lineno)


def _clean(text):
    return re.sub(r'\s+', ' ', text).strip()


def parse_text(source: str) -> List[Event]:
    events: List[Event] = []
    for n, raw in enumerate(source.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith('#'):
            continue
        m = _MARKER.match(s)
        if m:
            events.append(_marker(m.group(1), m.group(2), n))
            continue
        m = _LINE.match(s)
        if m and m.group(3).strip():
            events.append(Event('line', _clean(m.group(1)), _clean(m.group(3)), _clean(m.group(2) or ''), n))
            continue
        if m and not m.group(3).strip():
            raise ScriptError(f'line {n}: "{s}" has a speaker but no words')
        if events and events[-1].kind == 'line':
            events[-1].text = _clean(events[-1].text + ' ' + s)
            continue
        raise ScriptError(f'line {n}: expected "Speaker: words" or a [marker], got {s!r}')
    return events


def parse_yaml(data) -> List[Event]:
    if isinstance(data, dict):
        data = data.get('script')
    if not isinstance(data, list):
        raise ScriptError('YAML script must be a list (or a mapping with a "script" list)')
    events: List[Event] = []
    for i, item in enumerate(data, 1):
        if not isinstance(item, dict) or len(item) != 1:
            raise ScriptError(f'item {i}: each item needs exactly one key, like "- Keeper: Hello"')
        (key, value), = item.items()
        key = str(key).strip()
        if key.lower() in MARKERS:
            events.append(_marker(key, value, i))
            continue
        m = _LINE.match(f'{key}: x')
        if not m or value is None or not str(value).strip():
            raise ScriptError(f'item {i}: {key!r} is not a valid speaker line')
        events.append(Event('line', _clean(m.group(1)), _clean(str(value)), _clean(m.group(2) or ''), i))
    return events


def load_script(path: str) -> List[Event]:
    with open(path, encoding='utf-8') as f:
        source = f.read()
    if path.lower().endswith(('.yaml', '.yml')):
        import yaml
        events = parse_yaml(yaml.safe_load(source))
    else:
        events = parse_text(source)
    if not any(e.kind == 'line' for e in events):
        raise ScriptError(f'{path}: no spoken lines found')
    return events


def speakers(events: List[Event]) -> List[str]:
    seen = []
    for e in events:
        if e.kind == 'line' and e.value not in seen:
            seen.append(e.value)
    return seen
