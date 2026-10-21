"""Text to speech. Each spoken line becomes a 48 kHz mono WAV, cached by its text and voice settings.

Backends:
  edge     Microsoft Edge's online voices through the edge-tts package (needs internet).
  offline  silent placeholder audio sized to the words, for checking timing and pictures without internet.
"""
import asyncio
import hashlib
import json
import os
import subprocess
import wave
from dataclasses import dataclass
from typing import List, Tuple

from .config import Character

RATE = 48000
Word = Tuple[float, float, str]   # start s, end s, text


@dataclass
class Speech:
    wav: str
    duration: float
    words: List[Word]


def cache_key(text: str, ch: Character, backend: str) -> str:
    raw = json.dumps([backend, text, ch.voice, ch.rate, ch.pitch, ch.volume], ensure_ascii=False)
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]


def wav_duration(path: str) -> float:
    with wave.open(path, 'rb') as w:
        return w.getnframes() / w.getframerate()


def write_silence(path: str, seconds: float, rate: int = RATE):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b'\x00\x00' * int(round(seconds * rate)))


def estimate_seconds(text: str, rate: str = '+0%') -> float:
    """Rough speaking time: about 2.6 words a second, adjusted by the voice rate."""
    words = max(1, len(text.split()))
    speed = 1 + int(rate.rstrip('%')) / 100
    return round(0.3 + words / (2.6 * max(speed, 0.3)), 3)


def even_words(text: str, duration: float, start: float = 0.15) -> List[Word]:
    words = text.split()
    span = max(duration - start - 0.15, 0.1)
    total = sum(len(w) + 1 for w in words)
    out, t = [], start
    for w in words:
        d = span * (len(w) + 1) / total
        out.append((round(t, 3), round(t + d, 3), w))
        t += d
    return out


def _offline(text, ch, wav):
    d = estimate_seconds(text, ch.rate)
    write_silence(wav, d)
    return even_words(text, d)


async def _edge_one(text, ch, wav, sem, attempts=4):
    import edge_tts
    mp3 = wav[:-4] + '.mp3'
    async with sem:
        last = None
        for i in range(attempts):
            try:
                words = []
                comm = edge_tts.Communicate(text, ch.voice, rate=ch.rate, pitch=ch.pitch, volume=ch.volume, boundary='WordBoundary')
                with open(mp3, 'wb') as f:
                    async for chunk in comm.stream():
                        if chunk['type'] == 'audio':
                            f.write(chunk['data'])
                        elif chunk['type'] == 'WordBoundary':
                            s = chunk['offset'] / 1e7
                            words.append((round(s, 3), round(s + chunk['duration'] / 1e7, 3), chunk['text']))
                break
            except Exception as e:   # network hiccups are common; retry a few times
                last = e
                await asyncio.sleep(1.5 * (i + 1))
        else:
            raise RuntimeError(f'edge-tts failed for voice {ch.voice}: {last}')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp3, '-ar', str(RATE), '-ac', '1', '-c:a', 'pcm_s16le', wav], check=True)
    os.remove(mp3)
    return words


def synthesise(lines, characters, cache_dir, backend='edge', concurrency=4, log=print):
    """lines: list of (speaker, text). Returns a list of Speech in the same order."""
    os.makedirs(cache_dir, exist_ok=True)
    jobs, results = [], [None] * len(lines)
    for i, (spk, text) in enumerate(lines):
        ch = characters[spk]
        key = cache_key(text, ch, backend)
        wav = os.path.join(cache_dir, key + '.wav')
        meta = os.path.join(cache_dir, key + '.json')
        if os.path.exists(wav) and os.path.exists(meta):
            with open(meta, encoding='utf-8') as f:
                results[i] = Speech(wav, wav_duration(wav), [tuple(w) for w in json.load(f)])
        else:
            jobs.append((i, text, ch, wav, meta))
    if jobs:
        log(f'voices: {len(jobs)} line(s) to synthesise ({backend}), {len(lines) - len(jobs)} cached')

    def store(i, wav, meta, words):
        with open(meta, 'w', encoding='utf-8') as f:
            json.dump(words, f)
        results[i] = Speech(wav, wav_duration(wav), [tuple(w) for w in words])

    if backend == 'offline':
        for i, text, ch, wav, meta in jobs:
            store(i, wav, meta, _offline(text, ch, wav))
    elif backend == 'edge':
        async def run_all():
            sem = asyncio.Semaphore(max(1, concurrency))
            return await asyncio.gather(*[_edge_one(text, ch, wav, sem) for _, text, ch, wav, _ in jobs])
        if jobs:
            for (i, _, _, wav, meta), words in zip(jobs, asyncio.run(run_all())):
                store(i, wav, meta, words)
    else:
        raise ValueError(f'unknown voice backend {backend!r}')
    return results


async def _list_voices(prefix):
    import edge_tts
    vs = await edge_tts.list_voices()
    return sorted((v['ShortName'], v.get('Gender', '')) for v in vs if v['ShortName'].startswith(prefix))


def list_voices(prefix=''):
    return asyncio.run(_list_voices(prefix))
