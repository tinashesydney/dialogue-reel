"""Captions: split long lines into readable chunks, then write SRT (plain) and ASS (styled, for burning in)."""
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from .plan import Cue


@dataclass
class Caption:
    start: float
    end: float
    speaker: str
    text: str


def _balanced(words: List[str], max_chars: int) -> List[str]:
    """Split words into the fewest pieces that fit, with the pieces as even as possible."""
    if not words:
        return []
    total = len(' '.join(words))
    n = max(1, -(-total // max_chars))
    while True:
        target = total / n
        pieces, cur = [], []
        for w in words:
            if cur and (len(' '.join(cur + [w])) > max_chars or
                        (len(' '.join(cur)) >= target and len(pieces) < n - 1)):
                pieces.append(' '.join(cur))
                cur = []
            cur.append(w)
        pieces.append(' '.join(cur))
        if all(len(p) <= max_chars for p in pieces) or n >= len(words):
            return pieces
        n += 1


def _pack(pieces: List[str], max_chars: int) -> List[str]:
    """Join neighbouring pieces while they still fit on one caption."""
    packed: List[str] = []
    for p in pieces:
        if packed and len(packed[-1]) + 1 + len(p) <= max_chars:
            packed[-1] += ' ' + p
        else:
            packed.append(p)
    return packed


def _fit_piece(text: str, max_chars: int) -> List[str]:
    """Fit one sentence. Break at a comma or semicolon before splitting words in half."""
    if len(text) <= max_chars:
        return [text]
    clauses = [p for p in re.split(r'(?<=[,;])\s+', text) if p]
    if len(clauses) > 1:
        parts: List[str] = []
        for clause in clauses:
            parts += _fit_piece(clause, max_chars)
        return _pack(parts, max_chars)
    words = text.split()
    return _balanced(words, max_chars) if words else [text]


def split_text(text: str, max_chars: int) -> List[str]:
    """Split at sentence ends and clause breaks, then into even pieces of whole words."""
    if max_chars < 1:
        raise ValueError('max_chars must be at least 1')
    if len(text) <= max_chars:
        return [text]
    parts: List[str] = []
    for sentence in (p for p in re.split(r'(?<=[.!?])\s+', text) if p):
        parts += _fit_piece(sentence, max_chars)
    return _pack(parts, max_chars)


def chunk_cue(cue: Cue, max_chars: int) -> List[Caption]:
    parts = split_text(cue.text, max_chars)
    dur = cue.end - cue.start
    if len(parts) == 1:
        return [Caption(cue.start, cue.end, cue.speaker, cue.text)]
    counts = [len(p.split()) for p in parts]
    words = cue.words
    caps, wi = [], 0
    total_chars = sum(len(p) for p in parts)
    t = cue.start
    for k, p in enumerate(parts):
        if words and len(words) == sum(counts):
            s = cue.start + (0 if k == 0 else words[wi][0])
            wi += counts[k]
            e = cue.end if k == len(parts) - 1 else cue.start + words[wi][0]
        else:
            s = t
            e = cue.end if k == len(parts) - 1 else t + dur * len(p) / total_chars
        s = min(max(s, cue.start), cue.end)
        e = min(max(e, s), cue.end)
        caps.append(Caption(round(s, 3), round(e, 3), cue.speaker, p))
        t = e
    return caps


def build_captions(cues: List[Cue], max_chars: int = 84, linger: float = 0.25) -> List[Caption]:
    caps = []
    for c in cues:
        caps += chunk_cue(c, max_chars)
    # Let each caption stay up a moment after the voice stops. Never shorten one,
    # and never let it run into the caption that follows (a tiny gap used to do both).
    for i, c in enumerate(caps):
        if i + 1 == len(caps):
            c.end = round(max(c.start, c.end + linger), 3)
            continue
        nxt = caps[i + 1].start
        room = nxt - 0.02
        if room >= c.end:
            c.end = round(min(c.end + linger, room), 3)
        elif c.end > nxt:
            c.end = round(max(c.start, min(c.end, nxt)), 3)
        if c.end < c.start:
            c.end = c.start
    return caps


def _ts(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def to_srt(caps: List[Caption], names: Optional[Dict[str, Optional[str]]] = None) -> str:
    """names maps speaker -> display name, or None to hide the name. Missing speakers show as written."""
    out = []
    for i, c in enumerate(caps, 1):
        name = (names or {}).get(c.speaker, c.speaker)
        body = f'{name}: {c.text}' if name else c.text
        out.append(f'{i}\n{_ts(c.start)} --> {_ts(c.end)}\n{body}\n')
    return '\n'.join(out)


def _ass_ts(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f'{h:d}:{m:02d}:{s:02d}.{cs:02d}'


def _ass_text(s: str) -> str:
    return s.replace('\\', '\\\\').replace('{', '(').replace('}', ')').replace('\n', ' ')


def _ass_colour(hex_rgb: str) -> str:
    h = hex_rgb.lstrip('#')
    return f'&H00{h[4:6]}{h[2:4]}{h[0:2]}&'.upper()


def to_ass(caps: List[Caption], size, names=None, colours=None, font='DejaVu Sans') -> str:
    w, h = size
    short = min(w, h)
    fs = round(short * 0.05)
    margin_v = round(h * (0.16 if h > w else 0.06))
    margin_lr = round(w * 0.06)
    head = (
        '[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\nScaledBorderAndShadow: yes\n'
        f'PlayResX: {w}\nPlayResY: {h}\n\n'
        '[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, '
        'Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, '
        'Alignment, MarginL, MarginR, MarginV, Encoding\n'
        f'Style: Default,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,'
        f'{max(2, round(fs * 0.08))},{max(1, round(fs * 0.04))},2,{margin_lr},{margin_lr},{margin_v},1\n\n'
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n')
    lines = []
    for c in caps:
        name = (names or {}).get(c.speaker, c.speaker)
        col = (colours or {}).get(c.speaker)
        text = _ass_text(c.text)
        if name:
            tag = '{\\b1' + (f'\\c{_ass_colour(col)}' if col else '') + '}'
            text = f'{tag}{_ass_text(name)}:{{\\r}} {text}'
        lines.append(f'Dialogue: 0,{_ass_ts(c.start)},{_ass_ts(c.end)},Default,,0,0,0,,{text}')
    return head + '\n'.join(lines) + '\n'
