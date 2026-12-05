#!/usr/bin/env python3
"""Make simple placeholder pictures, a short video clip and a music loop for the example project.

Needs Pillow (pip install pillow) and, for the clip, ffmpeg. Everything is drawn from code, so there is
nothing to download and no licence questions.
"""
import math
import os
import shutil
import struct
import subprocess
import wave

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, 'assets')
S = 1920   # square pictures crop well to both 16:9 and 9:16


def gradient(top, bottom, size=(S, S)):
    img = Image.new('RGB', size)
    d = ImageDraw.Draw(img)
    for y in range(size[1]):
        t = y / (size[1] - 1)
        d.line([(0, y), (size[0], y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return img


def sea(d, y0, colour, size=S):
    d.rectangle([0, y0, size, size], fill=colour)
    for i in range(12):
        y = y0 + 40 + i * 70
        for x in range(-100, size, 220):
            d.arc([x + (i % 2) * 110, y, x + 160 + (i % 2) * 110, y + 40], 200, 340, fill=(255, 255, 255), width=5)


def lighthouse(d, cx, base, h, beam=False):
    w0, w1 = h * 0.18, h * 0.11
    for k in range(5):
        y_top = base - h * (k + 1) / 5
        y_bot = base - h * k / 5
        wt = w0 + (w1 - w0) * (k + 1) / 5
        wb = w0 + (w1 - w0) * k / 5
        d.polygon([(cx - wb, y_bot), (cx + wb, y_bot), (cx + wt, y_top), (cx - wt, y_top)],
                  fill=(220, 50, 50) if k % 2 == 0 else (245, 245, 240))
    top = base - h
    d.rectangle([cx - w1 * 1.1, top - h * 0.12, cx + w1 * 1.1, top], fill=(255, 230, 120) if beam else (60, 70, 90))
    d.polygon([(cx - w1 * 1.4, top - h * 0.12), (cx + w1 * 1.4, top - h * 0.12), (cx, top - h * 0.24)], fill=(40, 40, 50))
    if beam:
        y = top - h * 0.06
        d.polygon([(cx, y), (cx + S, y - 260), (cx + S, y + 160)], fill=(255, 245, 190))


def keeper(d, cx, cy, r):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(240, 200, 160), outline=(80, 50, 30), width=8)
    d.rectangle([cx - r * 1.1, cy - r * 1.25, cx + r * 1.1, cy - r * 0.75], fill=(30, 50, 110))       # cap
    d.rectangle([cx - r * 1.4, cy - r * 0.85, cx + r * 1.4, cy - r * 0.7], fill=(30, 50, 110))
    for ex in (-0.38, 0.38):
        d.ellipse([cx + r * ex - 18, cy - r * 0.2 - 18, cx + r * ex + 18, cy - r * 0.2 + 18], fill=(30, 30, 30))
    d.arc([cx - r * 0.4, cy + r * 0.1, cx + r * 0.4, cy + r * 0.55], 20, 160, fill=(120, 40, 40), width=10)
    d.rectangle([cx - r * 1.3, cy + r, cx + r * 1.3, S], fill=(250, 200, 40))                    # raincoat


def gull(d, cx, cy, r):
    d.ellipse([cx - r * 1.2, cy - r * 0.7, cx + r * 1.2, cy + r * 0.7], fill=(250, 250, 250), outline=(90, 90, 90), width=8)
    d.ellipse([cx + r * 0.6, cy - r * 1.2, cx + r * 1.5, cy - r * 0.3], fill=(250, 250, 250), outline=(90, 90, 90), width=8)
    d.polygon([(cx + r * 1.45, cy - r * 0.8), (cx + r * 2.0, cy - r * 0.7), (cx + r * 1.45, cy - r * 0.6)], fill=(250, 170, 30))
    d.ellipse([cx + r * 1.0 - 14, cy - r * 0.9 - 14, cx + r * 1.0 + 14, cy - r * 0.9 + 14], fill=(20, 20, 20))
    d.polygon([(cx - r * 0.6, cy - r * 0.2), (cx + r * 0.3, cy - r * 0.1), (cx - r * 1.5, cy - r * 1.1)], fill=(170, 175, 185))


def make_pictures():
    img = gradient((120, 190, 240), (230, 240, 255))
    d = ImageDraw.Draw(img)
    sea(d, 1250, (40, 110, 170))
    # Keep the lighthouse near the middle so a 16:9 crop and a 9:16 crop both show it.
    cx = S // 2
    d.polygon([(cx - 250, 1260), (cx + 250, 1260), (cx + 170, 1170), (cx - 170, 1170)], fill=(110, 100, 90))
    lighthouse(d, cx, 1180, 560)
    img.save(os.path.join(ASSETS, 'harbour.png'))

    img = gradient((150, 200, 235), (200, 225, 245))
    d = ImageDraw.Draw(img)
    keeper(d, S // 2, 980, 280)
    img.save(os.path.join(ASSETS, 'keeper.png'))

    img = gradient((170, 215, 245), (215, 235, 250))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1250, S, S], fill=(120, 100, 80))
    gull(d, S // 2 - 150, 1000, 260)
    img.save(os.path.join(ASSETS, 'gull.png'))

    img = gradient((10, 15, 45), (40, 50, 90))
    d = ImageDraw.Draw(img)
    for i in range(80):
        x, y = (i * 733) % S, (i * 397) % 1000
        d.ellipse([x, y, x + 6, y + 6], fill=(255, 255, 230))
    sea(d, 1250, (15, 40, 80))
    lighthouse(d, 700, 1180, 560, beam=True)
    img.save(os.path.join(ASSETS, 'night.png'))


def make_clip(seconds=3, fps=30, w=1280, h=1280):
    """A short animated clip (a gull crossing the sky) to show a per-line video."""
    if not shutil.which('ffmpeg'):
        print('ffmpeg not found: skipping the example clip')
        return
    out = os.path.join(ASSETS, 'gull_flyby.mp4')
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}',
                          '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', out],
                         stdin=subprocess.PIPE)
    bg = gradient((120, 190, 240), (230, 240, 255), (w, h))
    sea(ImageDraw.Draw(bg), int(h * 0.7), (40, 110, 170), size=w)
    n = seconds * fps
    for i in range(n):
        frame = bg.copy()
        d = ImageDraw.Draw(frame)
        x = -200 + (w + 400) * i / (n - 1)
        y = h * 0.35 + 40 * math.sin(i / 6)
        flap = 60 * math.sin(i / 2)
        d.polygon([(x - 120, y - flap), (x, y), (x + 120, y - flap), (x, y - 20)], fill=(250, 250, 250), outline=(80, 80, 80))
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError('ffmpeg failed while making the example clip')


def make_music(seconds=24, rate=48000):
    """A soft, slowly changing chord pad that loops cleanly."""
    chords = [(220.0, 277.18, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 329.63)]
    per = seconds / len(chords)
    frames = bytearray()
    for i in range(int(seconds * rate)):
        t = i / rate
        k = int(t // per)
        local = t - k * per
        env = min(1.0, local / 1.2, (per - local) / 1.2)
        v = sum(math.sin(2 * math.pi * f * t) + 0.3 * math.sin(4 * math.pi * f * t) for f in chords[k]) / 4
        s = int(max(-1, min(1, v * env * 0.5)) * 32767)
        frames += struct.pack('<hh', s, s)
    os.makedirs(os.path.join(HERE, 'music'), exist_ok=True)
    with wave.open(os.path.join(HERE, 'music', 'pad.wav'), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


if __name__ == '__main__':
    os.makedirs(ASSETS, exist_ok=True)
    make_pictures()
    make_clip()
    make_music()
    print('example assets written to', ASSETS, 'and', os.path.join(HERE, 'music'))
