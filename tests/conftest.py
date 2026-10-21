import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
EXAMPLE = os.path.join(ROOT, 'examples', 'lighthouse')

needs_ffmpeg = pytest.mark.skipif(not (shutil.which('ffmpeg') and shutil.which('ffprobe')), reason='ffmpeg not installed')


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly if anything tries to reach edge-tts during the tests."""
    try:
        import edge_tts
    except ImportError:
        return

    class Blocked:
        def __init__(self, *a, **k):
            raise AssertionError('network TTS used during tests')
    monkeypatch.setattr(edge_tts, 'Communicate', Blocked)


def make_images(folder, names, size=(64, 64)):
    from PIL import Image
    os.makedirs(folder, exist_ok=True)
    for i, n in enumerate(names):
        Image.new('RGB', size, (40 * i % 255, 120, 200)).save(os.path.join(folder, n + '.png'))
