import os

import pytest

from conftest import EXAMPLE
from dialogue_reel.script import ScriptError, load_script, parse_text, parse_yaml, speakers


def test_markers_lines_and_directions():
    ev = parse_text("""
# a comment
[scene: harbour]
Ada: Morning, Pip.
Pip (squawking):   I'm   up early!
[pause: 1.5]
[shot: keeper]
[clip: wave.mp4]
Ada: You and your
chips.
""")
    assert [e.kind for e in ev] == ['scene', 'line', 'line', 'pause', 'shot', 'clip', 'line']
    assert ev[0].value == 'harbour'
    assert (ev[1].value, ev[1].text) == ('Ada', 'Morning, Pip.')
    assert (ev[2].value, ev[2].direction, ev[2].text) == ('Pip', 'squawking', "I'm up early!")
    assert ev[3].value == '1.5'
    assert ev[6].text == 'You and your chips.'   # continuation line joined
    assert ev[6].lineno == 9


def test_unicode_speaker_name():
    ev = parse_text('José: Hola, Ada.\nÉlodie: Bonjour.')
    assert speakers(ev) == ['José', 'Élodie']
    assert ev[0].text == 'Hola, Ada.'


def test_speakers_in_order():
    ev = parse_text('[shot: a]\nPip: hi\nAda: hello\nPip: bye')
    assert speakers(ev) == ['Pip', 'Ada']


@pytest.mark.parametrize('src, msg', [
    ('[zoom: 2]', 'unknown marker'),
    ('[pause: soon]', 'number of seconds'),
    ('[pause: 99]', 'between 0 and 60'),
    ('[shot: ]', 'needs a value'),
    ('just some words', 'expected "Speaker: words"'),
    ('Ada:', 'no words'),
])
def test_text_errors(src, msg):
    with pytest.raises(ScriptError, match=msg):
        parse_text(src)


def test_yaml_list_and_mapping():
    items = [{'scene': 'harbour'}, {'Ada': 'Hello there.'}, {'pause': 0.5}, {'Pip (softly)': 'Hi.'}]
    for data in (items, {'script': items}):
        ev = parse_yaml(data)
        assert [e.kind for e in ev] == ['scene', 'line', 'pause', 'line']
        assert ev[3].value == 'Pip' and ev[3].direction == 'softly'


@pytest.mark.parametrize('data', ['nope', [{'Ada': 'x', 'Pip': 'y'}], [{'Ada': ''}], [['Ada', 'x']]])
def test_yaml_errors(data):
    with pytest.raises(ScriptError):
        parse_yaml(data)


def test_example_scripts_load():
    txt = load_script(os.path.join(EXAMPLE, 'script.txt'))
    yml = load_script(os.path.join(EXAMPLE, 'script.yaml'))
    assert sum(e.kind == 'line' for e in txt) == 11
    assert speakers(txt) == ['Narrator', 'Ada', 'Pip']
    assert sum(e.kind == 'line' for e in yml) == 4


def test_script_without_lines(tmp_path):
    p = tmp_path / 's.txt'
    p.write_text('[shot: a]\n')
    with pytest.raises(ScriptError, match='no spoken lines'):
        load_script(str(p))
