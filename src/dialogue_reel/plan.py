"""Turn script events plus speech durations into a timeline: when each line is spoken and which picture is on screen."""
import os
from dataclasses import dataclass, field
from typing import List, Optional

from .script import Event, ScriptError

IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.webp')
VIDEO_EXT = ('.mp4', '.mov', '.webm', '.mkv')
MOTIONS = ('zoom_in', 'pan_right', 'zoom_out', 'pan_left')


@dataclass
class Cue:
    index: int
    speaker: str
    text: str
    start: float
    end: float
    words: list = field(default_factory=list)   # (start, end, word), relative to the cue start


@dataclass
class Segment:
    source: str          # path to an image or video
    kind: str            # 'image' or 'video'
    start: float
    end: float
    motion: str = 'zoom_in'
    start_frame: int = 0
    frames: int = 0


@dataclass
class Plan:
    cues: List[Cue]
    segments: List[Segment]
    total: float
    fps: int

    def to_dict(self):
        return {'total': self.total, 'fps': self.fps,
                'cues': [vars(c) for c in self.cues], 'segments': [vars(s) for s in self.segments]}


def find_asset(assets_dir: str, name: str) -> str:
    """Find an asset by name, with or without an extension."""
    cand = name if os.path.isabs(name) else os.path.join(assets_dir, name)
    if os.path.splitext(cand)[1].lower() in IMAGE_EXT + VIDEO_EXT:
        if os.path.isfile(cand):
            return cand
    else:
        for ext in IMAGE_EXT + VIDEO_EXT:
            if os.path.isfile(cand + ext):
                return cand + ext
    raise ScriptError(f'asset not found: {name!r} (looked in {assets_dir})')


def kind_of(path: str) -> str:
    return 'video' if os.path.splitext(path)[1].lower() in VIDEO_EXT else 'image'


def build_plan(events: List[Event], durations: List[float], assets_dir: str, fps: int = 30,
               lead_in: float = 0.6, gap: float = 0.35, scene_gap: float = 0.9, tail: float = 1.5,
               words: Optional[List[list]] = None, resolve=find_asset) -> Plan:
    """durations: speech length in seconds for each 'line' event, in order."""
    n_lines = sum(1 for e in events if e.kind == 'line')
    if len(durations) != n_lines:
        raise ValueError(f'{len(durations)} durations for {n_lines} lines')
    words = words or [[] for _ in durations]
    t, li = lead_in, 0
    cues: List[Cue] = []
    spans = []                 # (source, start, end) in time order
    current: Optional[str] = None
    pending_clip = None          # (path, line number) until the next spoken line uses it
    span_start = 0.0
    first_line_seen = False

    def switch(src, at):
        nonlocal current, span_start
        if current is not None and at > span_start:
            spans.append((current, span_start, at))
        if current is None:
            at = 0.0           # the first picture also covers the lead-in
        current, span_start = src, at

    for e in events:
        if e.kind in ('scene', 'shot'):
            switch(resolve(assets_dir, e.value), t)
            if e.kind == 'scene' and first_line_seen:
                t += scene_gap     # the new scene settles on screen before anyone speaks
        elif e.kind == 'clip':
            if pending_clip:
                raise ScriptError(f'line {e.lineno}: another [clip] is still waiting for a spoken line')
            pending_clip = (resolve(assets_dir, e.value), e.lineno)
        elif e.kind == 'pause':
            if current is None:
                raise ScriptError(f'line {e.lineno}: [pause] before any [scene] or [shot]')
            t += float(e.value)
        elif e.kind == 'line':
            if current is None:
                raise ScriptError(f'line {e.lineno}: spoken line before any [scene] or [shot]; add one so there is a picture')
            if first_line_seen:
                t += gap
            first_line_seen = True
            d = float(durations[li])
            if pending_clip:
                back = current
                switch(pending_clip[0], t)
                cues.append(Cue(li, e.value, e.text, round(t, 3), round(t + d, 3), list(words[li])))
                t += d
                switch(back, t)
                pending_clip = None
            else:
                cues.append(Cue(li, e.value, e.text, round(t, 3), round(t + d, 3), list(words[li])))
                t += d
            li += 1
    if pending_clip:
        raise ScriptError(f'line {pending_clip[1]}: [clip] must be followed by a spoken line')
    total = round(t + tail, 3)
    if current is not None:
        spans.append((current, span_start, total))

    # merge neighbouring spans that show the same file, then snap to whole frames so nothing drifts
    merged = []
    for src, s, e in spans:
        if merged and merged[-1][0] == src and abs(merged[-1][2] - s) < 1e-6:
            merged[-1] = (src, merged[-1][1], e)
        elif e > s:
            merged.append((src, s, e))
    segments = []
    for i, (src, s, e) in enumerate(merged):
        f0, f1 = round(s * fps), round(e * fps)
        if f1 <= f0:
            continue
        segments.append(Segment(src, kind_of(src), round(s, 3), round(e, 3), MOTIONS[i % len(MOTIONS)], f0, f1 - f0))
    return Plan(cues, segments, total, fps)
