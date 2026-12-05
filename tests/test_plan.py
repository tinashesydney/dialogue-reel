import pytest

from dialogue_reel.plan import build_plan
from dialogue_reel.script import ScriptError, parse_text


def fake_resolve(folder, name):
    return f'{folder}/{name}' + ('' if '.' in name else '.png')


def plan(src, durs, **kw):
    kw.setdefault('fps', 10)
    return build_plan(parse_text(src), durs, '/a', resolve=fake_resolve, **kw)


def test_timing_gaps_pause_and_tail():
    p = plan('[scene: s1]\nA: one\nB: two\n[pause: 1]\nA: three', [2.0, 1.5, 1.0],
             lead_in=0.5, gap=0.3, scene_gap=0.9, tail=2.0)
    starts = [(c.start, c.end) for c in p.cues]
    assert starts == [(0.5, 2.5), (2.8, 4.3), (5.6, 6.6)]   # 4.3 + 1 pause + 0.3 gap
    assert p.total == 8.6
    assert len(p.segments) == 1 and p.segments[0].start == 0 and p.segments[0].end == 8.6


def test_scene_gap_only_after_first_line():
    p = plan('[scene: s1]\nA: one\n[scene: s2]\nA: two', [1.0, 1.0], lead_in=0.5, gap=0.3, scene_gap=1.0, tail=1.0)
    assert [c.start for c in p.cues] == [0.5, 2.8]          # 1.5 + 1.0 scene gap + 0.3 gap
    assert [(s.source, s.start, s.end) for s in p.segments] == [('/a/s1.png', 0, 1.5), ('/a/s2.png', 1.5, 4.8)]


def test_clip_is_for_one_line_then_returns():
    p = plan('[shot: a]\nA: one\n[clip: wave.mp4]\nA: two\nA: three', [1, 1, 1], lead_in=0, gap=0, tail=0)
    assert [(s.source, s.kind, s.start, s.end) for s in p.segments] == [
        ('/a/a.png', 'image', 0, 1), ('/a/wave.mp4', 'video', 1, 2), ('/a/a.png', 'image', 2, 3)]


def test_same_shot_twice_is_merged():
    p = plan('[shot: a]\nA: one\n[shot: a]\nA: two', [1, 1], lead_in=0, gap=0, tail=0)
    assert len(p.segments) == 1


def test_frames_add_up_without_drift():
    durs = [1.234, 2.071, 0.987, 3.333, 1.111]
    src = '\n'.join(f'[shot: s{i % 3}]\nA: line {i}' for i in range(5))
    p = plan(src, durs, fps=30)
    assert sum(s.frames for s in p.segments) == round(p.total * 30)
    for a, b in zip(p.segments, p.segments[1:]):
        assert a.start_frame + a.frames == b.start_frame


def test_motions_cycle():
    p = plan('\n'.join(f'[shot: s{i}]\nA: x' for i in range(5)), [1] * 5)
    assert [s.motion for s in p.segments] == ['zoom_in', 'pan_right', 'zoom_out', 'pan_left', 'zoom_in']


def test_pause_between_clip_and_line():
    p = plan('[shot: a]\n[clip: wave.mp4]\n[pause: 0.5]\nA: two', [1], lead_in=0, gap=0, tail=0)
    assert [(s.source, s.start, s.end) for s in p.segments] == [
        ('/a/a.png', 0, 0.5), ('/a/wave.mp4', 0.5, 1.5)]


def test_unused_clip_is_an_error():
    with pytest.raises(ScriptError, match='followed by a spoken line'):
        plan('[shot: a]\nA: hi\n[clip: wave.mp4]', [1])


def test_two_clips_in_a_row():
    with pytest.raises(ScriptError, match='still waiting'):
        plan('[shot: a]\n[clip: wave.mp4]\n[clip: other.mp4]\nA: hi', [1])


def test_line_before_picture_is_an_error():
    with pytest.raises(ScriptError, match='before any'):
        plan('A: hello', [1])


def test_duration_count_must_match():
    with pytest.raises(ValueError):
        plan('[shot: a]\nA: hi', [1, 2])


def test_missing_asset(tmp_path):
    with pytest.raises(ScriptError, match='asset not found'):
        build_plan(parse_text('[shot: nothing]\nA: hi'), [1], str(tmp_path))
