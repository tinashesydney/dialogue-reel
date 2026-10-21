import json
import os
import wave

import pytest

from conftest import make_images, needs_ffmpeg
from dialogue_reel.cli import main
from dialogue_reel.config import Character
from dialogue_reel.tts import cache_key, estimate_seconds, synthesise, wav_duration


def test_estimate_and_cache_key():
    assert estimate_seconds('one two three four five six seven eight nine ten') > estimate_seconds('one two')
    assert estimate_seconds('a b c d e f', '+50%') < estimate_seconds('a b c d e f', '-20%')
    a, b = Character('v1'), Character('v2')
    assert cache_key('hi', a, 'edge') != cache_key('hi', b, 'edge')
    assert cache_key('hi', a, 'edge') == cache_key('hi', Character('v1'), 'edge')


def test_offline_voices_and_cache(tmp_path):
    chars = {'Ada': Character('en-AU-NatashaNeural')}
    out = synthesise([('Ada', 'Hello there, how are you?')], chars, str(tmp_path), backend='offline', log=lambda *a: None)
    sp = out[0]
    with wave.open(sp.wav) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (48000, 1, 2)
    assert sp.duration == pytest.approx(wav_duration(sp.wav))
    assert [w[2] for w in sp.words] == ['Hello', 'there,', 'how', 'are', 'you?']
    msgs = []
    again = synthesise([('Ada', 'Hello there, how are you?')], chars, str(tmp_path), backend='offline', log=msgs.append)
    assert again[0].wav == sp.wav and msgs == []    # served from cache


def write_project(tmp_path, aspect='16:9'):
    make_images(str(tmp_path / 'assets'), ['one', 'two'])
    (tmp_path / 'script.txt').write_text('[scene: one]\nAda: Hello there, Pip.\n[shot: two]\nPip: Hi Ada! Lovely day for it.\n')
    (tmp_path / 'project.json').write_text(json.dumps({
        'script': 'script.txt', 'output': 'out/test.mp4', 'aspect': aspect, 'height': 240, 'fps': 12,
        'characters': {'Ada': {'voice': 'en-AU-NatashaNeural', 'colour': '#FFB703'}, 'Pip': {'voice': 'en-GB-MaisieNeural'}}}))
    return str(tmp_path / 'project.json')


def test_check_needs_no_ffmpeg_or_network(tmp_path, capsys):
    assert main(['check', write_project(tmp_path)]) == 0
    assert 'script OK: 2 line(s), 2 speaker(s), 2 picture segment(s)' in capsys.readouterr().out


def test_unknown_speaker_is_reported(tmp_path, capsys):
    p = write_project(tmp_path)
    with open(tmp_path / 'script.txt', 'a') as f:
        f.write('Gus: Who am I?\n')
    assert main(['check', p]) == 2
    assert 'no voice set for: Gus' in capsys.readouterr().out


@needs_ffmpeg
@pytest.mark.parametrize('aspect, size', [('16:9', (426, 240)), ('9:16', (240, 426))])
def test_offline_build_end_to_end(tmp_path, aspect, size):
    import subprocess
    p = write_project(tmp_path, aspect)
    assert main(['build', p, '--voices', 'offline']) == 0
    mp4, srt = tmp_path / 'out' / 'test.mp4', tmp_path / 'out' / 'test.srt'
    assert mp4.exists() and srt.exists()
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height',
                                               '-show_entries', 'format=duration', '-of', 'json', str(mp4)]))
    v = [s for s in info['streams'] if s['codec_type'] == 'video'][0]
    assert (v['width'], v['height']) == size
    assert any(s['codec_type'] == 'audio' for s in info['streams'])
    plan = json.loads((tmp_path / 'build' / 'plan.json').read_text())
    assert float(info['format']['duration']) == pytest.approx(plan['total'], abs=0.15)
    text = srt.read_text()
    assert 'Ada: Hello there, Pip.' in text and 'Pip: Hi Ada! Lovely day for it.' in text


def test_output_override_is_relative_to_current_folder(tmp_path, monkeypatch):
    from dialogue_reel.cli import _load, parser
    p = write_project(tmp_path)
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    proj, _ = _load(parser().parse_args(['build', p, '--output', 'mine.mp4']))
    assert proj.output == str(elsewhere / 'mine.mp4')
