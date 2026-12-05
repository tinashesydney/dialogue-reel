import json
import os

import pytest

from conftest import EXAMPLE
from dialogue_reel.config import ConfigError, load_project


def test_example_project():
    p = load_project(os.path.join(EXAMPLE, 'project.yaml'))
    assert p.size == (1920, 1080)
    assert p.script == os.path.join(EXAMPLE, 'script.txt')
    assert p.music == os.path.join(EXAMPLE, 'music', 'pad.wav')
    assert p.characters['Pip'].pitch == '+20Hz'
    assert p.characters['Narrator'].show_name is False
    assert p.loudness == -14.0


@pytest.mark.parametrize('aspect, height, size', [('9:16', 1080, (1080, 1920)), ('16:9', 720, (1280, 720)),
                                                   ('1:1', 500, (500, 500)), ('9:16', 721, (720, 1280))])
def test_sizes_and_overrides(aspect, height, size):
    p = load_project(os.path.join(EXAMPLE, 'project.yaml'), aspect=aspect, height=height)
    assert p.size == size


def write(tmp_path, data):
    f = tmp_path / 'p.json'
    f.write_text(json.dumps(data))
    return str(f)


@pytest.mark.parametrize('data, msg', [
    ({}, 'needs "script"'),
    ({'script': 's.txt', 'characters': {'Ada': {}}}, 'needs a "voice"'),
    ({'script': 's.txt', 'characters': {'Ada': {'voice': 'v', 'rate': 'fast'}}}, 'rate and volume'),
    ({'script': 's.txt', 'characters': {'Ada': {'voice': 'v', 'pitch': '10'}}}, 'pitch'),
    ({'script': 's.txt', 'characters': {'Ada': {'voice': 'v', 'colour': 'red'}}}, 'colour'),
    ({'script': 's.txt', 'characters': {'Ada': {'voice': 'v', 'speed': 2}}}, 'unknown setting'),
    ({'script': 's.txt', 'colours': 1}, 'unknown project setting'),
    ({'script': 's.txt', 'aspect': '2:1'}, 'aspect'),
])
def test_bad_config(tmp_path, data, msg):
    with pytest.raises(ConfigError, match=msg):
        load_project(write(tmp_path, data))


def test_rejects_bad_ranges_and_character_shape(tmp_path):
    with pytest.raises(ConfigError, match='gap'):
        load_project(write(tmp_path, {'script': 's.txt', 'gap': -1}))
    with pytest.raises(ConfigError, match='caption_max_chars'):
        load_project(write(tmp_path, {'script': 's.txt', 'caption_max_chars': 0}))
    with pytest.raises(ConfigError, match='characters'):
        load_project(write(tmp_path, {'script': 's.txt', 'characters': ['Ada']}))


def test_short_character_form_and_us_spelling(tmp_path):
    p = load_project(write(tmp_path, {'script': 's.txt', 'characters': {'Ada': 'en-AU-NatashaNeural',
                                                                         'Pip': {'voice': 'x', 'color': '#112233'}}}))
    assert p.characters['Ada'].voice == 'en-AU-NatashaNeural'
    assert p.characters['Pip'].colour == '#112233'
