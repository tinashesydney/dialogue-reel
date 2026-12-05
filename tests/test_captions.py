import re

from dialogue_reel.captions import build_captions, split_text, to_ass, to_srt
from dialogue_reel.plan import Cue


def test_split_text_respects_limit():
    t = 'That night the wind howled, but the light kept turning, and a small grey gull kept watch beside it.'
    parts = split_text(t, 40)
    assert all(len(p) <= 40 for p in parts)
    assert ' '.join(parts) == t
    assert split_text('Short one.', 40) == ['Short one.']


def test_chunks_use_word_timings():
    text = 'One two three. Four five six.'
    words = [(0.0, 0.3, 'One'), (0.3, 0.6, 'two'), (0.6, 0.9, 'three'), (1.2, 1.5, 'Four'), (1.5, 1.8, 'five'), (1.8, 2.0, 'six')]
    caps = build_captions([Cue(0, 'Ada', text, 10.0, 12.0, words)], max_chars=16, linger=0)
    assert [(c.start, c.end, c.text) for c in caps] == [(10.0, 11.2, 'One two three.'), (11.2, 12.0, 'Four five six.')]


def test_chunks_fall_back_to_proportional_timing():
    caps = build_captions([Cue(0, 'Ada', 'Aaaa aaaa. Bbbb bbbb.', 0.0, 2.0, [])], max_chars=12, linger=0)
    assert len(caps) == 2 and caps[0].end == caps[1].start == 1.0


def test_linger_never_overlaps():
    cues = [Cue(0, 'A', 'one', 0.0, 1.0), Cue(1, 'B', 'two', 1.1, 2.0)]
    caps = build_captions(cues, linger=0.5)
    assert caps[0].end < caps[1].start
    assert caps[1].end == 2.5


def test_linger_does_not_shorten_a_tight_gap():
    # A gap under 0.02s used to pull the first caption back, sometimes to before it started.
    tight = build_captions([Cue(0, 'A', 'Hi', 0.0, 1.0), Cue(1, 'B', 'Yo', 1.01, 2.0)], linger=0.25)
    assert tight[0].end == 1.0 and tight[0].start <= tight[0].end <= tight[1].start
    tiny = build_captions([Cue(0, 'A', 'Hi', 0.0, 0.005), Cue(1, 'B', 'Yo', 0.01, 1.0)], linger=0.25)
    assert tiny[0].end >= tiny[0].start and tiny[0].end <= tiny[1].start


def test_split_prefers_a_clause_break():
    t = 'A storm is coming tonight, and I need someone to keep watch for boats while I polish the big lamp.'
    parts = split_text(t, 84)
    assert parts == [
        'A storm is coming tonight,',
        'and I need someone to keep watch for boats while I polish the big lamp.',
    ]


def test_srt_format_and_names():
    cues = [Cue(0, 'Narrator', 'Once upon a time.', 0.6, 2.0), Cue(1, 'Ada', 'Hello.', 3723.5, 3724.25)]
    srt = to_srt(build_captions(cues, linger=0), {'Narrator': None, 'Ada': 'Keeper Ada'})
    assert srt == ('1\n00:00:00,600 --> 00:00:02,000\nOnce upon a time.\n\n'
                   '2\n01:02:03,500 --> 01:02:04,250\nKeeper Ada: Hello.\n')


def test_ass_has_names_colours_and_size():
    caps = build_captions([Cue(0, 'Pip', 'Watch {this}!', 1.0, 2.0)], linger=0)
    ass = to_ass(caps, (1080, 1920), {'Pip': 'Pip'}, {'Pip': '#8ECAE6'})
    assert 'PlayResX: 1080' in ass and 'PlayResY: 1920' in ass
    line = [l for l in ass.splitlines() if l.startswith('Dialogue:')][0]
    assert line.startswith('Dialogue: 0,0:00:01.00,0:00:02.00,Default')
    assert '\\c&H00E6CA8E&' in line            # #8ECAE6 written as ASS BGR
    assert 'Pip:{\\r} Watch (this)!' in line   # braces in text cannot inject override tags
    assert re.search(r'Style: Default,DejaVu Sans,54,', ass)   # 5% of the short side


def test_split_avoids_short_orphans():
    t = 'That night the wind howled, but the light kept turning, and a small grey gull kept watch beside it.'
    parts = split_text(t, 84)
    assert len(parts) == 2 and min(len(p) for p in parts) > 30
